# 降价提醒（Follow）模块 — 开发文档

> 架构总览：[ARCHITECTURE.md](./ARCHITECTURE.md) · 商品详情域：[PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md) · API 索引：[API.md](./API.md)

## 1. 背景与目标

### 1.1 现状

| 层级 | 现状 | 问题 |
|------|------|------|
| 服务端 | `MyFollow` 以 `product_id`（`jd-{pk}`）为主键维度 | 无法表达「同款 SPU 全网最低价」 vs 「仅当前 SKU/店铺」 |
| 服务端 API | `/api/v1/follow*` 已实现 CRUD | 客户端未接入 |
| 客户端 | `notifications.ts` + AsyncStorage 本地订阅 | 与服务端数据不同步；交互为详情页开关，信息密度低 |

### 1.2 本次目标

1. **重设计数据库表 `MyFollow`**：以 `spu_id` 为核心，配合可选 `sku_id` 与 `scope`，默认 **SPU 级**降价提醒；预留 **店铺级** scope，供后续「只提醒这个店铺」。
2. **重做订阅交互**：商品详情页由「开关」改为 **确认弹窗** → 可选 **更多设置页**。
3. **模块边界**：改动限定在 **Follow / 降价提醒域**；不修改 recall、rerank、intake、purchase-plan 规则、price-trend 算法等其他模块的业务逻辑。

### 1.3 非目标（本期不做）

- 定时任务 `check_price_alerts()` 的真实降价扫描与推送通道（**现状说明**见 [PRICE_ALERT_MONITORING.md](./PRICE_ALERT_MONITORING.md)）
- 购买方案 Agent / 价格预测虚线算法改动
- 用户账号体系（`user_id` 仍可选预留）
- 「仅本店」scope 的 UI 开放（表结构与 API 预留，设置页可先置灰）

---

## 2. 核心概念

### 2.1 标识体系

```text
ProductSPU.spu_id     外部 SPU ID（如 train_0），同款多平台多行共享
ProductSKU.pk         内部 SKU 主键；对外 productId = jd-{pk}
ProductSKU.shop_name  店铺名（shop scope 将来使用）
ProductSKU.platform   平台 key（jd / shopify / …）
```

客户端 `ProductItem` 已具备：

- `id` → `jd-{sku_pk}`
- `spuId` → 外部 SPU ID（列表 mapper 已填充）

### 2.2 Scope 定义

| scope | 含义 | sku_id | shop_name | 比价范围（将来 check 时） |
|-------|------|--------|-----------|---------------------------|
| `spu` | **默认**。同款 SPU 下所有 SKU 的最低价 | `NULL` | `NULL` | 该 `spu_id` 下全部 `ProductSKU` |
| `sku` | 仅跟踪当前这一条报价 | SKU pk（整数） | `NULL` | 单个 `ProductSKU` |
| `shop` | **预留**。仅跟踪指定店铺下的报价 | 可选 | 必填 | 同 SPU + 同 `shop_name`（+ 可选 `platform`） |

**默认策略**：用户从某条 SKU 详情进入时，弹窗与「确认通知」均默认 `scope=spu`；设置页可改为 `sku`（`shop` 暂不可用）。

### 2.3 「有望达到最低价」

弹窗主文案的数据来源（均来自详情页已有接口，**不新增模块依赖**）：

| 展示项 | 来源 | 计算 |
|--------|------|------|
| 建议目标价 | `price-trend` | `round(lowestPrice × 0.98)`，与现逻辑一致 |
| 当前价 | `price-trend.currentPrice` 或 `item.price` | — |
| 30 天最低 | `price-trend.lowestPrice` | — |
| 有望节省 | 派生 | `currentPrice - targetPrice`（>0 时展示） |
| 辅助说明 | 派生 | 如「距 30 天最低还差 ¥X」 |

可选增强（仍属 follow 域内文案，不改 trend 模块）：若 `forecastPoints` 末点低于当前价，追加一句「走势有望继续下探」。

---

## 3. 数据库设计

### 3.1 表名

保留 Django 模型名 **`MyFollow`**（`compare_myfollow`），避免全项目大范围重命名；语义上即为 **Price Follow / 降价关注**。

### 3.2 字段设计

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | BigAutoField | PK | — |
| `device_id` | varchar(128) | 是 | 客户端设备 ID，索引 |
| `user_id` | varchar(128) | 否 | 预留账号，默认 `''` |
| `spu_id` | varchar(100) | 是 | 外部 SPU ID，对齐 `ProductSPU.spu_id` |
| `sku_id` | int, NULL | 否 | `ProductSKU.pk`；`scope=spu` 时为 NULL |
| `scope` | varchar(16) | 是 | `spu` / `sku` / `shop`，默认 `spu` |
| `shop_name` | varchar(100) | 否 | `scope=shop` 时使用；默认 `''` |
| `platform` | varchar(32) | 否 | `scope=shop` 时区分同名店；默认 `''` |
| `product_id` | varchar(64) | 否 | **冗余快照**：订阅时的 `jd-{pk}`，便于详情回跳与迁移 |
| `task_id` | varchar(64) | 否 | 来源识别任务 |
| `title` | varchar(500) | 否 | 订阅时商品标题快照 |
| `target_price` | float, NULL | 否 | 用户目标价 |
| `anchor_price` | float | 是 | 订阅时锚定价格（原 `current_price_at_follow`） |
| `is_active` | bool | 是 | 软删除，默认 True |
| `created_at` | datetime | 自动 | — |
| `updated_at` | datetime | 自动 | — |

**索引建议**

- `(device_id, is_active, -created_at)` — 列表查询
- `(spu_id, scope, is_active)` — 将来扫描任务
- 唯一约束：`(device_id, spu_id, scope, sku_id, shop_name, platform)`  
  - Django 实现：`UniqueConstraint` + `Coalesce` 或 sentinel 空值（`sku_id` 用 `-1` 表示 SPU 级，迁移时文档化）

> **Sentinel 方案（推荐）**：`sku_id` 不允许 NULL 写入唯一索引时，SPU 级用 `sku_id=0`，shop 级同理；API 层仍对外暴露 `null`。

### 3.3 废弃字段

| 旧字段 | 处理 |
|--------|------|
| `jd_id` | 移除；由 `spu_id` + `sku_id` 替代 |
| `current_price_at_follow` | 重命名为 `anchor_price` |
| `unique_together (device_id, product_id)` | 改为 scope 维度唯一 |

### 3.4 迁移策略

1. 新建 migration `000X_myfollow_scope_redesign.py`：
   - Add 新字段（`spu_id`, `sku_id`, `scope`, `shop_name`, `platform`, `title`, `anchor_price`）
   - 数据回填：对旧行 `product_id=jd-{pk}` → 查 `ProductSKU` 填 `spu_id`、`sku_id`，`scope='sku'`（与旧行为最接近）
   - Drop `jd_id`，Rename `current_price_at_follow` → `anchor_price`
   - 调整唯一约束
2. 无历史数据环境可直接 `DROP` 重建（与 `0003` 中 MyFollow 创建方式一致）。

---

## 4. 服务端 API（Follow 域内）

路由保持前缀 **`/api/v1/follow`**，仅扩展请求/响应体。Views 仍在 `compare/detail/views.py`，逻辑在 `compare/detail/follow.py`。

### 4.1 设备 ID

客户端新增 `services/deviceId.ts`（Follow 域）：

- 首次启动生成 UUID，写入 AsyncStorage `@device_id`
- 所有 follow 请求携带 `deviceId`

### 4.2 接口一览

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/follow` | 创建或更新订阅（upsert） |
| POST / DELETE | `/api/v1/follow/remove` | 取消订阅（软删除） |
| GET | `/api/v1/follow/status` | 查询是否已订阅（按 scope 维度） |
| GET | `/api/v1/follow/list` | **新增**：设备下有效订阅列表 |

### 4.3 POST `/api/v1/follow`

**Request**

```json
{
  "deviceId": "uuid",
  "spuId": "train_0",
  "scope": "spu",
  "skuId": null,
  "shopName": null,
  "platform": null,
  "productId": "jd-12345",
  "taskId": "task-xxx",
  "title": "商品标题快照",
  "targetPrice": 3500,
  "anchorPrice": 3999
}
```

| 字段 | 必填 | 默认 |
|------|------|------|
| deviceId | 是 | — |
| spuId | 是 | 可从 productId 服务端解析，但客户端应传 |
| scope | 否 | `spu` |
| skuId | scope=sku 时必填 | — |
| shopName / platform | scope=shop 时必填 | 本期 API 可返回 400「暂未开放」 |
| productId | 否 | 冗余，便于客户端回显 |
| targetPrice | 否 | 服务端可用 trend 规则补默认 |
| anchorPrice | 否 | 服务端可查 SKU 现价补默认 |

**Response `200`**

```json
{
  "id": 1,
  "deviceId": "uuid",
  "spuId": "train_0",
  "scope": "spu",
  "skuId": null,
  "shopName": null,
  "platform": null,
  "productId": "jd-12345",
  "taskId": "task-xxx",
  "title": "商品标题快照",
  "targetPrice": 3500,
  "anchorPrice": 3999,
  "isActive": true,
  "createdAt": "2026-06-07T12:00:00+00:00",
  "updatedAt": "2026-06-07T12:00:00+00:00"
}
```

**服务端校验（`follow.py`）**

1. `scope` 枚举校验
2. `scope=spu` → 强制 `skuId` 为空 / 0
3. `scope=sku` → 校验 `skuId` 存在且属于 `spuId`
4. `scope=shop` → 本期返回 `400 SHOP_SCOPE_NOT_AVAILABLE`
5. `spu_id` 解析兜底：仅传 `productId` 时，用 `get_product_sku` 反查（兼容旧客户端）

### 4.4 GET `/api/v1/follow/status`

**Query**：`deviceId`, `spuId`, `scope`（默认 `spu`）, 可选 `skuId` / `shopName` / `platform`

**Response**

```json
{
  "following": true,
  "follow": { }
}
```

`following=false` 时 `follow` 为 `null`。

### 4.5 GET `/api/v1/follow/list`

**Query**：`deviceId`, 可选 `scope`

**Response**

```json
{
  "items": [ { /* Follow 对象 */ } ],
  "total": 1
}
```

供「降价提醒」Tab 与服务端同步展示。

### 4.6 POST `/api/v1/follow/remove`

Body 与 status 查询参数一致，按 scope 维度取消。

### 4.7 预留：`check_price_alerts()`

本期仍返回 `0`；文档化将来扫描逻辑，便于与 scope 对齐：

```text
scope=spu  → min(ProductSKU.price where spu.spu_id = ?)
scope=sku  → ProductSKU.price where pk = ?
scope=shop → min(price) where spu + shop_name (+ platform)
```

---

## 5. 客户端设计

### 5.1 模块边界（仅改动以下路径）

```text
client/src/
├── types/follow.ts              # 新增
├── types/notification.ts        # 扩展或桥接 Follow 类型
├── services/deviceId.ts         # 新增
├── services/follow.ts             # 新增：API 封装
├── services/notifications.ts    # 保留权限/本地通知；订阅数据源改 follow
├── components/
│   ├── PriceAlertConfirmSheet.tsx # 新增：确认弹窗
│   └── PriceAlertRow.tsx          # 改为打开弹窗，非直接 toggle
├── screens/
│   ├── ProductDetailScreen.tsx  # 接入弹窗 + 导航
│   ├── PriceAlertSettingsScreen.tsx # 新增：更多设置
│   └── PriceAlertScreen.tsx     # 列表改读 follow API + 本地缓存
└── navigation/types.ts          # 新增路由 PriceAlertSettings
```

不修改：`purchasePlan.ts`、`priceTrend.ts` 服务端、recall、rerank 等。

### 5.2 交互流程

```mermaid
sequenceDiagram
  participant U as 用户
  participant D as ProductDetailScreen
  participant S as PriceAlertConfirmSheet
  participant P as PriceAlertSettingsScreen
  participant F as follow API
  participant N as notifications

  U->>D: 点击「开启降价提醒」
  D->>S: 打开弹窗（展示有望达到最低价）
  alt 确认通知
    U->>S: 确认通知
    S->>N: requestNotificationPermission
    S->>F: POST /follow (scope=spu, 默认目标价)
    F-->>S: Follow 对象
    S->>D: 关闭弹窗，更新已订阅态
  else 更多设置
    U->>S: 更多设置
    S->>P: navigate(PriceAlertSettings)
    U->>P: 调整目标价 / scope(sku)
    U->>P: 保存并开启
    P->>F: POST /follow
    P->>D: goBack + 刷新状态
  end
```

### 5.3 确认弹窗 `PriceAlertConfirmSheet`

**触发入口**（统一走 `openPriceAlertFlow()`，替换原 `handleToggleAlert` 开启分支）：

- 价格走势区 `PriceAlertRow`
- 购买方案 `wait_alert` 按钮

**布局（Bottom Sheet / Modal）**

```text
┌─────────────────────────────────────┐
│  降价提醒                        ✕  │
├─────────────────────────────────────┤
│  [主图缩略]  商品标题（一行）        │
│                                     │
│  有望达到最低价                      │
│  ¥ 3,500                            │  ← targetPrice（大号）
│  当前 ¥3,999 · 30天最低 ¥3,571      │
│  预计可省 ¥499                       │
│                                     │
│  同款全网任一渠道降至目标价时将通知您  │  ← scope=spu 说明
├─────────────────────────────────────┤
│  [ 更多设置 ]    [ 确认通知 ]        │
└─────────────────────────────────────┘
```

**已订阅态**：点击入口不再弹窗，改为 Alert「已开启降价提醒」+ 操作「管理」跳转设置页 / 「关闭提醒」。

**确认通知逻辑**

1. 请求通知权限（沿用 `notifications.ts`）
2. `POST /api/v1/follow`，body 见 §4.3
3. 成功：Toast / Alert「降价提醒已开启」；**不再** scheduling 15 秒 demo 通知（或保留为 debug 开关）
4. 失败：展示 API 错误，不写入本地

### 5.4 设置页 `PriceAlertSettingsScreen`

**路由参数**

```typescript
type PriceAlertSettingsParams = {
  item: ProductItem;
  taskId: string;
  trend: PriceTrendResponse | null;
  /** 从弹窗传入的草稿，可空 */
  draft?: Partial<FollowUpsertPayload>;
};
```

**表单字段（本期）**

| 区块 | 字段 | 控件 | 说明 |
|------|------|------|------|
| 商品信息 | 标题、当前价、30天最低 | 只读 | — |
| 提醒范围 | scope | 分段控件 | `spu`（默认）/ `sku`；`shop` 置灰「即将推出」 |
| 目标价 | targetPrice | 数字输入 + 快捷 chips | 建议值：98% 最低、95% 最低、自定义 |
| 说明 | — | 文案 | scope=spu：「任一渠道最低价」；scope=sku：「仅当前店铺报价」 |
| 操作 | — | 主按钮 | 「保存并开启提醒」→ POST /follow |
| 操作 | — | 次按钮 | 已订阅时显示「关闭提醒」→ remove |

**scope=sku 时**：自动填 `skuId`（从 `item.id` 解析 `jd-{pk}`）、`shopName` 只读展示。

### 5.5 `PriceAlertScreen`（Tab 列表）

1. 优先 `GET /follow/list?deviceId=`
2. 网络失败时降级读 AsyncStorage 缓存（可选，Follow 域内实现）
3. 列表项展示：标题、`scope` 标签、目标价、订阅时间
4. 左滑或按钮「取消」→ `follow/remove`

### 5.6 类型定义（草案）

```typescript
// client/src/types/follow.ts

export type FollowScope = 'spu' | 'sku' | 'shop';

export interface PriceFollow {
  id: number;
  deviceId: string;
  spuId: string;
  scope: FollowScope;
  skuId: number | null;
  shopName: string | null;
  platform: string | null;
  productId: string | null;
  taskId: string | null;
  title: string | null;
  targetPrice: number | null;
  anchorPrice: number;
  isActive: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface FollowUpsertPayload {
  deviceId: string;
  spuId: string;
  scope?: FollowScope;
  skuId?: number | null;
  shopName?: string | null;
  platform?: string | null;
  productId?: string;
  taskId?: string;
  title?: string;
  targetPrice?: number;
  anchorPrice?: number;
}
```

### 5.7 环境变量

在 `client/.env.dev` 增加（实现阶段）：

```env
EXPO_PUBLIC_FOLLOW_PATH=/api/v1/follow
EXPO_PUBLIC_FOLLOW_LIST_PATH=/api/v1/follow/list
EXPO_PUBLIC_FOLLOW_STATUS_PATH=/api/v1/follow/status
EXPO_PUBLIC_FOLLOW_REMOVE_PATH=/api/v1/follow/remove
```

---

## 6. 服务端实现要点（Follow 域内）

### 6.1 文件清单

| 文件 | 改动 |
|------|------|
| `compare/models.py` | 重定义 `MyFollow` |
| `compare/migrations/000X_*.py` |  schema 迁移 |
| `compare/detail/follow.py` | 重写 CRUD + scope 校验 + list |
| `compare/detail/views.py` | 扩展 follow views + list view |
| `compare/detail/urls.py` | 增加 `follow/list` |
| `compare/detail/__init__.py` | 导出 `list_follows` 等 |
| `scripts/test_detail.ps1` | 更新 follow 冒烟用例 |

**不改动**：`price_trend.py`、`purchase_plan.py`、`recall/*`、`intake/*` 等。

### 6.2 核心函数

```python
# compare/detail/follow.py（草案）

def resolve_follow_keys(product_id: str) -> tuple[str, int | None]:
    """productId → (spu_id, sku_pk)"""

def upsert_follow(device_id, spu_id, scope='spu', ...) -> dict

def remove_follow(device_id, spu_id, scope='spu', sku_id=None, ...) -> bool

def get_follow_status(device_id, spu_id, scope='spu', ...) -> dict | None

def list_follows(device_id, scope=None) -> list[dict]

def check_price_alerts() -> int:  # 仍 stub
    ...
```

### 6.3 默认目标价

服务端 upsert 时若未传 `targetPrice`：

1. 有 `product_id` → 调 `_price_and_spu_id` 取现价
2. 查 `PriceSnapshot` / 商品 `history_low_price`（detail 域已有工具）得参考最低价
3. 默认 `round(ref_low * 0.98)`

---

## 7. 分期计划

### Phase 1 — 数据与 API（后端）

- [ ] Migration + 模型
- [ ] 重写 `follow.py` CRUD
- [ ] API：upsert / remove / status / list
- [ ] 更新 `test_detail.ps1`
- [ ] 更新 `docs/API.md` §5.6.3 响应示例

### Phase 2 — 客户端接入

- [ ] `deviceId` + `services/follow.ts`
- [ ] `PriceAlertConfirmSheet`
- [ ] `PriceAlertSettingsScreen` + 导航
- [ ] `ProductDetailScreen` / `PriceAlertRow` / `PurchasePlanSection` 接入
- [ ] `PriceAlertScreen` 列表同步

### Phase 3 — 预留（不阻塞上线）

- [ ] `scope=shop` API 开放 + 设置页启用
- [ ] `check_price_alerts` + 推送
- [ ] `user_id` 与账号打通

---

## 8. 验收标准

### 8.1 后端

1. `POST /follow` 默认 `scope=spu`，同一 `deviceId+spuId+scope` 重复提交为 upsert。
2. `scope=sku` 时唯一键与 `spu` 级订阅可并存。
3. `scope=shop` 返回明确错误码，不写入 DB。
4. `GET /follow/list` 仅返回 `is_active=true`。
5. `test_detail.ps1` 全流程通过。

### 8.2 客户端

1. 详情页点击提醒 → 弹出确认 Sheet，展示目标价与节省文案。
2. 「确认通知」成功后，详情页显示已订阅；重启 App 后状态仍正确（服务端 status）。
3. 「更多设置」进入设置页，修改目标价与 scope(sku) 后保存生效。
4. 降价提醒 Tab 展示服务端列表，取消后详情页状态同步。
5. 未授权通知时，引导授权且不调用 POST /follow（或调用后标记待推送，二选一需在实现时定稿）。

### 8.3 回归

- `price-trend`、`purchase-plan` 接口与 UI 行为与改动前一致。
- 其他模块测试用例无新增失败。

---

## 9. 待决事项（实现前确认）

| # | 问题 | 建议默认 |
|---|------|----------|
| 1 | 无效 `productId`（SKU 不存在）能否订阅？ | **不允许**：`resolve_follow_keys` 返回空，需有效 `jd-{sku_pk}` |
| 2 | 通知权限拒绝时是否仍写入 follow？ | **写入**（服务端记录订阅），权限仅影响本地推送 |
| 3 | 是否保留 AsyncStorage 双写？ | Phase 2 仅服务端；AsyncStorage 作离线缓存可选 |
| 4 | 唯一索引 NULL 处理 | `sku_id=0` sentinel |

---

## 10. 文档与 API 索引更新清单

实现完成后同步：

- [ ] `docs/API.md` — Follow 章节请求/响应
- [ ] `docs/PRODUCT_DETAIL.md` — follow 请求体与 UI 说明
- [ ] `docs/TRACELINK.md` — 新增客户端 follow 文件
- [ ] `docs/SHOPPING_ADVICE_FLOW.md` — 标记客户端已接 `/follow`

---

*文档版本：v1.0 · 2026-06-07*
