# 购物信息模块 — 商品详情购买意见流程

> 关联文档：[PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md) · [LLM.md](./LLM.md) · [ARCHITECTURE.md](./ARCHITECTURE.md) · [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)

本文档说明用户**点进商品详情页之后**，系统如何给出**购买意见**（客户端文案为「购买方案」），以及购物信息模块各子模块之间的调用关系。

---

## 1. 概念对齐

| 用户说法 | 代码/文案 | 出现阶段 | 是否生成购买意见 |
|----------|-----------|----------|------------------|
| 购物建议 / 快捷入口 | `SmartCards`（识别结果页） | 识图 → 比价列表前 | **否**，仅导航入口 |
| 购买意见 / 购买方案 | `PurchasePlan`（商品详情页） | 进入详情后 | **是**，核心输出 |
| 列表综合推荐 | `sort=recommend` 重排 | 比价列表（平台内或全量） | **否**，影响排序，非详情意见 |
| 平台入口建议 | `PlatformSelectScreen` | 立即比价 → 平台选择 | **否**，仅「去哪看」 |

**架构要点**：详情页采用「**列表传参 + 详情双 API**」——基础商品信息来自导航参数 `ProductItem`，不再请求单商品接口；进入详情后**串行**拉取价格走势与购买方案。

---

## 2. 进入商品详情的路径

```mermaid
flowchart TD
  subgraph 识图主链路
    A[RecognitionResultScreen<br/>识别结果页] --> B[SmartCardsSection<br/>购物建议卡片]
    B -->|handleSmartCardAction| C[ProductListScreen<br/>比价列表 全量 rerank]
    C -->|ProductCard.onPress| D[ProductDetailScreen<br/>商品详情]
    A -->|立即比价| PS[PlatformSelectScreen<br/>平台选择]
    PS -->|进入平台| PL[ProductListScreen<br/>platform 内 rerank]
    PL --> D
  end

  subgraph 首页链路
    E[HomeScreen] --> F[PersonalizedRankSection<br/>个性化推荐]
    F -->|onItemPress| D
  end

  style PS fill:#e8f5e9,stroke:#388e3c
  style D fill:#e8f4fd,stroke:#1976d2
```

| 入口 | 文件 | 携带参数 |
|------|------|----------|
| 比价列表点击卡片 | `client/src/screens/ProductListScreen.tsx` | `{ item: ProductItem, taskId }` |
| 首页个性化推荐 | `client/src/screens/HomeScreen.tsx` | `{ item, taskId: HOME_RECOMMEND_TASK_ID }` |

`ProductItem` 来自 `POST /api/v1/products` 列表响应（召回 → 重排 → 筛选 → 分页），详情页直接复用，**不额外请求商品基础信息**。

---

## 3. 详情页：购买意见总流程

```mermaid
flowchart TD
  Start([用户进入 ProductDetailScreen]) --> Render[渲染路由参数 item<br/>价格/标题/图片/平台等]
  Start --> Load[useEffect → load]

  Load --> T1[fetchPriceTrend<br/>GET /price-trend]
  T1 --> T2[setTrend]
  T2 --> P1[fetchPurchasePlans<br/>GET /purchase-plan]
  P1 --> P2[setPlans]
  P2 --> A1[isPriceAlertEnabled<br/>本地 AsyncStorage]
  A1 --> Done[loading=false]

  T2 --> Chart[PriceTrendChart + PriceAlertRow]
  P2 --> Section[PurchasePlanSection<br/>购买方案区块]
  A1 --> Section

  Section --> UI{plans 非空?}
  UI -->|是| Cards[逐条展示方案卡片<br/>recommended=true 显示「推荐」徽章]
  UI -->|否| Empty[区块隐藏]

  style Section fill:#fff3e0,stroke:#f57c00
  style P1 fill:#fff3e0,stroke:#f57c00
```

### 3.1 客户端编排（核心代码）

`ProductDetailScreen.load()` 执行顺序：

1. `fetchPriceTrend(taskId, item.id, item.title)` → 30 日价格走势
2. `fetchPurchasePlans(taskId, item, trendRes)` → 购买方案（可将走势传给 Mock 层）
3. `getFollowStatus(spuId, scope)` → 降价提醒状态（服务端 `MyFollow`）

对应文件：

| 层级 | 文件 | 职责 |
|------|------|------|
| 屏幕 | `client/src/screens/ProductDetailScreen.tsx` | 编排 API、计算 `targetPrice`、渲染各区块 |
| 展示 | `client/src/components/PurchasePlanSection.tsx` | 购买方案 UI（图标、推荐徽章、降价提醒按钮） |
| 服务 | `client/src/services/priceTrend.ts` | 走势 API 封装 |
| 服务 | `client/src/services/purchasePlan.ts` | 购买方案 API 封装 |
| 类型 | `client/src/types/purchasePlan.ts` | `PurchasePlan` / `PurchasePlanType` |
| Mock | `client/src/mocks/purchasePlan.ts` | `EXPO_PUBLIC_APP_MODE=mock` 时规则对齐 |

---

## 4. 服务端：购买方案生成链路

```mermaid
flowchart TD
  API[GET /api/v1/purchase-plan<br/>?taskId=&productId=] --> View[purchase_plan_view<br/>detail/views.py]
  View --> Fetch[fetch_purchase_plans<br/>detail/purchase_plan.py]

  Fetch --> Cache{PurchasePlanCache<br/>有缓存?}
  Cache -->|是| ReturnCached[直接返回 plans_json]
  Cache -->|否| Resolve[resolve_detail_product_item<br/>detail/product.py]
  Resolve --> Trend[fetch_price_trend<br/>detail/price_trend.py]
  Trend --> Provider[get_purchase_plan_provider<br/>providers/registry.py]

  Provider --> LLM{USE_REAL_LLM + DeepSeek Key?}
  LLM -->|是| Agent[LlmPurchasePlanProvider<br/>→ run_purchase_decision_pipeline]
  LLM -->|否| HTTP{PURCHASE_PLAN_AGENT_URL?}
  HTTP -->|是| HttpAgent[AgentPurchasePlanProvider<br/>未实现]
  HTTP -->|否| Stub[RulePurchasePlanProvider<br/>返回空列表]

  Agent --> Norm[normalize_plans]
  Norm --> PlansEmpty{plans 非空?}
  Stub --> PlansEmpty
  HttpAgent --> PlansEmpty

  PlansEmpty -->|否| Rule[_rule_plans<br/>规则引擎]
  PlansEmpty -->|是| WriteCache[写入 PurchasePlanCache]
  Rule --> WriteCache
  WriteCache --> Response[JSON: productId + plans + source]

  style Rule fill:#fff3e0,stroke:#f57c00
  style Agent fill:#e8f5e9,stroke:#388e3c
```

### 4.1 Provider 优先级

`get_purchase_plan_provider()`（`server/compare/providers/registry.py`）：

```
LLM（DeepSeek Agent）> HTTP Agent URL > RulePurchasePlanProvider（空）→ detail 层 _rule_plans 回退
```

| Provider | 类 | 开关 | 当前状态 |
|----------|-----|------|----------|
| LLM Agent | `LlmPurchasePlanProvider` | `USE_REAL_LLM=true` + `DEEPSEEK_API_KEY` | 已实现，失败回退规则 |
| HTTP Agent | `AgentPurchasePlanProvider` | `PURCHASE_PLAN_AGENT_URL` | 未实现 |
| 规则占位 | `RulePurchasePlanProvider` | 默认 | 返回 `[]`，触发 `_rule_plans` |

---

## 5. 购买意见的规则逻辑（默认回退）

当 LLM / Agent 未启用或返回空时，`detail/purchase_plan.py` → `_rule_plans()` 生成方案。

### 5.1 核心判断

```python
current = trend.currentPrice 或 item.price
lowest  = trend.lowestPrice 或 item.historyLowPrice 或 current
near_low = current <= lowest * 1.05   # 现价是否接近 30 日最低（5% 以内）
wait_target = round(lowest * 0.98)      # 降价提醒目标价
```

### 5.2 生成的方案类型

| type | 标题示例 | recommended | 触发条件 |
|------|----------|-------------|----------|
| `buy_now` | 建议现在入手 / 当前价格可接受 | `near_low` 时为 `true` | 始终生成 |
| `wait_alert` | 等待降价提醒 | — | 始终生成；UI 可开启本地提醒 |
| `cross_platform` | 跨平台比价购买 | — | 始终生成 |
| `bundle` | 凑单满减方案 | — | 旗舰店或销量 > 5000 |

客户端 `PurchasePlanSection` 对 `recommended=true` 的方案显示「推荐」徽章，并使用高亮样式。

---

## 6. LLM Agent 购买意见（可选增强）

启用 DeepSeek 时，`run_purchase_decision_pipeline()` 预组装 `current_offer` 等上下文后调用 `run_purchase_decision_agent()`，由 Agent 通过 `submit_purchase_decision` 提交决策：

```mermaid
sequenceDiagram
  participant View as purchase_plan_view
  participant Orch as orchestrator
  participant Agent as purchase_decision/agent
  participant LLM as DeepSeek chat_with_tools
  participant Tools as purchase_decision/tools

  View->>Orch: run_purchase_decision_pipeline(taskId, productId)
  Orch->>Orch: assemble_purchase_context
  Orch->>Agent: run_purchase_decision_agent(ctx)
  Agent->>LLM: system + user prompt
  LLM->>Tools: submit_purchase_decision
  Tools->>Agent: ctx.purchase_decision
  Agent->>Agent: normalize_purchase_decision()
  Agent-->>Orch: decision 或 None（空则回退规则）
  Orch-->>View: decision + bestOfferSummary
```

| 组件 | 路径 |
|------|------|
| 编排入口 | `server/compare/commerce/orchestrator.py` |
| Agent 入口 | `server/compare/llm/purchase_decision/agent.py` |
| 提示词 | `server/compare/llm/purchase_decision/prompts.py` |
| 工具定义 | `server/compare/llm/purchase_decision/tools.py` |

约束：禁止编造价格，必须基于 `current_offer` 中预计算的优惠与可达价。

---

## 7. 端到端模块调用图

```mermaid
flowchart LR
  subgraph Client["客户端 (React Native)"]
    RDS[RecognitionResultScreen]
    SCS[SmartCardsSection]
    PLS[ProductListScreen]
    PC[ProductCard]
    PDS[ProductDetailScreen]
    PPS[PurchasePlanSection]
    PTC[PriceTrendChart]

    RDS --> SCS
    SCS --> PLS
    PLS --> PC
    PC --> PDS
    PDS --> PTC
    PDS --> PPS
  end

  subgraph Server["服务端 (Django compare)"]
    SCAPI[recall/smart_cards.py]
    PROD[recall/service.py]
    PT[detail/price_trend.py]
    PP[detail/purchase_plan.py]
    PROD_DB[(ProductSPU / ProductSKU)]
    SNAP[(PriceSnapshot)]
    CACHE[(PurchasePlanCache)]
    REG[providers/registry.py]
    LLM_A[llm/purchase_decision/agent.py]
  end

  SCS -.->|GET /smart-cards| SCAPI
  PLS -->|POST /products| PROD
  PROD --> PROD_DB
  PDS -->|GET /price-trend| PT
  PDS -->|GET /purchase-plan| PP
  PT --> SNAP
  PT --> PROD_DB
  PP --> CACHE
  PP --> PT
  PP --> REG
  REG --> LLM_A
  PP --> PROD_DB
```

### 7.1 API 一览（详情页相关）

| 方法 | 路径 | 详情页调用 | 说明 |
|------|------|------------|------|
| POST | `/api/v1/products` | 否（列表页） | 召回商品，产出 `ProductItem` |
| GET | `/api/v1/smart-cards` | 否 | 识别页购物建议卡片 |
| GET | `/api/v1/price-trend` | **是** | 30 日走势 + 统计 |
| GET | `/api/v1/purchase-plan` | **是** | 购买方案列表 |
| POST | `/api/v1/follow` | 已实现 | 客户端 `services/follow.ts` 已接入 |

---

## 8. 购买方案数据结构

对齐 `client/src/types/purchasePlan.ts`：

```typescript
type PurchasePlanType = 'buy_now' | 'wait_alert' | 'cross_platform' | 'bundle';

interface PurchasePlan {
  id: string;
  type: PurchasePlanType;
  title: string;       // 方案标题
  summary: string;   // 一行摘要（含价格对比）
  detail: string;    // 详细说明
  price?: number;
  savingsText?: string;
  recommended?: boolean;  // true → UI 显示「推荐」徽章
}
```

API 响应：

```json
{
  "productId": "jd-123",
  "plans": [ /* PurchasePlan[] */ ],
  "source": "rule | llm_v1 | agent_http"
}
```

---

## 9. 详情页 UI 区块与数据来源

| 区块 | 组件 | 数据来源 |
|------|------|----------|
| 主图轮播 | `ProductImageCarousel` | 路由 `item.imageUrls` / `imageUrl` |
| 价格/标题/类目 | 详情主卡片 | 路由 `item.*` |
| 销量/好评/历史低价 | 指标行 | 路由 `item.sales/rating/historyLowPrice` |
| 进店 | 店铺行 | 路由 `item.url` → `openShopUrl` |
| 价格走势 | `PriceTrendChart` | `GET /price-trend` |
| 降价提醒 | `PriceAlertRow` + `PriceAlertConfirmSheet` | 走势 + `follow.ts`（权限 `notifications.ts`） |
| **购买方案** | `PurchasePlanSection` | `GET /purchase-plan` |

---

## 10. 运行模式

| 配置 | 行为 |
|------|------|
| `EXPO_PUBLIC_APP_MODE=mock` | 客户端 `mocks/purchasePlan.ts` 本地规则，不调服务端 |
| `EXPO_PUBLIC_APP_MODE=dev` | 请求 `127.0.0.1:8000/api/v1/*` |
| `USE_REAL_LLM=true` + DeepSeek Key | 购买方案走 LLM Agent，失败回退 `_rule_plans` |
| `PurchasePlanCache` 命中 | 同 `productId` 直接返回缓存，跳过重算 |

---

## 11. 与 Shopify / 识图上传的关系

- **Shopify**：仅作为商品数据源，通过 `import_shopify_catalogue` 写入 `ProductSPU`/`ProductSKU`，为列表与详情提供底层数据；**不参与**购买方案生成逻辑。
- **图像上传任务**：识图链路（`intake/upload` → `recognize`）与详情购买方案**解耦**；详情页只消费已召回的 `productId` 与 `taskId`，可独立演进购物信息模块。

---

## 12. 待完善项（购物信息模块）

| 优先级 | 项 | 说明 |
|--------|-----|------|
| 中 | 真实降价推送 | 实现 `check_price_alerts()` + 消息通道（订阅数据已落库） |
| 高 | 购买方案个性化 | 结合用户偏好、浏览历史（当前规则仅基于价格走势） |
| 中 | HTTP Agent | 实现 `AgentPurchasePlanProvider` |
| 中 | 价格预测虚线 | `forecastPoints` + 图表渲染，增强「等 vs 买」判断 |
| 中 | 跨平台比价落地 | `cross_platform` 方案目前为文案建议，可接多平台召回 |
| 低 | SmartCard 扩展 | 识别页更多购物入口（与详情购买方案仍分离） |

---

## 13. 联调验证

```powershell
# 服务端
cd server
python manage.py runserver 0.0.0.0:8000

# 详情接口冒烟
.\scripts\test_detail.ps1
```

客户端路径：**识别 → 比价列表 → 点击商品 → 详情页**，确认「价格走势」与「购买方案」区块有内容；`buy_now` 在接近历史低价时应带「推荐」徽章。
