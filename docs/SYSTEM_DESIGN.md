# 系统设计文档（导师版）

> **定位**：工程决策文档，解释系统如何组织工作、数据如何流动、踩过什么坑、为什么这样选、好在哪里、坏在哪里。  
> **不是** API 手册——接口细节见 [API.md](./API.md)、[openapi.yaml](./openapi.yaml)。  
> **延伸阅读**：[ARCHITECTURE.md](./ARCHITECTURE.md)（分层速查）、[PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)（三层决策）

---

## 目录

1. [系统如何组织工作](#1-系统如何组织工作)
2. [模块文档模板说明](#2-模块文档模板说明)
3. [Intake — 识物入库](#3-intake--识物入库)
4. [Recall — 商品召回](#4-recall--商品召回)
5. [Rerank — 综合重排](#5-rerank--综合重排)
6. [三个 LLM Agent](#6-三个-llm-agent)
7. [降价提醒](#7-降价提醒)
8. [个性化推荐（首页）](#8-个性化推荐首页)
9. [技术栈总表](#9-技术栈总表)
10. [已知技术债务](#10-已知技术债务)

---

## 1. 系统如何组织工作

### 1.1 一句话定位

**智能识物价助手 server** = Django 5.1 单体 API，核心 App 为 [`server/compare/`](../server/compare/)。职责：把「一张商品照片」变成「可比较的跨平台商品列表 + 购买建议 + 降价关注」。全程同步 HTTP，SQLite 持久化，**无消息队列、无微服务**。

这不是偷懒，而是 MVP 阶段的刻意选择：一个人能跑通全链路，排障路径短，联调成本低。代价是并发、后台任务、多实例一致性都要在文档里坦诚面对（见 [§10](#10-已知技术债务)）。

### 1.2 设计宪法

| 原则 | 代码体现 | 为什么这样 |
|------|----------|------------|
| **写读分离** | Intake 写 `RecognitionTask`；Recall / Rerank **只读** Task | 避免列表排序、筛选逻辑污染识图原始状态 |
| **Provider 是唯一模型接入位** | [`providers/registry.py`](../server/compare/providers/registry.py) | 换豆包 / DeepSeek / rec 引擎，不改 BFF 与编排 |
| **渐进式披露** | BFF 只返回识图 + 静态卡片；列表 / 购买方案延迟加载 | 控制首屏延迟与外部 API 成本 |
| **规则先行、LLM 解释** | 平台总结 / 购买方案先算价，再让 Agent 写文案 | 防止 LLM 编造价格、券名 |
| **处处有 fallback** | rec→rule_v1、LLM→rules、FAISS→numpy、rembg→原图 | 低配环境、缺 Key、缺权重时仍能联调 |

### 1.3 端到端主工作流

主链路是 **BFF 聚合识图结果**，不是一步搜完全部商品——这是刻意的延迟加载。用户点「立即比价」或进入详情后，才触发 recall、rerank、commerce、Agent 等重逻辑。

```mermaid
sequenceDiagram
    participant Client
    participant BFF as mobile_BFF
    participant Orch as orchestration
    participant Intake
    participant Recall
    participant Rerank
    participant Agents as LLM_Agents
    participant Detail as detail_commerce
    participant DB as SQLite

    Client->>BFF: POST upload
    BFF->>Intake: create_task
    Intake->>DB: RecognitionTask uploaded

    Client->>BFF: POST recognition-flow
    BFF->>Orch: run_recognition_flow
    Orch->>Intake: recognize 并行豆包+rembg
    Intake->>DB: attributes query_item_json image
    Orch->>Recall: fetch_smart_cards 静态
    Orch->>DB: result_snapshot_json
    BFF-->>Client: MobileResultBundle

    Client->>Agents: POST nl-filter 可选
    Agents->>DB: supplement nl_session

    Client->>Recall: POST products
    Recall->>Recall: vector+多路召回
    Recall->>Rerank: sort=recommend
    Rerank-->>Client: 排序列表

    Client->>Recall: GET platform-summary
    Recall->>Detail: commerce比价
    Recall->>Agents: PlatformSelectionAgent
    Recall-->>Client: 平台建议

    Client->>Detail: GET purchase-plan
    Detail->>Agents: PurchaseDecisionAgent
    Detail-->>Client: 购买步骤

    Client->>Detail: POST follow/check
    Detail->>DB: MyFollow vs ProductSKU.price
    Detail-->>Client: triggered alerts
```

**三个叙事要点**（读代码前先看）：

1. **NL 筛选是旁路**：改的是 `query_supplement_json` 和 `filters`，不覆盖识图锚定的 `category`（[`orchestration/effective_query.py`](../server/compare/orchestration/effective_query.py)）。
2. **首页推荐与列表推荐是两条轨道**：首页不用 `taskId`，列表强依赖当前拍摄会话（见 [§8](#8-个性化推荐首页)）。
3. **降价提醒不参与识图流水线**：它是独立的「问一句、答一句」比对函数，不是后台盯价服务（见 [§7](#7-降价提醒)）。

编排入口：[`orchestration/flow.py`](../server/compare/orchestration/flow.py) 的 `run_recognition_flow()` 串起 intake → bundle → snapshot。

### 1.4 逻辑分层与数据所有权

```mermaid
flowchart TB
    subgraph write_layer [写路径]
        Intake[intake]
        RT[(RecognitionTask)]
        Intake --> RT
    end

    subgraph read_pipeline [读路径]
        RT --> Recall[recall]
        Recall --> Rerank[rerank]
        Recall --> Commerce[commerce]
    end

    subgraph agents_layer [LLM 旁路]
        NL[nl_query]
        PS[platform_selection]
        PD[purchase_decision]
        NL -.-> RT
        PS --> Commerce
        PD --> Commerce
    end

    subgraph catalog [商品目录 只读]
        SPU[(ProductSPU/SKU)]
        Recall --> SPU
        Detail[detail/follow] --> SPU
    end
```

| 层 | 目录 | 职责 |
|----|------|------|
| HTTP 入口 | `smart_price/urls.py` → `compare/api/v1/` | 统一前缀 `/api/v1/` |
| BFF | `compare/mobile/` | 参数校验，委托 orchestration |
| 编排 | `compare/orchestration/` | 串 recognize + recall cards + snapshot 缓存 |
| 领域 | intake / recall / detail / commerce / home / filters | 业务规则、DB 读写、DTO 映射 |
| 能力 | `compare/providers/` | Vision / NL / Rerank / Alignment 可切换 |
| 算法引擎 | `recall/recall/`（向量）、`rerank/vendor/`（重排） | 独立 Python 包，经适配层调用 |

### 1.5 核心数据契约

全文各模块都围绕这张表转，写文档或改代码前先对齐「谁生产、谁消费」。

| 字段 | 生产者 | 消费者 | 说明 |
|------|--------|--------|------|
| `RecognitionTask.attributes` / `search_key` | intake | recall kwargs、rerank structured_attrs | 识图原始事实 |
| `query_item_json` | orchestration `sync_query_item` | recall、rerank、alignment | 标准化查询对象 |
| `query_supplement_json` | NL Agent | `effective_query`、多路扩召 | **不覆盖**识图类目锚点 |
| `nl_session_json` | NL Agent | 标签 UI 重建 | 会话态 tags |
| `result_snapshot_json` | orchestration | BFF 读缓存 | 含 `_meta` Provider 名 |
| `ProductItem[]` | recall mapper | rerank、客户端 | 列表 DTO |
| `MyFollow` | detail/follow | follow_monitor | 降价订阅 |

`query_item_json` 标准形态：

```json
{
  "title": "搜索关键词",
  "category": "手机",
  "brand": "Apple",
  "itemPvs": {},
  "skuPvs": { "color": "", "storage": "" },
  "image": "/media/tasks/..."
}
```

### 1.6 三层决策与用户问题

用户进入比价链路，实际在问三个不同粒度的问题。各层只答一个，禁止越权（详见 [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)）：

| 顺序 | 用户问题 | 决策层 | 输出 |
|------|----------|--------|------|
| 1 | 先去哪看？ | 平台总结层 | 平台入口建议 |
| 2 | 在该平台里先看哪些？ | 平台商品层 | 货架式 SKU 排序（recall + rerank） |
| 3 | 这件到底买不买？ | 商品决策层 | 购买方案（purchase-plan Agent） |

---

## 2. 模块文档模板说明

以下各模块均按 **六段结构** 撰写，方便对照代码做 code review：

1. **职责与边界** — 做什么 / 不做什么  
2. **数据处理与流转** — 输入 → 变换 → 输出  
3. **工作流** — 时序或流程图  
4. **遇到的问题** — 真实踩坑，不粉饰  
5. **解决方案与取舍** — 为什么好 / 哪里好 / 哪里不好  
6. **技术栈与选型**

---

## 3. Intake — 识物入库

**代码根目录**：[`server/compare/intake/`](../server/compare/intake/)  
**延伸阅读**：[INTAKE.md](./INTAKE.md)、[INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md)、[RECOGNITION.md](./RECOGNITION.md)

### 3.1 职责与边界

| 做 | 不做 |
|----|------|
| upload → staging → recognize → attributes | 商品召回、排序 |
| 写入 `RecognitionTask` 的图像与属性 | 修改 `ProductSPU/SKU` |
| 并行豆包 Vision + rembg 主体处理 | 在识图阶段预拉商品列表 |

Intake 是系统中 **唯一** 向 `RecognitionTask` 写入图像与识图属性的模块。后续所有 recall、rerank、Agent 都应是只读消费者。

### 3.2 数据处理与流转

```
POST /upload
  → create_task_from_upload()
  → 原图暂存 media/tasks_staging/（不落 task.image）

POST /recognize
  → run_parallel_recognition()  [ThreadPoolExecutor]
      ├─ 豆包 Vision → normalize_recognition_attrs → attributes
      └─ rembg 抠图 → JPEG → task.image
  → _persist_recognition()
  → attributes / search_key / query_item_json / status=ready

PATCH /attributes
  → merge_client_into_attrs → bump version → 刷新 query_item
```

关键文件：

| 文件 | 职责 |
|------|------|
| [`upload.py`](../server/compare/intake/upload.py) | `create_task_from_upload` |
| [`staging.py`](../server/compare/intake/staging.py) | 暂存原图读写 |
| [`pipeline.py`](../server/compare/intake/pipeline.py) | `run_parallel_recognition` |
| [`recognize.py`](../server/compare/intake/recognize.py) | 识图入口与持久化 |
| [`mapper.py`](../server/compare/intake/mapper.py) | 属性规范化、`build_search_key` |
| [`llm_rec/client.py`](../server/compare/intake/llm_rec/client.py) | 豆包 Vision API |

### 3.3 工作流

```mermaid
flowchart LR
    Upload[POST upload] --> Staging[tasks_staging]
    Staging --> Recognize[POST recognize]
    Recognize --> Parallel{ThreadPoolExecutor}
    Parallel --> Vision[豆包 Vision]
    Parallel --> Rembg[rembg 抠图]
    Vision --> Attrs[attributes]
    Rembg --> Image[task.image JPEG]
    Attrs --> Persist[_persist_recognition]
    Image --> Persist
    Persist --> QI[query_item_json]
```

### 3.4 遇到的问题

1. **识图 + 抠图串行太慢**：豆包 API 通常 2–5s，rembg 又要 1–3s，串行首屏不可接受。  
2. **rembg 权重缺失**：新同学环境没有 `u2net.onnx`，抠图直接崩。  
3. **类目与客户端不同步**：服务端 `categoryL2` 与客户端 `categories.ts` 不一致时，召回类目过滤全错。  
4. **豆包未配置时的联调困境**：早期用 mock 识图掩盖配置问题，导致 recall 联调浪费大量时间。

### 3.5 解决方案与取舍

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| 延迟 | `ThreadPoolExecutor` 并行 Vision + rembg | 首屏延迟接近 max(两者) 而非 sum | 线程池在 Django dev server 下需注意 GIL，但 I/O 密集可接受 |
| 抠图失败 | 捕获 `FileNotFoundError/ImportError/OSError`，回退原图，`subject_mode=none` | 环境不齐也能跑通 | 向量召回质量下降（背景噪声） |
| 类目 | `CATEGORY_L1_CANONICAL` 与 client 强制对齐，注释标明同步义务 | 召回类目锚点可靠 | 双端改动需人工协调 |
| 配置 | `USE_REAL_VISION=true` + 豆包 Key，未配置则 `RuntimeError` fast-fail | 问题暴露早 | 无法「零配置」演示识图 |

**导师评语**：Intake 的降级策略做对了——宁可回退原图，也不要让整个 recognize 失败。但「YOLO 模式」环境变量已废弃仍留别名，属于历史包袱，新文档不要推荐。

### 3.6 技术栈与选型

| 组件 | 选型 | 理由 |
|------|------|------|
| 视觉识图 | 火山方舟 **豆包 Vision** | 国内可用、多模态、结构化 JSON 输出 |
| 主体抠图 | rembg + u2net.onnx | CPU 可跑，比自训 YOLO 运维轻 |
| 图像存储 | Django `ImageField` + 本地 media | 联调简单 |
| 任务持久化 | Django ORM → SQLite | 与全站 DB 一体 |

环境变量：`USE_REAL_VISION`、`DOUBAO_API_KEY`、`DOUBAO_VISION_MODEL`、`INTAKE_SUBJECT_MODE`（`rembg` / `none`）、`INTAKE_ENABLE_DENOISE`。

---

## 4. Recall — 商品召回

**代码根目录**：[`server/compare/recall/`](../server/compare/recall/)  
**延伸阅读**：[RECALL_LAYER.md](./RECALL_LAYER.md)、[RECALL_VECTOR.md](./RECALL_VECTOR.md)、[RECALL_DATA_BOUNDARIES.md](./RECALL_DATA_BOUNDARIES.md)、[RECALL_MODEL.md](./RECALL_MODEL.md)

### 4.1 职责与边界

| 做 | 不做 |
|----|------|
| 只读 `RecognitionTask`，从 `ProductSPU/SKU` 拉候选 | 写入 Task、修改商品库 |
| 向量检索 + 多路融合 + 映射为 `ProductItem[]` | 最终综合排序（交给 rerank） |
| 平台总结的数据聚合（`fetch_platform_summary`） | 购买决策文案（交给 Agent） |

Recall 回答的问题是：**「库里有哪些可能相关的商品？」** 不是 **「哪个最好？」**

### 4.2 数据处理与流转

```
RecognitionTask (只读)
  → engine.recall_queryset_for_task()
      → RecallService.retrieve(PIL image + text kwargs)
      → candidates[{spu_id, score}]
      → RecallHit[]
  → [可选] recall_with_multi_path() — RRF 融合
  → spu_skus_to_flat_product_items()
  → ProductItem[]
  → [list_ranked_products] get_recommend_ranker().rerank()  ← 边界：排序在 rerank
  → apply_filters / apply_sort → 分页
```

列表流水线核心：[`recall/service.py`](../server/compare/recall/service.py) 的 `list_ranked_products()`。

响应 `_meta` 暴露 `recallBackend`、`recallStatus`、`galleryHits`、`annBackend`、`rerankProvider`——排障时先看这些，不要猜。

### 4.3 工作流

```mermaid
flowchart TB
    Task[RecognitionTask] --> Engine[recall_queryset_for_task]
    Engine --> Vector[RecallService 向量检索]
    Vector --> FAISS[FAISS HNSW / numpy]
    FAISS --> Hits[RecallHit]
    Hits --> Multi{多路融合?}
    Multi -->|supplement/triggerRecall| RRF[RRF 融合]
    Multi -->|否| Flat[spu_skus_to_flat_product_items]
    RRF --> Flat
    Flat --> Items[ProductItem 列表]
    Items --> Rerank[rerank 若 sort=recommend]
```

**多路融合触发条件**（[`multi_path.py`](../server/compare/recall/multi_path.py)）：`triggerRecall=true`，或 supplement 含 `keywords` / `preferences` / `recallExpansion` / 品牌容量颜色等。

**融合参数**：

```python
RRF_K = 60
MIN_FUSED_HITS = 15
PATH_WEIGHTS = {
    'vector': 1.0,
    'keyword': 0.95,
    'category': 0.9,
    'rule_expand': 0.85,
}
# hot_fallback 默认关闭；ENABLE_HOT_FALLBACK_RECALL=true 且融合不足 MIN_FUSED_HITS 时可启用
```

### 4.4 遇到的问题

1. **纯向量召回漏召**：「256G 白色 Pro」这类细粒度属性，单靠图文 embedding 经常召不回正确 SKU。  
2. **FAISS 在 Windows / 非 ASCII 路径踩坑**：索引加载失败、序列化异常。  
3. **首请求冷启动慢**：加载 ViT 权重 + 39k gallery + FAISS 索引，首次 `retrieve` 可达数秒。  
4. **翻页重复算排序贵**：全量 rerank 后分页，不缓存则每次翻页都重算。  
5. **`ENABLE_VECTOR_RECALL` 未接线**：`settings.py` 里定义了，但代码未读取——实际可用性由 `recall_artifacts_ready()` + import 决定，这是配置债务。  
6. **Smart Cards 若预召回会拖慢 BFF**：识图首屏不需要商品列表。

### 4.5 解决方案与取舍

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| 漏召 | RRF 融合 vector / keyword / category / rule（同类扩召，非热门兜底） | 召回率提升且结果更同类 | 融合参数需调优，debug 难度上升 |
| FAISS 失败 | 回退 numpy 暴力搜索；Windows 用 Python binary I/O 读索引 | 总能出结果 | numpy 慢，gallery 大时不可接受 |
| 冷启动 | `RECALL_WARMUP_ON_START` + dummy retrieve | 首用户请求不慢 | 启动时间变长，占内存 |
| 翻页 | `list_cache.py` 进程内 TTL（默认 300s）缓存全量排序 | 实现极简，翻页快 | 多 worker 缓存不共享；属性 PATCH 后靠 `taskVersion` 失效 |
| Smart Cards | **静态卡片，不预召回** | BFF 首屏轻 | 卡片内容非实时个性化 |

**导师评语**：多路融合是正确方向，但不要误以为「向量万能」。线上排障时看 `_meta.recallStatus`：`artifacts_missing` 和 `import_error` 是两类完全不同的问题。

### 4.6 技术栈与选型

| 组件 | 选型 | 理由 |
|------|------|------|
| 向量模型 | ViT-B-16-SigLIP-384 双塔 + FusionHead | 图文联合编码，适合「拍图搜同款」 |
| ANN | FAISS HNSW（`ef_search=64`, `M=32`） | 39k 规模下延迟可接受 |
| 商品库 | SQLite `ProductSPU/SKU`（Shopify 导入） | 离线灌库，HTTP 运行时只读 |
| 依赖 | torch, open-clip, faiss-cpu（`requirements-recall.txt`） | 可选安装，未装则向量路径不可用 |

管理命令：`build_recall_ann_index`、`download_recall_backbone`。商品灌库在 [`catalog-tools/`](../catalog-tools/)，不在 server 运行时。

---

## 5. Rerank — 综合重排

**代码根目录**：[`server/compare/rerank/`](../server/compare/rerank/)  
**延伸阅读**：[RERANK.md](./RERANK.md)、[NL_FILTERS.md](./NL_FILTERS.md)

### 5.1 职责与边界

| 做 | 不做 |
|----|------|
| `sort=recommend` 时对 recall 候选分桶、打分、约束、编排 | 修改 DB、重新召回 |
| 将 `ProductItem[]` 按 query 结构化属性排序 | 解析用户自然语言原句（列表 NL 已在 Agent 完成） |

Rerank 回答：**「在已召回的候选里，哪个最该排前面？」**

### 5.2 数据处理与流转

```
ProductItem[] + context(query_item, attributes, filters, supplement)
  → build_rerank_request()          # mapper.py
  → vendor RerankService.run_stages()
      normalizer
      → bucket_assigner (exact / near / alternative)
      → rule_scorer (match / price / quality / risk)
      → constraint_processor (去重、平台配额、硬过滤)
      → result_composer
  → flatten_rerank_response()
  → apply_flat_order() → 排序后 ProductItem[]
```

**关键设计**：`build_rerank_request` **故意不设** `ocr_text` / `raw_text`，避免 rec 内 `QueryFilterParser` 对用户原句二次解析，污染已在 NL Agent 产出的 filters（见 [`rerank/mapper.py`](../server/compare/rerank/mapper.py) 第 185 行注释）。详情见 [NL_FILTERS.md §4](./NL_FILTERS.md)。

### 5.3 工作流

```mermaid
flowchart LR
    Items[ProductItem 候选] --> Map[build_rerank_request]
    Map --> RS[RerankService]
    RS --> Norm[normalizer]
    Norm --> Bucket[bucket_assigner]
    Bucket --> Score[rule_scorer]
    Score --> Constraint[constraint_processor]
    Constraint --> Compose[result_composer]
    Compose --> Order[apply_flat_order]
```

**Fallback 链**（[`providers/registry.py`](../server/compare/providers/registry.py) + [`rerank/service.py`](../server/compare/rerank/service.py)）：

```
RECOMMEND_RANK_HTTP_URL → [未实现]
  → rec_rerank_enabled() ? RecRecommendRanker
  → RuleRecommendRanker (rating*0.4 + sales*0.00001 - price*0.001)
```

`rec_rerank_enabled()` 要求 **Python 3.10+**，否则全局回退 `rule_v1`。

### 5.4 遇到的问题

1. **LLM 逐条重排成本高、延迟大**：列表 50 条候选若每条调 LLM，不可接受。  
2. **列表 NL 与 rec 内 QueryFilterParser 双重解析**：用户说「2000 以下白色」，Agent 已解析为 filters，rerank 再解析原句会冲突、漏筛。  
3. **Python 3.8 无法跑 pydantic v2 rec 包**：同仓库存在旧 Conda 环境，容易误以为 rec 已启用。  
4. **vendor 与根目录 `rec/` 备份漂移**：改了一处忘了同步另一处。

### 5.5 解决方案与取舍

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| 成本 / 延迟 | 内嵌规则引擎 rec v0.2.2（非 LLM 重排） | 毫秒级、可解释、可单测 | 上限不如学习排序灵活 |
| 双解析 | mapper 不传 raw_text；列表 NL 只在 nl-filter Agent | 职责清晰，filters 单一来源 | 两套 NL 机制（Agent vs vendor 内 LLMQueryFilterParser）长期需收敛 |
| Py 版本 | `rec_rerank_enabled()` 检查 3.10+ | 启动时日志明确 | 3.8 环境静默降级，易混淆 |
| 代码漂移 | `install-deps.ps1` + `diff-vendor-rec.ps1` | 安装时自动检测 | 仍需人工处理 diff |

NL 偏好加权：`gift` / `value_for_money` / `self_operated` 经 `supplement_to_rec_preferences` 进入 vendor `RuleScorer`；`lightweight` / `camera_focus` 由 [`preference_boost.py`](../server/compare/rerank/preference_boost.py) 在 vendor 之后处理，避免双通道重复加分。硬筛在重排约束层 + `apply_adapter_post_filters` 双轨执行。

**导师评语**：Rerank 最值钱的设计是「不传 raw_text」。很多人第一反应是让 rerank 也懂自然语言——那是重复劳动，且更难 debug。

### 5.6 技术栈与选型

| 组件 | 选型 | 理由 |
|------|------|------|
| 重排引擎 | 内嵌 `compare/rerank/vendor/`（rec v0.2.2） | 无 HTTP 微服务开销，联调简单 |
| 协议 | pydantic v2 `RerankRequest` / `RerankResponse` | 类型安全、可评测 |
| 配置 | `attr_aliases.json`、`category_taxonomy.json` | 属性别名、类目归一 |
| 开关 | `ENABLE_REC_RERANK`（默认 true）、`REC_RERANK_TOP_K`（默认 50） | 一键回退 rule_v1 |

---

## 6. 三个 LLM Agent

**代码根目录**：[`server/compare/llm/`](../server/compare/llm/)  
**延伸阅读**：[LLM.md](./LLM.md)、[NL_FILTERS.md](./NL_FILTERS.md)、[PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)、[SHOPPING_ADVICE_FLOW.md](./SHOPPING_ADVICE_FLOW.md)

### 6.0 总览

三个 Agent 共用 DeepSeek tool-calling（[`llm/client.py`](../server/compare/llm/client.py)），由 [`providers/registry.py`](../server/compare/providers/registry.py) 按 `USE_REAL_LLM` + `DEEPSEEK_API_KEY` 切换 LLM 或规则兜底。

| Agent | 场景 | API 入口 | max_rounds | 与 recall/rerank |
|-------|------|----------|------------|------------------|
| **NL Query** | 列表自然语言筛选 | `POST /nl-filter` | 5 | filters/supplement → 多路 recall + preference_boost |
| **Platform Selection** | 平台总结 AI 文案 | `fetch_platform_summary` 内 | 1 | 消费 recall 统计 + commerce 比价，**不算价** |
| **Purchase Decision** | 商品详情购买方案 | `GET /purchase-plan` | 1 | 当前 SKU + 同 SPU 跨平台报价 |

### 6.1 横切：三个 Agent 共同面对的问题

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| LLM 幻觉价格 / 券名 | 提示词硬约束；输入 JSON 仅含预计算数字；平台 Agent 8s 超时保留规则结果 | 安全，可上线 | 文案偏保守、有时「不说人话」 |
| API Key 泄露 | Key 只在 `server/compare/llm/.env`，客户端不持有 | 安全 | 多环境分别配置 |
| LLM 不可用 | 各 Provider `catch` → `Rule*` 实现 | 可离线演示 | 规则覆盖有限 |
| HTTP Agent 预留 | `PURCHASE_PLAN_AGENT_URL` 等 | 扩展点清晰 | **均未实现**，勿假装已有 |

### 6.2 NL Query Agent（列表自然语言）

#### 职责与边界

- **做**：把中文描述解析为 `filters`、`sortBy`、`supplement`、`tags`、`preferences`  
- **不做**：覆盖识图 `query_item_json` 的类目锚点；在 rerank 内二次解析原句

#### 工作流

```
POST /nl-filter
  → get_nl_parser().parse_filter()
  → run_nl_query_agent(query, SCENE_LIST_REFINE, task_id)
  → DeepSeek + 工具多轮（最多 LLM_MAX_TOOL_ROUNDS=5）
  → persist_session() 写入 nl_session_json（tags 为空时清空会话）
  → 删标签：POST /nl-session 同步；客户端带入 POST /products（filters, supplementJson, triggerRecall）
```

工具（[`llm/nl_query/tools.py`](../server/compare/llm/nl_query/tools.py)）：

| 工具 | 意图 | 效果 |
|------|------|------|
| `apply_hard_filters` | 硬筛（价格、颜色、品牌…） | `filters` + tag |
| `update_query_supplement` | 属性补充 | supplement + `trigger_recall` |
| `append_soft_preference` | 软偏好 | preferences + 扩召关键词 |
| `set_list_sort` | 排序 | `sortBy` |
| `emit_nl_tag` | UI 标签 | `nl_session_json` |

#### 遇到的问题

1. **多条件一句话**：「2000 以下白色 256G」需拆成多个工具调用，否则 filters 不完整。  
2. **NL 改类目导致召回漂移**：用户说「其实是平板电脑」，若直接改 `query_item_json.category`，识图锚点丢失。  
3. **硬筛标签堆积**：同字段多次筛选产生重复 tag。

#### 解决方案与取舍

- **多条件**：prompt 要求多条件须多次工具调用；`session.py` 管理标签累积。  
- **类目锚点**：supplement 走 `effective_query`，**保留** `query_item.category`（[`effective_query.py`](../server/compare/orchestration/effective_query.py) 第 33–36 行文档字符串）。  
- **硬筛互斥**：同 key 新标签替换旧标签（`_HARD_FILTER_EXCLUSIVE_KEYS`）。  
- **失败回退**：`LlmNlParser` catch → `RuleNlParser`（[`providers/nl_parser.py`](../server/compare/providers/nl_parser.py)）。

**为什么不让 NL 直接改 query_item_json？** 识图是「事实层」，NL 是「意图层」。混在一起后，无法区分「模型认错了」还是「用户改主意了」，回放和 debug 都会很痛苦。

### 6.3 Platform Selection Agent（平台总结）

#### 职责与边界

- **做**：在 **价格已由 commerce 算好** 的前提下，解释应优先浏览哪个平台  
- **不做**：重新计算价格、推荐具体 SKU、编造券名

#### 工作流

```
fetch_platform_summary(task_id, device_id)
  → recall_flat_items + bootstrap_promotions
  → compare_task_platforms() → UnifiedPlatformOffer
  → build_platform_summary() 规则结果
  → [缓存 miss] run_platform_selection_pipeline(use_llm=True)
      → run_platform_selection_agent(ctx)  # max_rounds=1
      → 超时 PLATFORM_SUMMARY_LLM_TIMEOUT（默认 8s）→ 保留规则
```

#### 遇到的问题

LLM 倾向于「看起来很懂」地编造最低价、优惠券名称——在比价场景这是事故级 bug。

#### 解决方案与取舍

- **预计算 + 解释分离**：`platform_offers_for_llm`、`promotion_highlights` 全是 Python 算好的 JSON。  
- **单轮工具**：只允许 `submit_platform_decision` 一次。  
- **超时保底**：8s 后用户仍能看到规则版平台建议。

### 6.4 Purchase Decision Agent（购买决策）

#### 职责与边界

- **做**：针对 **当前正在查看的商品**，生成领券、凑单等购买步骤  
- **不做**：在详情页语境下推荐「换平台买」（那是平台总结层的事）

#### 工作流

```
GET /purchase-plan?taskId&productId&deviceId
  → PurchasePlanCache 命中则返回
  → bootstrap_promotions → assemble_purchase_context（并行：详情 + 走势）
  → compare_offers() 同 SPU 跨平台
  → run_purchase_decision_agent(ctx)
  → 失败 → build_rule_purchase_decision()
  → 写入 PurchasePlanCache
```

#### 遇到的问题

Agent 天然想输出 `switch_platform` 或 `wait`——但详情页用户点进来，问的是「这件买不买」。

#### 解决方案与取舍

输出后 **强制** `decision=buy_now`、`recommended_platform=当前商品平台`；换平台信息只进 `warnings`。这是产品语境约束，不是模型能力不足。

促销变化时：若缓存含「暂无可用优惠券」，seed/claim 后失效重算。

---

## 7. 降价提醒

**代码根目录**：[`server/compare/detail/follow.py`](../server/compare/detail/follow.py)、[`follow_monitor.py`](../server/compare/detail/follow_monitor.py)  
**延伸阅读**：[PRICE_FOLLOW.md](./PRICE_FOLLOW.md)、[PRICE_ALERT_MONITORING.md](./PRICE_ALERT_MONITORING.md)

### 7.1 职责与边界

| 做 | 不做 |
|----|------|
| 订阅 CRUD（`MyFollow`） | 参与识图 / 召回 / rerank |
| 现价比对 + 去重 | 后台定时扫价、FCM 推送 |
| `POST /follow/check` 应答 | 实时爬取外网价格 |

> **导师批评（建议原文收录）**：降价提醒最容易被产品经理误解为「后台盯价服务」——代码里它是「客户端问一句、服务端答一句」的比对函数，不是监控服务。

### 7.2 数据处理与流转

```
订阅: POST /follow → upsert_follow() → MyFollow

检查: POST /follow/check { deviceId }
  → check_alerts_for_device(device_id)
  → current_price_for_follow(row) ← ProductSKU.price
  → current <= target → triggered[]
  → 写入 alert_notified_at / alert_notified_target
```

**Scope 语义**：

| Scope | 现价逻辑 | 状态 |
|-------|----------|------|
| `spu` | 该 SPU 下所有 SKU 最低价 | 已开放 |
| `sku` | 指定 SKU 单价 | 已开放 |
| `shop` | — | 未开放（`ShopScopeNotAvailable`） |

### 7.3 工作流

```mermaid
sequenceDiagram
    participant User
    participant Client
    participant API as follow_API
    participant DB as MyFollow
    participant SKU as ProductSKU.price

    User->>Client: 开启降价提醒
    Client->>API: POST /follow
    API->>DB: upsert

    Note over Client: 首页/Tab/回前台
    Client->>API: POST /follow/check
    API->>DB: 遍历 is_active 订阅
    API->>SKU: 取现价
    API-->>Client: triggered[]
    Client->>User: 本地通知
```

客户端 [`priceAlertMonitor.ts`](../client/src/services/priceAlertMonitor.ts)：首页、降价 Tab、`AppState` 回前台时调用，本地 15 分钟节流。

### 7.4 遇到的问题

1. **无推送基础设施**：团队小，没有 FCM / APNs / 服务端 cron。  
2. **早期 `product_id` 无法表达「同款全网最低」**：用户想盯 SPU 全网价，单一 product_id 不够。  
3. **现价仅 ORM 字段**：`ProductSKU.price` 是库内标价，不是外网实时爬虫价。  
4. **同目标价重复提醒**：用户会被骚扰。

### 7.5 解决方案与取舍

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| 无 push | 客户端拉取 + 节流 | 零运维、可测 | App 不打开就不提醒 |
| Scope | migration 到 `spu_id + scope + sku_id` | 语义清晰 | 客户端要传对 spuId |
| 价格来源 | 明确文档：监控库内标价 | 诚实 | 价不准时用户感知差 |
| 重复提醒 | `alert_notified_at/target` 去重；改 target 重置 | 体验可接受 | 逻辑略复杂 |

默认目标价：历史最低 × 0.98，否则当前价 × 0.98（[`price_trend.py`](../server/compare/detail/price_trend.py)）。

`check_price_alerts_all_devices()` 已实现，但 **无 management command / cron**。

### 7.6 技术栈与选型

拉模式优于推模式（当前阶段）：团队规模小、无消息队列运维。SQLite `MyFollow` 足够 MVP。将来若要真·盯价，需要：**价格更新管道** + **推送通道** + **去重策略** 三件套一起上，单独加 cron 不够。

---

## 8. 个性化推荐（首页）

**代码根目录**：[`server/compare/home/personalized.py`](../server/compare/home/personalized.py)  
**延伸阅读**：[ARCHITECTURE.md §7](./ARCHITECTURE.md)

### 8.1 职责与边界

| 做 | 不做 |
|----|------|
| `POST /personalized-rank`：基于客户端同步的 **识物历史** 生成首页榜 | 使用当前拍摄 `taskId` |
| 关键词 catalog 召回 + Alignment 精排 | 向量召回（首页无当前图） |

### 8.2 数据处理与流转

```
POST /personalized-rank { history[], limit }
  → _normalize_history()
  → build_user_profile_from_history()   # 聚合品牌/品类/颜色
  → build_query_item_from_history()     # Alignment 用
  → recall_candidates_for_history()     # catalog 关键词，limit*3
  → get_home_personalizer().rerank()
  → 截断 limit（默认 10，最大 50）
```

**无独立用户画像表**：画像由请求体 `history` 实时计算，服务端不长期存储。

### 8.3 与列表推荐对照（必记）

| 维度 | 首页 `personalized-rank` | 比价列表 `POST /products` |
|------|--------------------------|---------------------------|
| 查询来源 | 历史 attributes 聚合 | 当前 task 识图 + NL supplement |
| 是否用 taskId | **否** | **是** |
| 召回 | 关键词 catalog（`home_keyword`） | 向量 + 多路融合 |
| 重排 | `get_home_personalizer()` / Alignment | `get_recommend_ranker()` / rec RerankService |
| 默认开关 | `ENABLE_HOME_PERSONALIZED=false` | `ENABLE_REC_RERANK=true` |

二者共用：`ProductSPU/SKU` 目录、rec 引擎（启用时）、`spu_skus_to_product_items` 映射。

### 8.4 遇到的问题

1. **用当前 task 做首页**：一次拍摄绑架推荐，首页变成「上一张图的延续」。  
2. **无历史冷启动**：新用户没有 `history`。  
3. **跨设备不一致**：画像在客户端 AsyncStorage，换机丢失。  
4. **`HttpHomePersonalizer` 未实现**：预留了 HTTP 自研模型接入位。

### 8.5 解决方案与取舍

| 问题 | 方案 | 好 | 不好 |
|------|------|-----|------|
| 会话绑架 | 历史与当前 task 解耦 | 首页稳定、可预期 | 与「刚拍完照」无直接关联 |
| 冷启动 | hot/catalog 兜底，文案「热门好物推荐」 | 总有内容 | 非真个性化 |
| 画像存储 | 请求时计算，不落库 | 隐私轻、实现简单 | 跨设备弱 |
| 排序 | `AlignmentHomePersonalizer` 复用 rec | 少维护一套引擎 | 首页召回不如向量精细 |

Provider 优先级（[`registry.get_home_personalizer()`](../server/compare/providers/registry.py)）：

1. `HOME_PERSONALIZED_HTTP_URL` → 未实现  
2. `ENABLE_HOME_PERSONALIZED=true` → `AlignmentHomePersonalizer`  
3. 默认 → `RuleHomePersonalizer`

### 8.6 技术栈与选型

首页无当前商品图，向量双塔优势不明显，**关键词 catalog** 是务实选择。复用 rec alignment 避免维护第二套排序逻辑——这是「少即是多」，不是偷懒。

---

## 9. 技术栈总表

| 层级 | 选型 | 理由 | 代价 |
|------|------|------|------|
| Web | Django 5.1 同步视图 | ORM 一体、联调快、团队熟悉 | 高并发需换部署形态（gunicorn + 多 worker） |
| API | JsonResponse（无 DRF） | 轻量 | 无自动 OpenAPI 生成（手写 openapi.yaml） |
| DB | SQLite3 | 本地 / 演示零运维 | 写并发弱、多实例需迁移 PostgreSQL |
| 视觉 | 豆包 Vision API | 国内、结构化 JSON | 成本、外部依赖 |
| 图像预处理 | rembg (onnx) | CPU、免 GPU | 权重分发麻烦 |
| 召回 | open-clip + FAISS HNSW | 图文双塔、ANN 可扩展 | 依赖重、冷启动、可选安装 |
| 重排 | 内嵌 rec v0.2.2 规则引擎 | 可解释、低延迟 | 非学习排序上限 |
| LLM | DeepSeek tool-calling | OpenAI 兼容、成本低 | 需严格防幻觉 |
| 缓存 | 进程内 dict（`list_cache`） | 实现极简 | 多 worker 不一致 |
| 异步 / 消息 | **无** MQ、Celery | MVP 范围可控 | 降价批处理、后台推送受限 |
| 并行 | `ThreadPoolExecutor` | 识图并行、详情上下文并行 | 非真正异步 IO 框架 |

**外部服务汇总**：

| 能力 | 服务 | 配置文件 |
|------|------|----------|
| 视觉识图 | 火山方舟豆包 | `compare/intake/llm_rec/.env` |
| NL / 购买 / 平台 Agent | DeepSeek | `compare/llm/.env` |
| 综合推荐重排 | 内嵌 rec 引擎 | `ENABLE_REC_RERANK` |
| 向量召回 | RecallService + FAISS | `requirements-recall.txt` + artifacts |

---

## 10. 已知技术债务

撰写与评审时直面以下项，不要在新文档里假装已解决：

| # | 债务 | 影响 | 建议方向 |
|---|------|------|----------|
| 1 | HTTP Provider 未实现（`HttpHomePersonalizer`、`HttpRecommendRanker`、`AgentPurchasePlanProvider`） | 环境变量设置了也只 warn + fallback | 实现或从文档/env 模板删除 |
| 2 | `ENABLE_VECTOR_RECALL` 定义但未接线 | 运维误以为开关有效 | 删除或接到 `engine.py` |
| 3 | 列表缓存进程内 | 多 worker 翻页结果不一致 | Redis 或 sticky session + 降 TTL |
| 4 | 降价提醒无后台 push / cron | App 关闭后不提醒 | 价格管道 + FCM + `check_alerts` 定时任务 |
| 5 | 现价仅 `ProductSKU.price` | 与 `PriceSnapshot` 走势未联动更新 | 统一价格写入路径 |
| 6 | `rec/` 与 `vendor/` 双份代码 | 漂移导致「本地过、线上挂」 | 继续 `diff-vendor-rec.ps1`，长期只保留 vendor |
| 7 | Python 3.8 只能 rule stub | 与「默认 rec」文档易混淆 | 安装脚本强制 3.10+，文档醒目提示 |
| 8 | `SCOPE_SHOP` 未开放 | API 预留但不可用 | 产品决策：实现或删除 |
| 9 | YOLO 相关 env 别名 | 误导新同学 | 文档标明废弃 |

---

## 附录：推荐阅读顺序

1. 本文 §1 — 全局工作流与数据契约  
2. [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md) — 三层决策  
3. 按你负责的模块精读 §3–§8 + 对应专文  
4. [PERFORMANCE_TIMING.md](./PERFORMANCE_TIMING.md) — 上线前看 `[TIMING]`  
5. [RECALL_DATA_BOUNDARIES.md](./RECALL_DATA_BOUNDARIES.md) — 改 recall 前必读禁止清单  

---

## 附录：关键代码锚点

| 主题 | 文件 |
|------|------|
| BFF 编排 | [`orchestration/flow.py`](../server/compare/orchestration/flow.py) |
| Provider 注册 | [`providers/registry.py`](../server/compare/providers/registry.py) |
| 有效查询合并 | [`orchestration/effective_query.py`](../server/compare/orchestration/effective_query.py) |
| 列表流水线 | [`recall/service.py`](../server/compare/recall/service.py) `list_ranked_products` |
| 多路融合 | [`recall/multi_path.py`](../server/compare/recall/multi_path.py) |
| Rerank 防双解析 | [`rerank/mapper.py`](../server/compare/rerank/mapper.py) |
| 并行识图 | [`intake/pipeline.py`](../server/compare/intake/pipeline.py) |
| 首页个性化 | [`home/personalized.py`](../server/compare/home/personalized.py) |
| 降价监控 | [`detail/follow_monitor.py`](../server/compare/detail/follow_monitor.py) |
