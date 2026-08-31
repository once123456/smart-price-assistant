# Recall 层数据边界

> 编排总览：[RECALL_LAYER.md](./RECALL_LAYER.md) · 向量部署：[RECALL_VECTOR.md](./RECALL_VECTOR.md) · 平台决策：[PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md) · 重排边界：[RERANK.md](./RERANK.md)

本文档描述 `server/compare/recall/` **允许读写的数据范围**、与上下游模块的**契约字段**，以及**禁止越界**的行为。用于联调排错、新功能接入与 Code Review。

---

## 1. 职责一句话

Recall 层只做一件事：**根据识图任务上下文，从商品库中找出相关 SKU，映射为客户端可用的商品结构，并编排列表/平台页 API**。

它不写识图结果、不写 NL 会话、不写关注/优惠状态、不训练模型。

---

## 2. 模块边界总图

```mermaid
flowchart TB
  subgraph inputs [只读输入]
    HTTP[HTTP 请求体 / Query]
    Task[(RecognitionTask)]
    SPU[(ProductSPU)]
    SKU[(ProductSKU)]
    Snap[(PriceSnapshot 只读)]
    FS[向量产物文件 gallery.npy / hnsw.faiss 等]
    Media[task.image 媒体文件]
  end

  subgraph recall [compare/recall 本层]
    EQ[effective_query 合并]
    ENG[engine 向量召回]
    MP[multi_path 多路融合]
    MAP[mapper ProductItem]
    PS[platform_summary 平台统计]
    SVC[service 编排]
    CACHE[(进程内 list_cache)]
  end

  subgraph outputs [输出 / 下游只读]
    API1[GET smart-cards]
    API2[GET platform-summary]
    API3[POST products]
    RERANK[compare/rerank]
    COMM[compare/commerce]
  end

  subgraph forbidden [本层禁止]
    INTAKE[compare/intake 写入]
    LLM_NL[NL 解析 / 写 nl_session]
    FOLLOW[MyFollow / 关注]
    PROMO_W[优惠表写入]
  end

  HTTP --> SVC
  Task --> ENG
  Media --> ENG
  FS --> ENG
  SPU --> ENG
  SKU --> ENG
  Snap --> MAP
  Task --> EQ
  HTTP --> EQ
  EQ --> ENG
  ENG --> MP
  MP --> MAP
  MAP --> SVC
  SVC --> PS
  SVC --> CACHE
  SVC --> API3
  PS --> COMM
  SVC --> RERANK
  SVC --> API2
  MAP --> API3
```

---

## 3. 存储边界

### 3.1 数据库（SQLite / ORM）

| 表 / 模型 | 权限 | 用途 |
|-----------|------|------|
| `RecognitionTask` | **只读** | 任务 ID、图片路径、识图属性、query JSON、version |
| `ProductSPU` | **只读** | 召回命中后加载标题/类目/品牌/图片 URL |
| `ProductSKU` | **只读** | 多平台报价、店铺、评论数、链接 |
| `PriceSnapshot` | **只读** | `mapper` 补全 `historyLowPrice`（无 SKU 字段时） |
| `MyFollow` | **不访问** | — |
| `*_promotions` | **不直接访问** | 平台页优惠由 `commerce` 层读取 |
| `PurchasePlanCache` | **不访问** | — |

**硬性规则**：recall 包内**无任何** `RecognitionTask.save()`、`ProductSPU.objects.create()` 等写库逻辑。任务 version 的递增发生在 `intake` / `mobile` PATCH，不在 recall。

### 3.2 文件系统

| 路径 | 权限 | 说明 |
|------|------|------|
| `RecognitionTask.image` → `media/tasks/*` | **只读** | 向量 Query 编码必须存在有效图片文件 |
| `compare/recall/recall/artifacts/data3_template/` | **只读** | checkpoint、`index/gallery.npy`、`hnsw.faiss`、`sku_ids.json` |
| 环境变量 `RECALL_ARTIFACTS_DIR` | 覆盖产物根目录 | 同上，只读 |

Gallery 中的 `spu_id` 必须与 `ProductSPU.spu_id` **对齐**；DB 无对应行的 ANN 命中会被 `_load_spu_hits` 丢弃。

### 3.3 进程内缓存（`list_cache.py`）

| 缓存种类 | Key 维度 | TTL | 写入方 |
|----------|----------|-----|--------|
| `recall_only` | taskId + taskVersion + cardId + supplementJson + triggerRecall + recallBackend | `PRODUCTS_LIST_CACHE_TTL`（默认 300s） | recall |
| `ranked_list` | 上列 + filters/sort/platform/nlTags 等 | 同上 | recall |
| `platform_ai` | taskId + taskVersion + deviceId | 同上 | recall（存 commerce+LLM  enrichment 结果） |

- 存储位置：**单进程内存 dict**，多 worker 不共享。
- 失效：`clear_list_cache()`（管理/测试）；`invalidate_platform_ai_cache()`（commerce 优惠偏好变更时由 commerce 调用）。

---

## 4. 上游输入边界（Intake → Recall）

### 4.1 RecognitionTask 字段契约

recall **仅消费**以下字段（见 `compare/models.py`）：

| 字段 | 消费场景 | 是否必需 |
|------|----------|----------|
| `task_id` | 所有 API | 是 |
| `version` | 缓存 key、召回版本隔离 | 是（默认 1） |
| `image` | 向量召回主路径 | 向量召回时必需 |
| `attributes` | Query 编码、effective_query、rerank 上下文 | 推荐有 |
| `query_item_json` | Query 编码、类目锚点、rerank | 推荐有 |
| `query_supplement_json` | 多路召回、NL 扩召 | 可选 |
| `search_key` | Query `title` 兜底 | 可选 |
| `status` | **不用于召回逻辑** | — |
| `nl_session_json` | **recall 不读**（NL 层写、列表请求体带 supplement） | — |
| `result_snapshot_json` | **recall 不读** | — |

**禁止**：recall 不 import `compare.intake`；不调用 upload/recognize/attributes 写路径。

### 4.2 HTTP 请求体（`POST /products`）

recall 从请求体读取（`service._rerank_context` / `supplement_from_body`）：

| 字段 | 作用 |
|------|------|
| `taskId` | 关联任务 |
| `page` / `pageSize` | 分页（仅 `fetch_products` 输出层） |
| `sort` / `sortBy` / `sortOrder` / `sortDir` | 排序 |
| `filters` | 客户端筛选；可含 `platformInclude` |
| `platform` / `platforms` | 平台子集（PlatformSelect 入口） |
| `cardId` / `cardAction` | 智能卡片动作（如 `lowest_price`） |
| `supplementJson` | NL 扩召；优先于 task 内 stored supplement |
| `nlTags` | 触发多路召回的标签类型 |
| `triggerRecall` | 强制走 `multi_path` |
| `skipRerank` | 跳过 rerank，仅用 recall + mapper 排序 |

`GET /platform-summary` 额外读 Query：`taskId`（必需）、`deviceId`（传给 commerce 优惠状态）。

### 4.3 effective_query 合并规则

[`orchestration/effective_query.py`](../server/compare/orchestration/effective_query.py) 在 recall 内被调用：

- **类目锚点**：`query_item.category` / `categoryL2` 优先，NL supplement **不得覆盖**识图类目。
- **合并顺序**：`supplement` 非空标量覆盖 `attributes` / `query_item`。
- **多路召回触发字段**：`keywords`、`categoryHint`、`recallExpansion`、`preferences`、`brand`、`storage`、`color` 等。

---

## 5. 层内中间数据

### 5.1 `RecallHit`（`engine.py`）

```python
@dataclass
class RecallHit:
    spu: ProductSPU
    skus: list[ProductSKU]
    recall_score: float = 0.0
    recall_source: str = 'vector'  # vector | keyword | category | rule_expand | hot_fallback | fused
```

- 向量路径：`recall_source='vector'`，score 来自 FAISS。
- 多路融合后：`recall_source` 可能为 `fused` 或保留主路径来源。

### 5.2 向量 Query 字段（`build_retrieve_kwargs`）

从 task + effective_query 映射到 `RecallService.retrieve()`：

| 参数 | 来源 |
|------|------|
| `title` | `search_key` → `query_item.title` → `attributes.model` |
| `brand` | query_item / attributes |
| `category` | query_item / attributes（锚点类目） |
| `description` | spec/material/color/storage/scene 拼接 |
| `is_secondhand` | attributes |
| `vlm_status` | attributes 推导（影响 image-only 降级） |

### 5.3 召回元信息 `_LAST_RECALL_META`

单次请求内写入，经 `get_last_recall_meta()` 暴露到 API `_meta`：

| 键 | 含义 |
|----|------|
| `recallStatus` | `ok` / `empty` / `no_image` / `no_task` / `unavailable` |
| `query_mode` | `image_text` / `image_only` 等 |
| `ann_backend` | `faiss` / `numpy` |
| `gallery_hits` / `db_hits` | 可选诊断计数 |

---

## 6. 下游输出边界

### 6.1 `ProductItem`（`mapper.spu_skus_to_flat_product_items`）

比价列表**一行 = 一个 SKU**。核心字段契约：

| 字段 | 类型 | 来源 | 下游依赖 |
|------|------|------|----------|
| `id` | string | `jd-{sku.pk}` | 详情、关注、购买方案 |
| `spuId` | string | `ProductSPU.spu_id` | 关注 scope=spu |
| `platformKey` | string | 规范化平台 key | 平台过滤、commerce |
| `price` / `originalPrice` | number | SKU | 排序、展示 |
| `recallScore` | number | RecallHit | 平台 highConfidence 统计 |
| `recallSource` | string | RecallHit | 诊断 |
| `rank` | number | service 枚举赋值 | 列表序号 |
| `offers` | array | 合成多平台报价 | 详情备选 |

**recall 产出后**可能经 rerank 改写顺序、追加 `_rerank_meta`，但**不删除**上述字段。

### 6.2 `POST /products` 响应

| 字段 | 归属 | 说明 |
|------|------|------|
| `items` | recall + rerank | 当前页切片 |
| `total` / `page` / `hasMore` | recall service | 分页 |
| `stats` | mapper.calc_list_stats | 列表聚合统计 |
| `searchKey` | recall | 实际为 `recallLabel` 字符串 |
| `_meta.recallBackend` | recall | `vector` / `unavailable` |
| `_meta.recallLabel` | recall | 如 `vector(image_text)`、`fused` |
| `_meta.rerankProvider` | rerank | recall 透传 |
| `_meta.cacheKey` | recall | 列表缓存键 |

### 6.3 `GET /platform-summary` 响应

| 字段 | 产出模块 | 说明 |
|------|----------|------|
| `platforms[]` | **recall** `platform_summary.py` | 每平台 recallCount、minPrice、**score**、rank |
| `recommendedPlatformKey` | **recall** | `platforms[0]`（按 score 排名） |
| `platformOffers` | **commerce** | 各平台可达价、券信息 |
| `bestOfferSummary` | **commerce** | 全平台最优可达价 |
| `aiDecision` | **commerce + LLM** | 文案推荐平台（可能与 score 排名不同） |
| `_meta` | recall | taskVersion、recallBackend |

**数据边界注意**：平台卡片排序（recall score）与 `aiDecision.recommended_platform`（commerce 可达价 + LLM）是**两套推荐源**，客户端 `PlatformCarousel` 用后者打「推荐」徽章。

### 6.4 `GET /smart-cards`

- **纯静态**，不读 DB、不召回。
- 仅读 `attributes.category` 生成标题文案；`taskId` 参数保留兼容。

---

## 7. 与相邻层的 handoff

### 7.1 Recall → Rerank

| 传递内容 | 格式 |
|----------|------|
| `items` | `ProductItem[]`，含 `recallScore` / `recallSource` |
| `context.taskId` | string |
| `context.query_item` | dict |
| `context.attributes` | dict |
| `context.filters` | dict（含 platformInclude） |
| `context.supplement_json` | dict |

触发条件：默认 rerank；`skipRerank=true` 时不调用。

Rerank 返回后 recall service 仍负责：`apply_adapter_post_filters`、非 recommend 排序、缓存、分页。

### 7.2 Recall → Commerce（仅 platform-summary）

| 传递内容 | 说明 |
|----------|------|
| `items` | recall 扁平列表（card=lowest_price） |
| `device_id` | Query 参数 |
| `recall_stats` | 每平台 recallCount / minPrice / rank |

Commerce 返回 `offers`、`bestOfferSummary`、`aiDecision`；recall `_apply_platform_enrichment` 只写回响应 dict，**不写 DB**。

### 7.3 被外部复用的 recall 出口

| 符号 | 调用方 | 用途 |
|------|--------|------|
| `normalize_platform_key` | commerce、filters、seed | 平台 key 规范化 |
| `recall_flat_items` | seed_promotions、diagnose | 取任务召回列表 |
| `catalog_search.*` | home/personalized | 首页关键词召回 |
| `platform_ai_cache_key` | commerce views | 优惠偏好变更失效缓存 |

外部模块**不应**直接调用 `engine._get_service()` 或修改 `_CACHE`。

---

## 8. 多路召回数据流

当 `triggerRecall=true` 或 supplement 含扩召字段时，`multi_path.recall_with_multi_path` 并行：

| 路径 | 数据源 | recall_source |
|------|--------|---------------|
| vector | Gallery ANN + DB | `vector` |
| keyword | `catalog_search.recall_spus_by_keywords` | `keyword` |
| category | `catalog_search.recall_spus_by_category` | `category` |
| rule_expand | `rules.py` 品牌/偏好扩词 + keyword | `rule_expand` |
| hot_fallback | 类目热门 SPU | `hot_fallback` |

融合算法：RRF（`RRF_K=60`），输出统一 `RecallHit` 列表进入 mapper。

---

## 9. 失败与空结果边界

| 条件 | items | recallBackend | recallStatus |
|------|-------|---------------|--------------|
| 产物缺失 / import 失败 | `[]` | `unavailable` | — |
| 无 task | `[]` | `vector` | `no_task` |
| 无图片文件 | `[]` | `vector` | `no_image` |
| ANN 无候选 | `[]` | `vector` | `empty` |
| ANN 有候选但 DB 无 SKU | `[]` | `vector` | `empty` |
| 正常 | 有数据 | `vector` | `ok` |

**边界行为**：空列表仍返回合法 JSON（`total=0`）；不抛 404。平台 summary 无平台时 `platforms=[]`、`recommendedPlatformKey=''`。

---

## 10. 明确禁止清单

| 行为 | 原因 |
|------|------|
| 写入 / 更新 `RecognitionTask` | 属 intake / mobile |
| 读取 / 写入 `nl_session_json` 做业务逻辑 | 属 NL 层；recall 只认 supplementJson |
| 调用 VLM / 豆包识图 | 属 intake |
| 训练 / 更新 Gallery 索引 | 属 catalog-tools / management commands |
| 在 recall 内实现 rerank 分桶打分 | 属 `compare/rerank` |
| 生成购买方案 / 写关注 | 属 detail / commerce |
| 直接写 promotion 表 | 属 commerce bootstrap |
| 依赖客户端 AsyncStorage | 纯服务端层 |

---

## 11. 环境变量与配置边界

| 变量 | 影响范围 |
|------|----------|
| `RECALL_TOP_K` | ANN Top-K（默认 5，上限 RECALL_LIMIT=200） |
| `RECALL_ARTIFACTS_DIR` | 产物路径 |
| `RECALL_PACKAGE_ROOT` | 推理包 import 路径 |
| `RECALL_ANN_BACKEND` | faiss / numpy |
| `RECALL_HNSW_EF_SEARCH` | HNSW 检索参数 |
| `RECALL_WARMUP_ON_START` | 启动预加载（`apps.py`） |
| `PRODUCTS_LIST_CACHE_TTL` | 三类进程内缓存 TTL |
| `SYNTHETIC_OFFER_COUNT` | mapper 合成报价条数 |
| `PLATFORM_SUMMARY_LLM_TIMEOUT` | platform-summary 调 LLM 超时（0=跳过） |

`ENABLE_VECTOR_RECALL` 已废弃：产物齐全即启用向量路径。

---

## 12. 联调验收检查表

1. **输入边界**：改 `RecognitionTask.attributes` 后 `version` 是否递增；旧 cache 是否 miss。
2. **Gallery ↔ DB**：`POST /products` 的 `_meta.galleryHits` vs `dbHits` 是否异常失衡。
3. **只读**：recall 请求前后 `RecognitionTask` 行数、字段除 version 外无变化（version 由 PATCH 改变，非 recall API）。
4. **平台双源**：对比 `platforms[0].platformKey` 与 `aiDecision.recommended_platform` 是否 intentional 不一致。
5. **越界**：grep `compare/recall` 无 `MyFollow`、`RecognitionTask.objects.update`、`intake` import。

---

## 13. 相关源码索引

| 主题 | 路径 |
|------|------|
| HTTP 入口 | `compare/recall/views.py`, `urls.py` |
| 列表编排 | `compare/recall/service.py` |
| 向量引擎 | `compare/recall/engine.py` |
| 多路融合 | `compare/recall/multi_path.py`, `catalog_search.py`, `rules.py` |
| 映射 | `compare/recall/mapper.py` |
| 平台统计 | `compare/recall/platform_summary.py` |
| 缓存 | `compare/recall/list_cache.py` |
| Query 合并 | `compare/orchestration/effective_query.py` |
| 推理包 | `compare/recall/recall/recall/infer.py` |
