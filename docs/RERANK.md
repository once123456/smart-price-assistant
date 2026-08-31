# rec 重排引擎（比价列表 / 首页 Alignment）

本文档说明服务端如何接入 **识物比价重排系统**，以及 `rec/` 备份目录与 `vendor/` 运行时代码的关系。

> 快速验证见 [GETTING_STARTED.md](./GETTING_STARTED.md) §5 · 环境变量见 [ARCHITECTURE.md](./ARCHITECTURE.md#env-matrix)

---

## 1. 目录角色

```text
APP/
├── rec/                              # 备份：脚本、单测、docs、frontend
│   └── BACKUP.md
└── server/compare/rerank/
    ├── mapper.py                     # ProductItem ↔ RerankRequest
    ├── service.py                    # 调用 rerank_dict、fallback
    ├── ranker.py                     # RecRecommendRanker / RecAlignmentScorer
    ├── path.py                       # sys.path → vendor/
    └── vendor/                       # ★ 运行时引擎（勿改 rec/ 指望生效）
        ├── rerank/                   # RerankService、分桶、打分、约束
        ├── schemas/                  # Pydantic 协议 v0.2.2
        ├── config/                   # 类目 taxonomy、属性别名
        └── data/                     # NL 黄金集等
```

| 目录 | Django 是否 import | 用途 |
|------|-------------------|------|
| `server/compare/rerank/vendor/` | **是** | 线上重排 |
| `rec/` | **否** | 离线训练、单测、文档对照 |

修改引擎逻辑时，请改 **`vendor/`**；需要时可手动同步回 `rec/` 作备份。

---

## 2. 在业务链路中的位置

### 比价列表（`sort=recommend`）

```text
POST /api/v1/products
  → recall_queryset_for_task (ProductSPU)
  → spu_skus_to_product_items
  → card_action / filters
  → recommend_rerank()                    # recall/recommend_rank.py
       → get_recommend_ranker()          # registry
            → RecRecommendRanker         # compare/rerank/ranker.py
                 → rerank_product_items() # service.py
                      → rerank_dict()    # vendor/rerank
  → 扁平 items 返回客户端（契约不变）
```

非 `recommend` 排序（价格、销量等）仍走 `recall/mapper.apply_sort`，**不经过** rec。

### 列表结果缓存（翻页）

同一 `taskId` + 筛选/排序/卡片条件下，**全量排序结果**缓存在进程内，翻页只切片、不重复召回/重排：

| 项 | 说明 |
|----|------|
| 模块 | [`server/compare/recall/list_cache.py`](../server/compare/recall/list_cache.py) |
| 环境变量 | `PRODUCTS_LIST_CACHE_TTL`（默认 **300** 秒） |
| 缓存键 | `taskId`、`filters`、`sort` / `sortBy` / `sortOrder`、`cardId` |

详见 [NL_FILTERS.md](./NL_FILTERS.md) §5。

### 自然语言筛选与 rec 的关系

- **列表 NL**：`POST /api/v1/nl-filter` → DeepSeek Agent（`list_refine`）→ 客户端 `filters` → `POST /products`。
- **rec 内**：默认 `QueryFilterParser` 仅在有 `query.raw_text` 时解析；主链路应通过 [`client_filters_to_rec`](../server/compare/rerank/mapper.py) 传入结构化 filters，避免两套中文规则各解析一遍。

统一说明与收敛路线：[NL_FILTERS.md](./NL_FILTERS.md)。

### 首页个性化（可选）

`ENABLE_HOME_PERSONALIZED=true` 时，`get_alignment_scorer()` 返回 `RecAlignmentScorer`，经 [`home/alignment.py`](../server/compare/home/alignment.py) 的 `alignment_rerank()` 调用，同样走 `rerank_product_items()`。

---

## 3. Provider 与开关

| 注册函数 | 默认实现 | `name` | 关闭 / 回退 |
|----------|----------|--------|-------------|
| `get_recommend_ranker()` | `RecRecommendRanker` | `rec_v0_recommend` | `ENABLE_REC_RERANK=false` → `rule_v1` |
| `get_alignment_scorer()` | `RecAlignmentScorer`（需开启首页个性化） | `rec_v0_alignment` | 同上或 `ENABLE_HOME_PERSONALIZED=false` |

配置（`server/.env` 或环境变量）：

| 变量 | 默认 | 说明 |
|------|------|------|
| `ENABLE_REC_RERANK` | `true` | 关闭则用规则 stub |
| `REC_RERANK_TOP_K` | `50` | 传给 `controls.top_k` |
| `REC_RERANK_DEBUG` | `false` | 为 true 时响应含 `debug_info` |
| `REC_ROOT` | 空 | 留空 = `compare/rerank/vendor`；勿指向 `rec/` |
| `PRODUCTS_LIST_CACHE_TTL` | `300` | 比价列表全量排序缓存秒数（翻页复用） |

HTTP 响应（仅 `sort=recommend` 且 rec 成功时）可带：

```json
"_meta": {
  "rerankProvider": "rec_v0.2.2",
  "rerankVersion": "v0.2.2",
  "rerankLatencyMs": 12
}
```

客户端当前**不解析** `_meta`；列表仍为扁平 `items`。

---

## 4. 适配层映射（摘要）

**候选**（`ProductItem` → rec `CandidateProduct`）：

- `id` → `candidate_id` / `product_id`
- `title`、`brand`、`categoryL2` → 标题与类目
- `price` → `offers[0].final_price`，`platform: jd`
- `rating`、`sales`、`tags`/`shopType` → `quality`

**查询**（`query_item_json` + `attributes` → `query.structured_attrs`）：

- `brand`、`model`、`storage`、`color`、`categoryL2` 等
- 客户端 `filters`（`minPrice`/`maxPrice`/`shop` 等）→ `query.filters`（经 `client_filters_to_rec`；**勿**把 NL 整句再塞进 `raw_text`，见 [NL_FILTERS.md](./NL_FILTERS.md)）

**响应**：`blocks` 扁平化为 `exact_match_cluster` → `price_compare_offers` → `similar_products` → `alternatives` 顺序；未出现在 blocks 的候选 appended 在末尾。

实现见 [`server/compare/rerank/mapper.py`](../server/compare/rerank/mapper.py)。

---

## 5. 依赖与 Python 版本

- **Python ≥ 3.10**（`vendor/rerank` 使用 3.10+ 类型语法）
- **pydantic v2**（见 `server/requirements.txt`）
- 可选 V1：`lightgbm`（LambdaMART，默认未启用）

Python 3.8 环境下 `_rec_runtime_ok()` 为 `False`，自动回退 `RuleRecommendRanker`，服务仍可用。

---

## 6. 单测与离线工具

**服务端适配层单测**（Django 可不启）：

```powershell
cd server
.\.venv\Scripts\python.exe -m unittest compare.rerank.tests.test_mapper -v
.\.venv\Scripts\python.exe -m unittest compare.rerank.tests.test_service_integration -v
```

**引擎完整单测**（在备份目录 `rec/` 根执行，需 Python 3.10+）：

```powershell
cd rec
python -m unittest discover -s tests -q
```

训练 / 评估脚本仍在 `rec/scripts/`，见 `rec/docs/RERANK_COMMANDS.md`（备份文档）。

---

## 7. 故障排查

| 现象 | 可能原因 | 处理 |
|------|----------|------|
| `ranker: rule_v1` | Python &lt; 3.10 或 import 失败 | 用 `server/.venv`；看日志 `rec rerank failed` |
| `ENABLE_REC_RERANK=false` | 环境变量 | 改为 true 并重启 server |
| `REC_ROOT` 指向 `rec/` | 误配备份路径 | 清空 `REC_ROOT` 或指向 `vendor` |
| 列表顺序与预期不符 | 候选缺 brand/model | 属正常；rec 仍会分桶，可能偏 alternative |

---

## 8. 相关文件

| 文件 | 职责 |
|------|------|
| `compare/recall/service.py` | 调用 `recommend_rerank`，附加 `_meta` |
| `compare/recall/recommend_rank.py` | 传 `filters` 进 ranker context |
| `compare/providers/registry.py` | 注册 Rec* / Rule* |
| `compare/providers/recommend_ranker.py` | `RuleRecommendRanker` fallback |
| `rec/BACKUP.md` | 备份目录说明 |
