# 三层决策链路 — 平台总结 / 平台商品 / 商品决策

> 关联文档：[SHOPPING_ADVICE_FLOW.md](./SHOPPING_ADVICE_FLOW.md) · [RECALL_LAYER.md](./RECALL_LAYER.md) · [RERANK.md](./RERANK.md) · [ARCHITECTURE.md](./ARCHITECTURE.md)

本文档说明识图比价链路中的**三层决策架构**：各层只回答一个问题、职责不重叠；以及平台总结 API、延迟 rerank、客户端页面与数据结构。

---

## 1. 第一性原理与职责边界

用户进入识物比价链路时，真正想解决的是三个问题：

| 顺序 | 用户问题 | 决策层 | 输出类型 | 禁止输出 |
|------|----------|--------|----------|----------|
| 1 | 先去哪看？ | **平台总结层** | 平台入口建议 | 具体 SKU 购买结论 |
| 2 | 在该平台里先看哪些？ | **平台商品层** | 货架式 SKU 排序 | 重复讲平台结论 |
| 3 | 这件到底买不买？ | **商品决策层** | 购买方案 | — |

**渐进式披露**：前一层只给当前粒度合适的信息，不把后续层的结论硬塞进前一层。

| 用户说法 | 代码/页面 | 是否 LLM（v1） |
|----------|-----------|----------------|
| 立即比价 | `PlatformSelectScreen` | 否，规则统计 |
| 比价列表 / 综合推荐 | `ProductListScreen` + rerank | rec 引擎（非 LLM 文案） |
| 购买方案 | `ProductDetailScreen` + `GET /purchase-plan` | 可选 DeepSeek Agent |

---

## 2. 端到端流程

```mermaid
flowchart TD
  subgraph intake [识图]
    A[Camera / Preview] --> B[RecognitionResultScreen]
  end

  subgraph layer1 [平台总结层]
    B -->|立即比价| C[PlatformSelectScreen]
    C -->|GET platform-summary| S1[Recall only + 按 platform 聚合]
  end

  subgraph layer2 [平台商品层]
    C -->|进入 XX 看商品| D[ProductListScreen platform=X]
    B -->|SmartCards 最低价等| E[ProductListScreen 无 platform]
    D -->|POST products + platform| S2[Recall → 过滤平台 → Rerank 子集]
    E -->|POST products| S3[Recall → Rerank 全量]
  end

  subgraph layer3 [商品决策层]
    D --> F[ProductDetailScreen]
    E --> F
    F -->|GET price-trend| G[价格走势]
    F -->|GET purchase-plan| H[购买方案]
  end

  style C fill:#e8f5e9,stroke:#388e3c
  style F fill:#e8f4fd,stroke:#1976d2
```

### 2.1 入口差异（重要）

| 入口 | 导航目标 | rerank 范围 |
|------|----------|-------------|
| 识别结果页 **「立即比价」** | `PlatformSelect` → `ProductList`（带 `platform`） | **仅所选平台 SKU 子集** |
| **SmartCards**（最低价 / 官方 / 热销等） | 直达 `ProductList`（无 `platform`） | **全量**（与改造前一致） |
| 首页个性化推荐 | 直达 `ProductDetail` | 独立链路 |

SmartCards 仍走 [`cardNavigation.ts`](../client/src/utils/cardNavigation.ts)，**不经过**平台选择页。

---

## 3. 平台总结层

### 3.1 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/platform-summary?taskId=` | 平台聚合统计 + 规则排名 |

**服务端流水线**（[`fetch_platform_summary`](../server/compare/recall/service.py)）：

```text
recall_flat_items(taskId, card_id=lowest_price)   # 向量召回 → 扁平 SKU，取价升序前 50
  → build_platform_summary(taskId, items)         # 按 platform 分组 + 五类统计 + 排名
  → JSON（不调用 get_recommend_ranker）
```

路由：[`server/compare/recall/urls.py`](../server/compare/recall/urls.py) · 视图：[`views.platform_summary_view`](../server/compare/recall/views.py)

### 3.2 平台 key 与展示名

SKU 表字段 `ProductSKU.platform`（如 `jd` / `tmall` / `pdd` / `shopify`）映射为：

| platformKey | platformLabel（展示） |
|-------------|----------------------|
| `jd` | 京东 |
| `tmall` | 天猫 |
| `taobao` | 淘宝 |
| `pdd` | 拼多多 |
| `suning` | 苏宁 |
| `shopify` | Shopify |

映射逻辑：[`server/compare/recall/mapper.py`](../server/compare/recall/mapper.py) 中 `normalize_platform_key` / `platform_label_from_key`。  
列表项同时携带 `platformKey`（API 过滤）与 `platform`（展示 label）。

### 3.3 五类统计与规则排名（v1）

核心模块：[`server/compare/recall/platform_summary.py`](../server/compare/recall/platform_summary.py)

| 维度 | 响应字段 | 计算规则 |
|------|----------|----------|
| 召回能力 | `recallCount`, `highConfidenceCount` | SKU 数；`recallScore >= PLATFORM_SUMMARY_HIGH_CONFIDENCE`（默认 **0.75**） |
| 价格力 | `minPrice`, `avgPrice`, `priceBand`, `priceRank` | 跨平台比较；`priceBand` 为「偏低 / 居中 / 偏高」 |
| 折扣力（DB 真实优惠） | `hasCoupon`, `maxSavings`, `discountTags` | [`compare_task_platforms`](../server/compare/commerce/offer_comparator.py) → `compute_offer_for_sku`；`maxSavings = list_price - final_reachable_price` |
| 特征标签 | `tags[]` | 低价优先 / 选择多 / 自营稳 / 折扣强（规则触发） |
| 综合排名 | `rank`, `score`, `recommendReason` | 加权：`0.35×价格力 + 0.25×召回 + 0.25×折扣 + 0.15×标签` |

`recommendReason` 仅为**平台入口建议**（如「建议优先去京东浏览…」），不含「现在就买某件」类文案。

### 3.4 响应示例

```json
{
  "taskId": "f4be8bd0-…",
  "totalSkuCount": 42,
  "recommendedPlatformKey": "jd",
  "platforms": [
    {
      "platformKey": "jd",
      "platformLabel": "京东",
      "rank": 1,
      "score": 0.7821,
      "recommendReason": "建议优先去 京东 浏览：召回 12 件相关商品，最低价 ¥459，价格偏低。",
      "recallCount": 12,
      "highConfidenceCount": 8,
      "minPrice": 459,
      "avgPrice": 512.5,
      "priceBand": "偏低",
      "priceRank": 1,
      "hasCoupon": true,
      "maxSavings": 86,
      "discountTags": ["券", "满减"],
      "tags": ["低价优先", "自营稳"]
    }
  ],
  "_meta": {
    "taskVersion": 1,
    "recallBackend": "vector",
    "recallStatus": "ready"
  }
}
```

TypeScript 类型：[`client/src/types/platformSummary.ts`](../client/src/types/platformSummary.ts)

---

## 4. 平台商品层（延迟 rerank）

### 4.1 API 扩展

`POST /api/v1/products` 请求体新增：

| 字段 | 类型 | 说明 |
|------|------|------|
| `platform` | `string?` | 平台 key，如 `jd`；有则先过滤再 rerank |
| `skipRerank` | `boolean?` | 调试/内部；正常客户端不传 |

客户端类型：[`FetchProductsParams`](../client/src/types/product.ts)

### 4.2 流水线（[`list_ranked_products`](../server/compare/recall/service.py)）

```text
recall_flat_items(taskId, card_id)     # 与平台总结共享 recall 缓存（cardId 不同则独立）
  → filter_by_platform(items, platform)   # 有 platform 时
  → _recommend_rerank(items)                # skipRerank=false 时
  → apply_filters / apply_sort / 分页
```

| 场景 | `platform` | rerank |
|------|------------|--------|
| 平台选择 → 商品列表 | 有 | 该平台子集 |
| SmartCards → 商品列表 | 无 | 全量 |
| `GET platform-summary` | — | **永不 rerank** |

平台过滤：[`filter_by_platform`](../server/compare/filters/product_filters.py)  
rerank 侧双保险：`client_filters_to_rec` 传入 `platform_include`。

### 4.3 缓存

| 缓存 | 模块 | 键组成 |
|------|------|--------|
| recall-only | [`list_cache.py`](../server/compare/recall/list_cache.py) `recall:*` | `taskId` + `taskVersion` + `recallBackend` + `cardId` |
| 全量排序结果 | `list_cache` 主键 | 上述 + `filters` + `sort*` + `cardId` + **`platform`** |

TTL：`PRODUCTS_LIST_CACHE_TTL`（默认 300 秒）。  
平台总结与带 `platform` 的列表请求可复用同一次 recall，避免重复向量检索。

---

## 5. 商品决策层

**本次未改动**。进入 `ProductDetailScreen` 后：

1. `GET /api/v1/price-trend` — 30 日走势  
2. `GET /api/v1/purchase-plan` — 购买方案（规则 / 可选 LLM）

详见 [SHOPPING_ADVICE_FLOW.md](./SHOPPING_ADVICE_FLOW.md)。

---

## 6. 客户端实现

### 6.1 路由

[`client/src/navigation/types.ts`](../client/src/navigation/types.ts)：

```typescript
PlatformSelect: {
  taskId: string;
  cardAction?: SmartCardAction;
  attributes?: ProductAttributes;
  filters?: ProductFilters;
};
ProductList: {
  // …原有字段
  platform?: string;
  platformLabel?: string;
};
```

注册：[`RootNavigator.tsx`](../client/src/navigation/RootNavigator.tsx)

### 6.2 关键文件

| 文件 | 职责 |
|------|------|
| [`RecognitionResultScreen.tsx`](../client/src/screens/RecognitionResultScreen.tsx) | `handleCompareNow` → `PlatformSelect` |
| [`PlatformSelectScreen.tsx`](../client/src/screens/PlatformSelectScreen.tsx) | 横向分页平台卡片 + 「进入 XX 看商品」 |
| [`PlatformSummaryCard.tsx`](../client/src/components/PlatformSummaryCard.tsx) | 五类信息 UI |
| [`constants/platforms.ts`](../client/src/constants/platforms.ts) | 各平台 accent 色 / 图标 |
| [`services/platformSummary.ts`](../client/src/services/platformSummary.ts) | `GET /platform-summary` |
| [`ProductListScreen.tsx`](../client/src/screens/ProductListScreen.tsx) | 传 `platform`；标题 / `PriceStatsBar` 文案适配 |
| [`mocks/platformSummary.ts`](../client/src/mocks/platformSummary.ts) | Mock 模式演示 |

### 6.3 UI 原则

- 平台选择页：左右滑动切换平台，排名 #1 默认首页；不同平台 accent 色不同，布局 token 与 [`theme.ts`](../client/src/constants/theme.ts) 统一。
- 有 `platform` 时列表洞察栏「全网最低」改为「**平台最低**」。
- 平台选择页**不出现** SKU 级购买推荐。

---

## 7. 与 Cloudinary / 识图链路的隔离

| 能力 | 目录/命令 | 与三层决策的关系 |
|------|-----------|------------------|
| 商品图上传 Cloudinary | `upload_spu_images_cloudinary` | 只写 `ProductSPU.image_url`，不参与 recall/rerank |
| 识图 intake | `compare/intake/` | 产出 `RecognitionTask`；平台总结只**读** task |
| 购买决策 LLM | `compare/llm/purchase_decision/agent.py` | 仅在详情层触发 |
| 平台选择 LLM | `compare/llm/platform_selection/agent.py` | 仅在平台总结层触发 |

三层决策改造**不触碰** Shopify 导入与 Cloudinary 批量上传命令。

---

## 8. 联调与冒烟

### 8.1 服务端

```powershell
cd server
python manage.py runserver 0.0.0.0:8000

# 写入优惠数据（deviceId 与 App 一致；taskId 为识图后会话 ID）
python manage.py seed_promotions --device-id <客户端UUID> --task-id <taskId>

# 平台总结（替换为真实 taskId / deviceId）
curl "http://127.0.0.1:8000/api/v1/platform-summary?taskId=<taskId>&deviceId=<deviceId>"

# 平台内列表
curl -X POST http://127.0.0.1:8000/api/v1/products `
  -H "Content-Type: application/json" `
  -d '{"taskId":"<taskId>","platform":"jd","page":1,"pageSize":10}'

# SmartCards 路径（无 platform，全量 rerank）
curl -X POST http://127.0.0.1:8000/api/v1/products `
  -H "Content-Type: application/json" `
  -d '{"taskId":"<taskId>","cardAction":{"type":"lowest_price"},"page":1}'
```

### 8.2 客户端路径

1. 识别 → **立即比价** → 平台选择（可左右滑）  
2. **进入平台** → 列表仅该平台 SKU  
3. SmartCards「最低价」→ 仍跨平台混合列表  
4. 列表 → 详情 → 购买方案 / 价格走势正常  

Mock：`EXPO_PUBLIC_APP_MODE=mock` 无需后端即可演示平台选择页。

---

## 9. 常见问题

### 9.1 `platform-summary` 返回空平台列表

日志出现 `recall engine: import failed: No module named 'transformers'` 时，向量召回未就绪，recall 结果为空，平台总结无数据可聚合。

**处理**：按 [RECALL_VECTOR.md](./RECALL_VECTOR.md) / [GETTING_STARTED.md](./GETTING_STARTED.md) 安装 recall 依赖与产物；或确认 DB 中有 `ProductSKU` 且 `platform` 字段已回填。

### 9.2 平台总结有数据，但进入平台后列表为空

检查 `platform` 参数是否与 `platformKey` 一致（如 `jd` 而非 `京东`）。客户端从 `PlatformSummary.platformKey` 传入，一般无此问题。

### 9.3 卡片折扣与 AI 建议不一致？

确认已执行 `seed_promotions --device-id <客户端UUID> --task-id <taskId>`，且 recall 命中的 `spuId` 在 `*_promotions` 表中有记录。未 seed 时 `maxSavings` 为 0，AI 可能显示「暂无优惠」。

### 9.4 如何准备测试优惠数据？

```powershell
python manage.py seed_promotions --device-id test-device-detail
python manage.py seed_promotions --device-id <客户端UUID> --task-id <taskId> --clear
```

`--task-id` 会从 recall 结果提取 `spuId`，为各平台写入 SPU 级通用券（需先领券）。

---

## 10. 后续扩展（未实现）

| 项 | 说明 |
|----|------|
| SmartCards 走平台选择 | 统一三层体验（产品可选） |
| 外部营销 API 同步 | 替换 `seed_promotions` 手工写入 |
| `providers/price_insight.py` | 可与平台总结或列表洞察合并 |

---

## 11. 文件溯源

| 层级 | 新建 | 修改 |
|------|------|------|
| 平台总结 API | `server/compare/recall/platform_summary.py` | `recall/views.py`, `recall/urls.py`, `recall/service.py`, `recall/__init__.py` |
| 延迟 rerank | — | `recall/service.py`, `recall/list_cache.py`, `recall/mapper.py`, `filters/product_filters.py` |
| 平台选择 UI | `PlatformSelectScreen.tsx`, `PlatformSummaryCard.tsx`, `platformSummary.ts`, `types/platformSummary.ts`, `constants/platforms.ts`, `mocks/platformSummary.ts` | `RootNavigator.tsx`, `navigation/types.ts`, `RecognitionResultScreen.tsx`, `constants/config.ts` |
| 平台商品列表 | — | `ProductListScreen.tsx`, `PriceStatsBar.tsx`, `types/product.ts`, `mocks/products.ts` |
| 商品决策 | — | **无** |
