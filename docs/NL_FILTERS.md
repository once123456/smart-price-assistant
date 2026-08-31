# 自然语言筛选与 rec 过滤统一说明

> 列表 NL：[LLM.md](./LLM.md) · 重排引擎：[RERANK.md](./RERANK.md) · 架构总览：[ARCHITECTURE.md](./ARCHITECTURE.md)

本文档说明 **比价列表自然语言** 与 **rec 重排内过滤** 的两套机制、当前如何衔接，以及逐步收敛到 **同一套 `filters` 契约** 的路线。

---

## 1. 现状：两条 NL 路径

| 路径 | 触发时机 | 实现 | 输出形态 |
|------|----------|------|----------|
| **A. 列表 NL（主路径）** | 用户在 `NlSearchBar` 输入 → `POST /api/v1/nl-filter` | `get_nl_parser()` → **`LlmNlParser`** → `compare/llm/nl_query/agent`（DeepSeek + 工具） | 客户端 **`ProductFilters`**：`minPrice`、`maxPrice`、`shop`、`minRating`、`keyword`、`color`、`excludeBrands` 等 |
| **B. rec 查询理解（重排内）** | 仅 rec 独立 API / 评测传入 `raw_text` 时 | **`QueryFilterParser`**（规则）；可选 **`LLMQueryFilterParser`** | rec 协议：`query.filters` + `preferences` + `structured_attrs` |

**线上比价列表**：路径 **A** 负责把用户自然语言变成结构化筛选；路径 **B** 仅在适配层把 **已结构化的 filters** 映射进 rec，**不应**再对用户原句做第二次规则解析（见 §4）。

```mermaid
flowchart TB
  subgraph client [Client]
    NL[NlSearchBar]
    PL[POST /products]
  end
  subgraph api [Django API]
    NLF[nl-filter]
    PROD[products]
  end
  subgraph nl [列表 NL]
    Agent[nl_query DeepSeek]
    Tools[apply_list_filters / set_list_sort]
  end
  subgraph recall [recall]
    Cache[list_cache]
    List[list_ranked_products]
    Map[client_filters_to_rec]
  end
  subgraph rec [rec vendor]
    RS[RerankService]
    QFP[QueryFilterParser 仅独立API]
  end
  NL --> NLF --> Agent --> Tools
  Agent -->|filters sortBy| client
  client --> PL --> PROD --> Cache --> List
  List --> Map --> RS
  RS -.->|勿重复解析已映射 filters| QFP
```

---

## 2. 路径 A：列表 NL（自然语言搜索引擎 Agent）

### 入口

- API：`POST /api/v1/nl-filter`
- Provider：[`server/compare/providers/nl_parser.py`](../server/compare/providers/nl_parser.py)
- Agent：[`server/compare/llm/nl_query/agent.py`](../server/compare/llm/nl_query/agent.py)，场景 `list_refine`
- 工具：[`server/compare/llm/nl_query/tools.py`](../server/compare/llm/nl_query/tools.py)
  - `apply_hard_filters` — 硬筛选（价格、颜色、品牌、容量、店铺等，由 Python 执行过滤）
  - `update_query_supplement` — 写入 `query_supplement_json`，**不覆盖**识图 `query_item_json`
  - `append_soft_preference` — 软偏好 + 多路扩召关键词
  - `set_list_sort`、`emit_nl_tag`
- 会话：[`server/compare/llm/nl_query/session.py`](../server/compare/llm/nl_query/session.py) — 标签累积与重建
- 规则回退：[`server/compare/llm/nl_query/rules.py`](../server/compare/llm/nl_query/rules.py)

### 意图分层

| 意图 | 示例 | 工具 | 影响 |
|------|------|------|------|
| hard_filter | 2000以下、256G、白色 | apply_hard_filters | filters 硬过滤 |
| attribute_recall | 换512G、要Pro版 | update_query_supplement | supplement + 多路召回 |
| soft_preference | 适合送礼、轻薄 | append_soft_preference | preferences + 扩召 + rerank 加权 |
| sort_only | 按价格从低到高 | set_list_sort | 仅排序 |

### 响应契约（客户端消费）

```json
{
  "filters": { "maxPrice": 2000, "storage": "256G" },
  "sortBy": "recommend",
  "interpretation": "已筛选 2000 元以内、256G",
  "intent": "mixed",
  "tag": { "id": "t_abc", "label": "2000元以下", "type": "hard_filter", "payload": { "maxPrice": 2000 } },
  "tags": [],
  "supplementJson": { "preferences": { "gift": 0.8 } },
  "triggerRecall": true,
  "persisted": true
}
```

客户端展示 `tags` 于搜索框下（可删除）；**`POST /api/v1/products`** 时携带 `filters`、`supplementJson`、`nlTags`、`triggerRecall`。

### 标签语义（`NlSearchTag`）

| type | 含义 | 删除行为 |
|------|------|----------|
| `hard_filter` | 单维度硬筛（价格/颜色/容量等） | 移除对应 `filters` 字段 |
| `soft_preference` | 模糊偏好（送礼/性价比等） | 移除 `preferences` 项，可能关闭扩召 |
| `attribute_recall` | 补充召回属性 | 移除 `supplementJson` 字段 |
| `sort_only` | 排序方式 | 移除排序标签（列表 sort 需手动恢复） |

- **多标签**：一句话含多条件时，规则层与 Agent 工具层按维度拆成多个 tag（如「2000以下 白色」→ 两个 chip）
- **跨轮叠加**：`parse_nl_filter` / Agent 接收 `existingTags`，`merge_tags_round` 合并；同 `hard_filter` key（如 `maxPrice`）新标签替换旧标签
- **删标签同步**：客户端删 chip 后 `POST /api/v1/nl-session` 写入 DB；`supplementJson: {}` 为显式空状态，**不**回退 `query_supplement_json`（见 `supplement_from_body`）
- **删光标签**：等价于无 NL——纯向量召回 + 默认重排；搜索框提交后清空输入，下一轮仅处理新句子 + 当前 chips
- **优惠券诊断**（平台页）：`python manage.py diagnose_promotions --task-id <id>` 或 `server/scripts/diagnose_promotions.ps1`

### 回退

`USE_REAL_LLM=false`、无 Key 或 Agent 异常 → [`parse_nl_filter`](../server/compare/llm/nl_query/rules.py)（规则 stub，能力弱于 Agent）。

联调：`server/scripts/test_llm_nl.ps1`、`test_llm_agent.ps1`。

---

## 3. 路径 B：rec `QueryFilterParser`

实现位置（运行时）：[`server/compare/rerank/vendor/rerank/query_understanding/filter_parser.py`](../server/compare/rerank/vendor/rerank/query_understanding/filter_parser.py)。

在 `RerankService._prepare_request` 中：

- 若存在非空 `query.raw_text`（或 `ocr_text`），则调用 `query_filter_parser.parse(...)`，结果 **合并** 进 `query.filters` / `preferences`（显式字段优先，见 `merge.py`）。
- 支持多轮 `nl_carryover`（rec 独立 API / 评测脚本场景）。

**设计用途**：rec 子系统单独接收自然语言 `RerankRequest`、离线评测、或未来「直连 rec HTTP」时使用。

**与列表 NL 的关系**：App 主链路适配层 **不设置** `ocr_text`/`raw_text`（识图标题在 `structured_attrs.title`），仅传 `query.filters` + 适配层后处理（见 §4）。

可选 LLM 版：`LLMQueryFilterParser`（DeepSeek + schema 校验 + 规则 fallback），见 `rec/docs/RERANK_V0_ARCHITECTURE.md`（备份文档）。**Django 列表链路默认未注入**，不替代路径 A。

---

## 4. 衔接层：`client_filters_to_rec`

统一实现：[`server/compare/filters/product_filters.py`](../server/compare/filters/product_filters.py)（`apply_product_filters`、`client_filters_to_rec`、`extract_adapter_meta`）。[`server/compare/rerank/mapper.py`](../server/compare/rerank/mapper.py) 的 `build_rerank_request` 调用上述模块。

`client_filters_to_rec` 将客户端 filters 转为 rec `query.filters`：

| 客户端 `ProductFilters` | rec `query.filters` | 备注 |
|-------------------------|---------------------|------|
| `minPrice` | `min_price` | |
| `maxPrice` | `max_price` | |
| `shop`（如「自营」） | `seller_include: [shop]` | 子串匹配语义由 rec 约束层处理 |
| `isSelfOperated: true` | `is_self_operated: true` | |
| `minRating` | 否 | 是（`apply_adapter_post_filters`） | 是 |
| `keyword` / `color` | `structured_attrs` + **post_filter** | 不触发 QueryFilterParser |
| `excludeBrands` | — | **待映射** rec `seller_exclude` 或结构化 attrs |

`build_rerank_request` 同时把 `query_item` + `attributes` 转为 `structured_attrs`（品牌、型号、类目等），供分桶与打分使用。

### 列表侧规则过滤（非 rec）

[`recall/mapper.apply_filters`](../server/compare/recall/mapper.py) 在 **非综合推荐** 排序，或 **rec 失败回退 `rule_v1`** 时执行（价格、店铺、关键词等）。

当 `sort=recommend` 且 **rec 成功**（`rerank_meta` 非空）时，**不再**调用 `apply_filters`，避免与 rec 约束重复（见 [`recall/service.py`](../server/compare/recall/service.py)）。

---

## 5. 比价列表结果缓存

为降低翻页成本，全量排序结果短时缓存在进程内：

| 项 | 说明 |
|----|------|
| 实现 | [`server/compare/recall/list_cache.py`](../server/compare/recall/list_cache.py) |
| 键 | `taskId` + `filters` + `sort` / `sortBy` / `sortOrder` + `cardId`（SHA256） |
| TTL | `PRODUCTS_LIST_CACHE_TTL`（默认 **300** 秒，`server/.env`） |
| 行为 | 首次 `POST /products` 完成召回 + 重排并缓存；后续同条件请求只 **切片分页**，不重复 rerank |

注意：修改 NL 筛选或排序后缓存键会变；TTL 内同条件翻页一致。

---

## 6. 统一原则（目标态）

1. **单一事实来源**：用户自然语言只在 **列表 NL（路径 A）** 解析一次，产出客户端 `filters` + 可选 `updates`。
2. **rec 只消费结构化数据**：`POST /products` → `client_filters_to_rec` → `query.filters`；`query.raw_text` 留空或仅用于无 NL 的 OCR 关键词补全。
3. **一套字段表**：以 `nl_query.tools._FILTER_KEYS` 与 rec `query.filters` 字段为对照，扩展 `client_filters_to_rec`（及反向文档），而不是在 rec 内再写一套中文规则。
4. **规则 fallback 分层**：列表 NL 失败 → `nl_query.rules`；rec 失败 → `rule_v1` + `apply_filters`；rec 内 `QueryFilterParser` 仅服务 rec 原生 API / 评测。

---

## 7. 收敛路线图（建议顺序）

| 阶段 | 内容 | 主要改动 |
|------|------|----------|
| **P0（当前）** | 文档 + 避免双次筛选 | 本文档；rec 成功跳过 `apply_filters`；列表缓存 |
| **P1** | 扩展映射 | `excludeBrands` → rec；`keyword`/`color` 进 `structured_attrs` 或专用 filter 键，**停止**写入 `raw_text` |
| **P2** | 共享 schema | 在 `compare/schemas/`（或文档表）维护「客户端 filters ↔ rec filters」对照；Agent 工具参数与 rec 白名单对齐 |
| **P3** | rec 侧只读 filters | `RerankService` 在 `query.filters` 已完整时跳过 `QueryFilterParser`（或 no-op parser） |
| **P4（可选）** | 直连 rec 场景的 NL | 仅 BFF/rec HTTP 入口注入 `LLMQueryFilterParser`；仍与 P2 schema 一致 |

---

## 8. 相关文件速查

| 文件 | 职责 |
|------|------|
| `compare/api/v1/views.py` | `nl_filter_view` |
| `compare/llm/nl_query/agent.py` | DeepSeek Agent |
| `compare/llm/nl_query/tools.py` | `apply_hard_filters` / `update_query_supplement` / `append_soft_preference` |
| `compare/llm/nl_query/session.py` | 标签会话与 `query_supplement_json` 持久化 |
| `compare/recall/multi_path.py` | 多路召回融合 |
| `compare/orchestration/effective_query.py` | 识图 JSON + supplement 合并 |
| `compare/llm/nl_query/rules.py` | NL 规则回退 |
| `compare/recall/service.py` | 列表流水线 + 缓存 + 条件 `apply_filters` |
| `compare/api/v1/views.py` | `nl_session_view` 删标签会话同步 |
| `compare/recall/catalog_search.py` | 中文关键词优先搜 `title_ch` / 类目中文 |
| `compare/recall/multi_path.py` | 多路融合（`hot_fallback` 默认关，`ENABLE_HOT_FALLBACK_RECALL` 可开） |
| `compare/rerank/mapper.py` | `client_filters_to_rec`、`build_rerank_request` |
| `compare/rerank/vendor/rerank/rerank_service.py` | `QueryFilterParser` 调用点 |
| `client/src/services/llmFilter.ts` | 调用 `nl-filter` |

---

## 9. 验证清单

- [ ] `test_llm_nl.ps1`：`nl-filter` 返回预期 `filters` / `sortBy`（需 runserver + Key）
- [ ] `test_recall.ps1`：同 `taskId`+`filters` 翻页第 2 页明显快于第 1 页（缓存命中）
- [x] rec 开启时：`get_recommend_ranker().name` 为 `rec_v0_recommend`；HTTP `_meta.rerankProvider` 为 `rec_v0.2.2`
- [x] 单测：`manage.py test compare.filters.tests compare.rerank.tests`
- [x] vendor 漂移：`server/scripts/diff-vendor-rec.ps1`（`install-deps.ps1` 安装后自动执行）
- [ ] `ENABLE_REC_RERANK=false`：回退 `rule_v1`，`apply_filters` 仍生效
