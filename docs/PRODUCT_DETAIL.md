# 商品详情域 — 模块说明与数据溯源

> 架构总览：[ARCHITECTURE.md](./ARCHITECTURE.md) · 文件溯源：[TRACELINK.md](./TRACELINK.md)

## 1. 模块职责

```text
compare/recall/          SmartCard + 商品列表召回（ProductSPU/SKU → ProductItem）
compare/detail/            商品详情增值：走势 / 购买方案 / 降价关注
compare/providers/         Agent / 预测模型接入位（stub）
```

```mermaid
flowchart TD
  List[POST /products] --> Mapper[recall/mapper.py]
  Mapper --> SPU[(ProductSPU/SKU)]
  Detail[ProductDetailScreen] --> Trend[GET /price-trend]
  Detail --> Plan[GET /purchase-plan]
  Detail --> FollowAPI[follow API]
  Trend --> DetailMod[detail/price_trend.py]
  Plan --> PlanMod[detail/purchase_plan.py]
  FollowAPI --> FollowMod[detail/follow.py]
  FollowMod --> MyFollow[(MyFollow)]
  DetailMod --> Snap[(PriceSnapshot)]
  PlanMod --> Cache[(PurchasePlanCache)]
```

| 模块 | 路径 | 职责 |
|------|------|------|
| 召回 + 卡片 | `compare/recall/` | smart-cards、products、mapper |
| 商品详情 | `compare/detail/` | 单商品查询（`product.py`）、价格走势、购买方案、关注 |

## 2. API 一览

| 方法 | 路径 | 说明 | 客户端现状 |
|------|------|------|-----------|
| GET | `/api/v1/price-trend?taskId=&productId=` | 30 日走势 + 统计 | 已调用 |
| GET | `/api/v1/purchase-plan?taskId=&productId=` | 购买方案列表 | 已调用 |
| POST | `/api/v1/follow` | 创建/更新降价关注（upsert） | 已调用 |
| POST/DELETE | `/api/v1/follow/remove` | 按 scope 取消关注 | 已调用 |
| GET | `/api/v1/follow/status` | 查询关注状态 | 已调用 |
| GET | `/api/v1/follow/list` | 设备订阅列表 | 已调用 |

### price-trend 响应（对齐 `client/src/types/priceTrend.ts`）

```json
{
  "productId": "jd-123",
  "title": "商品名",
  "currentPrice": 3999,
  "lowestPrice": 3799,
  "lowestPriceDaysAgo": 12,
  "points": [{ "date": "2026-04-24", "price": 3899 }],
  "forecastPoints": []
}
```

- `points`：优先读 `PriceSnapshot`；不足时用当前 DB 价做确定性占位曲线
- `forecastPoints`：预留，接价格预测模型后返回虚线数据（客户端图表尚未渲染）

### purchase-plan 响应（对齐 `client/src/types/purchasePlan.ts`）

```json
{
  "productId": "jd-123",
  "plans": [
    {
      "id": "buy_now",
      "type": "buy_now",
      "title": "...",
      "summary": "...",
      "detail": "...",
      "price": 3999,
      "recommended": true
    },
    {
      "id": "wait_alert",
      "type": "wait_alert",
      "summary": "...",
      "savingsText": "..."
    }
  ]
}
```

- 优先读 `PurchasePlanCache`；无缓存时用规则生成（逻辑对齐 mock）
- Agent 接入：`PURCHASE_PLAN_AGENT_URL` → `providers/purchase_plan_agent.py`

### follow 请求体（对齐 `client/src/types/follow.ts`）

```json
{
  "deviceId": "uuid",
  "spuId": "train_0",
  "scope": "spu",
  "skuId": null,
  "productId": "jd-123",
  "title": "商品标题快照",
  "taskId": "可选",
  "targetPrice": 3500,
  "anchorPrice": 3999
}
```

**客户端交互**：详情页 `PriceAlertRow` / 购买方案 `wait_alert` → `PriceAlertConfirmSheet` 确认弹窗 → 可选 `PriceAlertSettingsScreen` 调整 scope 与目标价。详见 [PRICE_FOLLOW.md](./PRICE_FOLLOW.md)。

## 3. 数据溯源表（UI 字段 → 服务端）

| UI 字段 | 来源 | 说明 |
|---------|------|------|
| `imageUrl` / `imageUrls` | `ProductSPU.image_url`（Cloudinary CDN） | 列表直接读库 |
| `price` | `ProductSKU.price` | 真实 DB |
| `rating` | `jd_goodcomment / jd_allcomment * 5` | 真实 DB |
| `sales` | `jd_allcomment` | 评论数作销量 proxy |
| `originalPrice` | `ProductSKU.original_price` | 无则 **不展示** 划线价 |
| `historyLowPrice` | `history_low_price` → `PriceSnapshot` min → 现价 | |
| `url`（进店） | `goods_url` 规范化 | 客户端 `ProductDetailScreen` 已接 `Linking` |
| 走势统计 | 由 `points` 派生 | |
| 购买方案文案 | 规则 / 未来 Agent + cache | |
| 降价提醒 | `GET/POST /follow*` + `MyFollow` | 客户端 `services/follow.ts`；权限仍走 `notifications.ts` |

## 4. 数据表

| 表 | 用途 |
|----|------|
| `ProductSPU` / `ProductSKU` | 商品池；`image_url`、`original_price`、`history_low_price` |
| `MyFollow` | 降价关注（`spu_id` + `scope` + `device_id`；迁移 `0010_myfollow_scope_redesign`） |
| `PriceSnapshot` | 日级价格快照，供真实走势 |
| `PurchasePlanCache` | Agent/规则生成的方案缓存 |

迁移：`compare/migrations/0003_jdgoods_media_prices.py`

## 5. Provider 预留

| Provider | 文件 | 开关 | 状态 |
|----------|------|------|------|
| 价格预测虚线 | `providers/price_forecast.py` | `ENABLE_PRICE_FORECAST` | stub |
| 购买方案 Agent | `providers/purchase_plan_agent.py` | `PURCHASE_PLAN_AGENT_URL` | stub |
| 降价推送 | `detail/follow.check_price_alerts()` | — | 空实现 |

注册：`get_price_forecast_provider()` / `get_purchase_plan_provider()`

## 6. 联调

```powershell
# 先启动 server
cd server
G:\miniconda3\envs\priceai\python.exe manage.py runserver 0.0.0.0:8000

# 召回 + 列表字段
.\scripts\test_recall.ps1

# 详情三接口 + follow
.\scripts\test_detail.ps1
```

Dev 客户端：识别 → 列表 → 详情，确认图片、星级、走势统计、购买方案区块有内容。

## 7. 待办（不在本次范围）

| 项 | 说明 |
|----|------|
| 客户端「进店」跳转 | 已实现 `openShopUrl` + `item.url` |
| `scope=shop` 开放 | 表结构已预留，设置页暂置灰 |
| 价格预测虚线 | 服务端 `forecastPoints` + 客户端 `PriceTrendChart` 渲染 |
| Agent 购买方案 | 实现 `AgentPurchasePlanProvider` HTTP 调用 |
| 定时降价检测 + 推送 | 实现 `check_price_alerts()` + 消息通道 |
| 原价/历史价真实采集 | 第三方 API 或导入管道写入 `original_price` / `PriceSnapshot` |
| SmartCard 扩至 6 种 | 会改变识别页展示，暂不实施 |
