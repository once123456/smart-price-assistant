# Recall 层（Django 编排）

> 向量模型见 [RECALL_MODEL.md](./RECALL_MODEL.md) · 部署与导入见 [RECALL_VECTOR.md](./RECALL_VECTOR.md) · **数据边界见 [RECALL_DATA_BOUNDARIES.md](./RECALL_DATA_BOUNDARIES.md)** · 三层决策见 [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)

## 代码文件（`server/compare/recall/`）

| 文件 | 职责 |
|------|------|
| `engine.py` | 产物路径、Task→RecallService 字段、Gallery 召回、ProductSPU 对齐 |
| `multi_path.py` | 多路召回融合（vector + keyword + category + rule + hot） |
| `catalog_search.py` | SPU 目录关键词/类目/热门召回 |
| `rules.py` | 品牌同义词与偏好扩召规则 |
| `service.py` | `GET /platform-summary`（仅 recall）；`POST /products`（召回 → 可选平台过滤 → rerank → 分页） |
| `platform_summary.py` | 平台聚合统计与规则排名 |
| `mapper.py` | SPU+SKU → `ProductItem`（含 `platformKey`） |
| `list_cache.py` | recall-only 与列表全量结果短时缓存 |
| `smart_cards.py` | 静态快捷卡片（不预召回） |
| `views.py` / `urls.py` | HTTP 入口 |

推理包目录：`compare/recall/recall/`（`import recall.infer`）。

## 三层边界

```mermaid
flowchart LR
  subgraph intake_ext [Intake 外部]
    T[RecognitionTask]
  end
  subgraph recall_layer [本层]
    E[engine]
    M[mapper]
  end
  subgraph rerank_ext [Rerank 外部]
    R[get_recommend_ranker]
  end
  T --> E --> M --> R
```

### Intake → Recall（只读）

- `task.image`、`task.attributes`、`task.query_item_json`、`task.query_supplement_json`、`task.search_key`
- NL 补充经 [`orchestration/effective_query.py`](../server/compare/orchestration/effective_query.py) 合并，**不覆盖**识图类目锚点
- 有 `supplementJson` / `triggerRecall` 时走 [`multi_path.py`](../server/compare/recall/multi_path.py) 融合召回
- 本层不 import `compare.intake`

### Recall → Rerank

- 输出 `ProductItem[]`（`recallScore` / `recallSource`）
- `service._rerank_context` 传入 `query_item_json`、`attributes`、`filters`

### 本层不负责

VLM、Gallery 训练、rec 分桶打分。

## 环境变量

| 变量 | 说明 |
|------|------|
| `RECALL_TOP_K` | Gallery Top-K（默认 200） |
| `RECALL_ARTIFACTS_DIR` | 覆盖 `artifacts/data3_template` |
| `RECALL_PACKAGE_ROOT` | 覆盖 `compare/recall/recall` 根目录 |

`ENABLE_VECTOR_RECALL`（settings）已废弃：有产物即走向量召回。

## 失败行为

| 情况 | items | `recallBackend` | `recallLabel` 示例 |
|------|-------|-----------------|-------------------|
| 无 checkpoint/gallery | `[]` | `unavailable` | `vector(unavailable)` |
| 无任务图 | `[]` | `vector` | `vector(no_image)` |
| Gallery 无 DB 行 | `[]` | `vector` | `vector(empty)` |
| 正常 | 有数据 | `vector` | `vector(image_text)` |

## 联调

1. 产物齐全（见 RECALL_VECTOR.md）
2. `ProductSPU.spu_id` 与 `sku_ids.json` 一致（data3）
3. `POST /products` 查看 `_meta.recallBackend`、`recallLabel`
4. 端到端：`.\scripts\test_recall.ps1`（见 RECALL_VECTOR.md）
