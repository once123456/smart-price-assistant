# 降价提醒 — 监控逻辑现状说明

> 订阅与交互设计：[PRICE_FOLLOW.md](./PRICE_FOLLOW.md) · 详情域总览：[PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md) · API：[API.md](./API.md)

## 结论（先看这里）

**已实现客户端拉取式降价监控**（2026-06 起）：首页 / 降价提醒 Tab / App 回前台时调用 `POST /api/v1/follow/check`，服务端按 `ProductSKU.price` 与 `target_price` 比对，命中则推送系统或应用内通知。

**尚未实现**：App 未打开时的后台定时推送（无 cron / FCM 远程推送）。

---

## 1. 用户感知 vs 实际行为

| 用户可能以为 | 实际行为 |
|--------------|----------|
| App 会盯着价格，降到目标价就通知我 | **打开 App 并进入首页/降价 Tab/回前台时**会检查；命中则通知 |
| 后台定时查 `ProductSKU.price` 或历史快照 | 无服务端 cron；检查由客户端触发 API |
| 同一目标价反复弹通知 | **同 target_price 仅提醒一次**；改价后 upsert 重置，可再提醒 |

---

## 2. 当前完整数据流

```mermaid
sequenceDiagram
  participant U as 用户
  participant C as 客户端
  participant API as /api/v1/follow
  participant DB as MyFollow 表

  U->>C: 确认开启降价提醒
  C->>C: requestNotificationPermission()
  C->>API: POST /follow（spuId、scope、targetPrice…）
  API->>DB: upsert 订阅记录
  API-->>C: 返回 Follow 对象
  C->>U: Alert「降价提醒已开启」

  Note over C: 首页/Tab/回前台 → POST /follow/check
  C->>API: deviceId
  API->>DB: 比对 SKU 现价与 target_price
  API-->>C: triggered[]
  C->>U: 系统/应用内通知
```

### 2.1 订阅时写入什么

开启提醒时，客户端调用 `upsertFollow()`，服务端 `compare/detail/follow.py` → `upsert_follow()` 写入 `MyFollow`：

| 字段 | 含义 | 是否用于后续监控 |
|------|------|------------------|
| `device_id` | 设备标识 | 将来推送路由用，**当前未用** |
| `spu_id` / `scope` / `sku_id` | 关注范围（同款全网 / 当前 SKU） | **当前未扫描** |
| `target_price` | 用户目标价 | **当前未比对** |
| `anchor_price` | 订阅时的锚定现价 | 仅快照，**当前未再读取** |
| `is_active` | 是否有效 | 列表/状态查询用 |

相关代码：

- 服务端 CRUD：`server/compare/detail/follow.py`
- 客户端订阅：`client/src/screens/ProductDetailScreen.tsx` → `handleConfirmAlert`
- 设置页保存：`client/src/screens/PriceAlertSettingsScreen.tsx`
- 列表展示：`client/src/screens/PriceAlertScreen.tsx` → `listFollows()`

### 2.2 服务端「监控」钩子

实现位于 [`server/compare/detail/follow_monitor.py`](server/compare/detail/follow_monitor.py)：

- `current_price_for_follow()`：按 scope 取 `ProductSKU.price`（SPU 取 min）
- `check_alerts_for_device(device_id)`：命中 `current <= target` 且未对当前目标价提醒过
- `POST /api/v1/follow/check`：客户端入口；命中后写入 `alert_notified_at` / `alert_notified_target`

客户端 [`client/src/services/priceAlertMonitor.ts`](../client/src/services/priceAlertMonitor.ts) 在首页、降价 Tab、`AppState` 回前台时调用（本地 15 分钟节流）。

---

## 3. 数据库里有哪些「价格」，会不会被提醒模块用到？

降价提醒模块**目前不读取**下列价格数据；它们仅供展示或其它模块使用。

| 数据源 | 表 / 字段 | 用途 | 提醒模块是否读取 |
|--------|-----------|------|------------------|
| SKU 现价 | `ProductSKU.price` | 商品列表、详情现价 | **否** |
| 历史低价（列表） | `ProductSKU.history_low_price` 等 | recall mapper 填充 `historyLowPrice` | **否** |
| 价格快照 | `PriceSnapshot`（`product_id` + `recorded_at` + `price`） | `price-trend` 走势曲线 | **否**（仅订阅时算默认目标价可能间接用到 trend） |

订阅时若未传 `targetPrice`，服务端会调用 `default_target_price()`，通过 `fetch_price_trend()` 取 30 天最低价 × 0.98 作为建议目标价——**这是一次性计算，不是持续监控**。

```85:94:server/compare/detail/follow.py
def default_target_price(product_id: str = '') -> float | None:
    if product_id:
        trend = fetch_price_trend('', product_id)
        low = float(trend.get('lowestPrice') or 0)
        if low > 0:
            return round(low * 0.98)
        ...
```

`fetch_price_trend()` 优先读 `PriceSnapshot`；不足 2 个点时用确定性占位曲线（非真实采集）：

```63:65:server/compare/detail/price_trend.py
    points = _snapshots_to_points(pid) if pid else []
    if len(points) < 2:
        points = _deterministic_points(base_price, pid or task_id or 'default')
```

因此：**即便将来实现监控，也需要先明确「比哪个价」以及价格数据是否真实、是否按 scope 聚合。**

---

## 4. 客户端通知模块的真实职责

`client/src/services/notifications.ts` 负责：

- 申请系统通知权限 / Expo Go 下的应用内提醒兜底
- 通知渠道配置（Android `price-alerts` channel）

### 4.1 旧版 Demo 逻辑（仍存在，但已不被业务调用）

`enablePriceAlert()` 在开启时会：

1. 把订阅写入 **本地** AsyncStorage（`@price_alerts`）
2. **15 秒后**调度一条通知，文案写死为「已接近目标价」（**不查真实价格**）

```228:237:client/src/services/notifications.ts
  const title = '降价提醒';
  const body = `「${sub.title}」已接近目标价 ¥${sub.targetPrice}，当前 ¥${sub.currentPrice}，去看看吧`;

  const viaSystem = await scheduleSystemNotification(
    sub.productId,
    title,
    body,
    15,
```

当前商品详情、设置页、提醒列表均已改用 `services/follow.ts` + 服务端 API，**不再调用** `enablePriceAlert()` / `disablePriceAlert()`。  
`notifications.ts` 在新流程里只用于 `requestNotificationPermission()` 和权限状态展示。

### 4.2 新版流程缺什么

新版流程 = **权限 + 服务端落库 + UI 反馈**。  
缺少：**任何在降价时触发 `scheduleSystemNotification` 或远程推送的代码路径**。

---

## 5. Scope 与「将来」应如何比价（未实现）

[PRICE_FOLLOW.md](./PRICE_FOLLOW.md) 已文档化设计意图；实现 `check_price_alerts()` 时建议按 scope 取「当前可比价」：

| scope | 比价范围（设计） | 建议取价来源 |
|-------|------------------|--------------|
| `spu` | 同款 SPU 下所有 SKU 的最低价 | `min(ProductSKU.price)` where `spu.spu_id = ?` |
| `sku` | 单个 SKU | `ProductSKU.price` where `pk = ?` |
| `shop` | 同 SPU + 店铺（预留） | `min(price)` where `spu + shop_name` |

触发条件（建议）：

```text
current_price <= follow.target_price
且 follow.is_active = True
且（可选）距上次通知超过冷却时间，避免重复推送
```

推送通道（均未实现）：

- 服务端 → FCM/APNs 远程推送（需设备 token）
- 或客户端后台拉取 + 本地 `scheduleNotificationAsync`
- 或 WebSocket / 轮询「待提醒」接口

---

## 6. 模块能力对照表

| 能力 | 状态 | 说明 |
|------|------|------|
| 订阅 CRUD（服务端 `MyFollow`） | ✅ 已实现 | `/api/v1/follow*` |
| 客户端确认弹窗 / 设置页 / 列表 | ✅ 已实现 | 见 PRICE_FOLLOW Phase 2 |
| 通知权限申请 | ✅ 已实现 | `notifications.ts` |
| 按 scope 解析关注范围 | ✅ 已实现 | 仅写入时校验 |
| 客户端触发扫描（首页/Tab/回前台） | ✅ 已实现 | `POST /follow/check` |
| 读取 DB 现价并与 `target_price` 比较 | ✅ 已实现 | `follow_monitor.py` |
| 降价时推送（系统/应用内） | ✅ 已实现 | `presentPriceDropAlert` |
| 服务端定时扫描（App 未打开） | ❌ 未实现 | 无 cron |
| 价格采集管道（持续写入 `PriceSnapshot`） | ⚠️ 薄弱 | 多为占位曲线，见 PRODUCT_DETAIL |

---

## 7. 实现真实监控的推荐步骤（Phase 3）

1. **明确价格来源**：定期任务或 intake 回流更新 `ProductSKU.price` / `PriceSnapshot`。
2. **实现 `check_price_alerts()`**：
   - 查询 `MyFollow.objects.filter(is_active=True)`
   - 按 scope 计算 `current_price`
   - `current_price <= target_price` 时写入「待推送」队列或直推
3. **挂定时任务**：Django management command + cron，或 Celery beat（如 `*/30 * * * *`）。
4. **推送层**：注册 Expo push token / FCM，与 `device_id` 关联。
5. **客户端**：处理通知点击深链回商品详情；可选轮询兜底。
6. **去遗留**：删除或隔离 `enablePriceAlert` 的 15 秒 demo，避免与真实逻辑混淆。

---

## 8. 相关文件索引

| 路径 | 角色 |
|------|------|
| `server/compare/detail/follow.py` | 订阅 CRUD + `check_price_alerts` 占位 |
| `server/compare/models.py` → `MyFollow` | 订阅表 |
| `server/compare/models.py` → `PriceSnapshot` | 历史价（走势用，提醒未用） |
| `server/compare/detail/price_trend.py` | 走势与默认目标价 |
| `client/src/services/follow.ts` | Follow API 封装 |
| `client/src/services/notifications.ts` | 权限 + 旧版本地/demo 通知 |
| `client/src/screens/ProductDetailScreen.tsx` | 开启提醒主流程 |
| `client/src/screens/PriceAlertScreen.tsx` | 订阅列表（读服务端） |
| `docs/PRICE_FOLLOW.md` | 产品与 API 设计 |
| `docs/PRODUCT_DETAIL.md` §扩展 | 标记「降价推送」为 stub |

---

*文档版本：v1.0 · 2026-06-08 · 描述代码库当前真实行为，非规划承诺*
