# 模块开发工作流 & Intake / Recall 联调总结

> 快速启动 [GETTING_STARTED.md](./GETTING_STARTED.md) · 架构 [ARCHITECTURE.md](./ARCHITECTURE.md) · 重排 [RERANK.md](./RERANK.md) · 溯源 [TRACELINK.md](./TRACELINK.md)

本文档回答两件事：

1. **开发某一个模块时，推荐的工作流是什么？**（附举例）
2. **当前已调通的 intake + recall 逻辑是什么？**（端到端与冒烟方式）

---

## 一、模块开发通用工作流

无论做服务端领域模块、Provider 能力，还是客户端功能，建议按下面 **7 步** 推进，避免「只改 UI 没契约」或「只写接口没冒烟」。

```text
① 定边界 → ② 定契约 → ③ 服务端实现 → ④ 冒烟脚本
    → ⑤ 客户端 service/types → ⑥ 接 UI → ⑦ 文档 + TRACELINK
```

| 步骤 | 做什么 | 产出物 |
|------|--------|--------|
| ① 定边界 | 模块属于哪一层？是否动 DB？是否只改 Provider？ | 一句话职责 + 不做什么 |
| ② 定契约 | 请求/响应 JSON、错误码、依赖字段 | types / mapper / OpenAPI 注释 |
| ③ 服务端实现 | 领域函数 + 薄 views + urls | `compare/<module>/` |
| ④ 冒烟脚本 | PowerShell 或 Django shell 可重复验证 | `server/scripts/test_*.ps1` |
| ⑤ 客户端 | `config.ts` 路径 + `services/*.ts` + `types/*.ts` | 与契约一致 |
| ⑥ UI | Screen / Hook，优先 BFF，保留 fallback | 用户可感知功能 |
| ⑦ 文档 | ARCHITECTURE 补一节；TRACELINK 登记文件 | 本仓库 `docs/` |

**Python 环境（server）**

- 统一使用 **`server/.venv`**（Python 3.10+），由 `.\scripts\install-deps.ps1` 创建；不要用 Python 3.8 的 Conda `priceai`（rec 重排不可用）。
- 安装/更新：`cd server` → `.\scripts\install-deps.ps1`；主体抠图（rembg）另设 `$env:INSTALL_RECOGNITION="1"`，见 [RECOGNITION.md](./RECOGNITION.md)
- 启动：`.\scripts\runserver.ps1` 或 `.\.venv\Scripts\python.exe manage.py ...`
- 联调脚本通过 `scripts/resolve-python.ps1` 自动选择 `.venv`
- LLM Key：**[`server/compare/llm/.env`](../server/compare/llm/.env)**（从 `.env.example` 复制）。详见 [LLM.md](./LLM.md)。

**原则**

- **HTTP 层要薄**：`views.py` 只做参数校验与 `JsonResponse`，业务进领域函数。
- **模型能力只走 Provider**：Vision / NL / Alignment 改 `compare/providers/`，不改 `mobile/views`。
- **旧 API 不轻易删**：新能力优先 BFF 聚合，旧路径作 fallback 与脚本回归。
- **Dev 客户端**：`EXPO_PUBLIC_APP_MODE=dev`；改 `.env.dev` 后 `npm run start:dev:clear`。

---

## 二、举例：四种模块怎么落地

### 示例 A — 扩展 **Intake**（识物入库）

**目标**：例如让 `recognize` 写入新字段 `warranty`，并出现在客户端属性卡。

| 步骤 | 位置 |
|------|------|
| 契约 | `RecognizeResult` / `ProductAttributes`（client `types/recognize.ts`） |
| Vision Provider | `providers/vision_recognizer.py`（当前仅 `DoubaoVisionRecognizer`） |
| 持久化 | `intake/recognize.py` → `_persist_recognition` |
| 映射 | `intake/mapper.py`：`attrs_to_client_recognize` / `merge_client_into_attrs` |
| 标准表示 | `orchestration/query_item.py`：`build_query_item`（供 recall / alignment） |
| HTTP | 已有 `POST /recognize`、`PATCH /attributes`；BFF 经 `orchestration/flow.py` 自动带上 |
| 冒烟 | `test_upload.ps1` → `test_mobile_bff.ps1` 或 `test_attributes_refresh.ps1` |
| 客户端 | `RecognitionResultScreen` / `AttributeCard` 展示新字段 |

**不要改**：`recall/views.py`（除非召回规则依赖新字段）。

---

### 示例 B — 扩展 **Recall**（卡片 / 商品召回）

**目标**：例如新增智能卡片「同款低价」或调整 `products` 默认排序。

| 步骤 | 位置 |
|------|------|
| 卡片逻辑 | `recall/smart_cards.py`：`fetch_smart_cards` |
| 召回与排序 | `recall/service.py`：`fetch_products`；必要时 `recall/query.py` |
| 映射 | `recall/mapper.py`：SPU/SKU → `ProductItem` |
| 综合推荐 | `recall/recommend_rank.py` + `sort=recommend` → `get_recommend_ranker()`（默认 `rec_v0_recommend`） |
| HTTP | `recall/urls.py`：`GET smart-cards`、`POST products` |
| BFF | `orchestration/bundle.py` 仅 `fetch_smart_cards`（静态入口）+ `recognition`，列表召回在用户点「立即比价」时 `fetch_products` |
| 冒烟 | `test_recall.ps1` |
| 客户端 | `SmartCardsSection` / `ProductListScreen`；卡片 action 在 `utils/cardNavigation.ts` |

**前置条件**：`RecognitionTask` 已有 `attributes` + `query_item_json`（先跑通 intake recognize）。

---

### 示例 B2 — 首页 **个性化推荐**（用户历史）

**目标**：`POST /personalized-rank` 按识物历史推荐，不用当前拍摄 `taskId`。

| 步骤 | 位置 |
|------|------|
| 历史画像 / 召回 | `home/personalized.py`：`build_user_profile_from_history`、`recall_candidates_for_history` |
| 重排 | `providers/home_personalizer.py` + `get_home_personalizer()`（可走 `compare/rerank`） |
| HTTP | `POST /personalized-rank`（[`home/personalized.py`](../server/compare/home/personalized.py)） |
| 客户端 | `services/personalizedRecommend.ts` 传 `history[]` + `historyCount` |
| 开关 | `ENABLE_HOME_PERSONALIZED`、`HOME_PERSONALIZED_HTTP_URL` |

---

### 示例 C — 新 **Provider**（真实识图 / LLM）

**目标**：`USE_REAL_VISION=true` 时走真实模型。

| 步骤 | 位置 |
|------|------|
| 实现 | `providers/vision_recognizer.py`：`DoubaoVisionRecognizer.recognize` |
| 注册 | `providers/registry.py`：`get_vision_recognizer()` |
| 配置 | `smart_price/settings.py` + `server/.env.example` |
| 调用方 | **仅** `intake/recognize.py` 通过 registry 调用，不新增 HTTP |
| 冒烟 | 同 intake；对比不同图片输入的 `query_item_json`（类目/品牌等字段是否稳定） |
| 文档 | [ARCHITECTURE.md § Provider](./ARCHITECTURE.md#providers-layer) |

---

### 示例 D — 新 **增值能力**（如价格走势增强）

**目标**：新接口或增强 `POST /price-trend`。

| 步骤 | 位置 |
|------|------|
| 业务 | `compare/detail/price_trend.py`（或 `purchase_plan.py` 等） |
| HTTP | `api/v1/views.py` + `urls.py` 新 path |
| 客户端 | `constants/config.ts` + `services/priceTrend.ts` + 对应 Screen |
| 冒烟 | 新建 `server/scripts/test_price_trend.ps1`（可选） |
| BFF | 若结果页需要一并返回，在 `orchestration/bundle.py` 增加字段（可选） |

---

### 示例 E — 新 **Mobile BFF 场景**

**目标**：结果页一次拉取「识别 + 卡片 + 商品 + 新模块数据」。

| 步骤 | 位置 |
|------|------|
| 编排 | `orchestration/flow.py` / `bundle.py` |
| 路由 | `mobile/views.py` + `mobile/urls.py` |
| 挂载 | `api/v1/urls.py` → `include('compare.mobile.urls')` |
| 客户端 | `services/mobileResult.ts` + `types/mobileResult.ts` + `useRecognition` |
| 冒烟 | 扩展 `test_mobile_bff.ps1` |

---

### 示例 F — 调整 **rec 重排**（综合推荐）

**目标**：改分桶/打分规则或映射字段，影响 `POST /products` 且 `sort=recommend`。

| 步骤 | 位置 |
|------|------|
| 引擎逻辑 | `server/compare/rerank/vendor/rerank/`（**勿只改** 根目录 `rec/`） |
| 配置 | `vendor/config/category_taxonomy.json`、`attr_aliases.json` |
| 适配映射 | `compare/rerank/mapper.py`（ProductItem ↔ RerankRequest） |
| 注册 / fallback | `compare/rerank/ranker.py`、`providers/registry.py` |
| 调用链 | `recall/service.py` → `recommend_rank.py` |
| 单测 | `compare/rerank/tests/`；引擎全量测在备份 `rec/tests/` |
| 文档 | [RERANK.md](./RERANK.md) |

---

## 三、当前已调通的 Intake 逻辑

### 3.1 职责边界

`compare/intake/` = **上传 → 识物 → 属性合并**，产出可供 recall 使用的 `RecognitionTask`。

| 文件 | 职责 |
|------|------|
| `upload.py` | `create_task_from_upload`：UUID `taskId`，存图，建任务 |
| `recognize.py` | `recognize`：Vision Provider → 写 `attributes`、`search_key`、`query_item_json`、`status=ready` |
| `recognize.py` | `update_attributes`：合并客户端 PATCH → 再持久化 |
| `mapper.py` | DB `attributes` ↔ 客户端 `RecognizeResult` |
| `views.py` | 薄 HTTP：`upload` / `recognize` / `attributes` |

### 3.2 HTTP 接口

| 方法 | 路径 | Body / 参数 | 返回 |
|------|------|-------------|------|
| POST | `/api/v1/upload` | `multipart` 字段 `image` | `{ taskId }` |
| POST | `/api/v1/recognize` | `{ taskId, imageUrl? }` | `RecognizeResult` |
| PATCH | `/api/v1/attributes` | `{ taskId, imageUrl?, ...属性字段 }` | `RecognizeResult` |

### 3.3 数据流（服务端）

```text
POST /upload
  → RecognitionTask(task_id, image, status≈uploaded)

POST /recognize  (或 BFF 内 intake_recognize)
  → get_vision_recognizer().recognize(task)   # 需 USE_REAL_VISION=true 且配置豆包 key
  → attributes, search_key, query_item_json
  → status = ready
  → attrs_to_client_recognize → JSON

PATCH /attributes
  → merge_client_into_attrs
  → 同上持久化 + 返回 RecognizeResult
```

### 3.4 客户端对应

| 步骤 | 客户端 | 接口 |
|------|--------|------|
| 预览页上传 | `services/upload.ts` | `POST /upload` |
| 结果页识别（fallback） | `services/recognize.ts` | `POST /recognize` |
| 改属性（fallback） | `services/recognize.ts` | `PATCH /attributes` |
| Dev 主链路 | `hooks/useRecognition.ts` → `mobileResult.runRecognitionFlow` | `POST /mobile/recognition-flow`（内部调 intake） |

### 3.5 Intake 冒烟

```powershell
cd server
.\scripts\test_upload.ps1          # 仅 upload + taskId
.\scripts\test_attributes_refresh.ps1   # recognize + PATCH attributes（旧 API）
.\scripts\test_mobile_bff.ps1      # upload → BFF flow → GET → PATCH（含 intake）
```

---

## 四、当前已调通的 Recall 逻辑

### 4.1 职责边界

`compare/recall/` = **智能卡片 + 同类商品列表**，依赖 intake 写好的 `attributes` / `query_item_json`。

| 文件 | 职责 |
|------|------|
| `smart_cards.py` | `fetch_smart_cards`：购物建议入口卡片 |
| `service.py` | `fetch_products`：查库 → 映射 → alignment → 卡片动作/筛选/排序 → 分页 |
| `engine.py` | `recall_queryset_for_task`：向量召回 ProductSPU（稳定资产，慎改） |
| `mapper.py` | `spu_hit_to_product_item`、`apply_card_action` 等 |
| `views.py` | `GET smart-cards`、`POST products` |

### 4.2 HTTP 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/v1/smart-cards?taskId=` | `{ cards: SmartCard[] }` |
| POST | `/api/v1/products` | body: `taskId`, `page`, `pageSize`, `filters`, `sortBy`, `cardId` 等 → `ProductListResponse` |

### 4.3 数据流（服务端）

```text
fetch_smart_cards(taskId, attributes)
  → 根据 categoryL2 等生成固定入口卡片（lowest_price / best_rating / compare_all）

fetch_products(body)
  → list_cache 命中则直接分页（PRODUCTS_LIST_CACHE_TTL）
  → recall_queryset_for_task(taskId)     # ProductSPU 表
  → spu_skus_to_product_items（批量历史低价）
  → apply_card_action
  → recommend_rerank（仅 sort=recommend）或 apply_sort（其他排序）
  → apply_filters：仅 rec 失败或非 recommend 时（rec 成功时筛选在引擎内 + apply_adapter_post_filters）
  → 分页 + calc_list_stats

详情域（price-trend / purchase-plan）使用 compare.detail.product.resolve_detail_product_item，
不走 fetch_products，避免列表重排与 list_cache 副作用。
```

筛选统一实现：`compare/filters/product_filters.py`（`apply_product_filters`、`client_filters_to_rec`）。

**联调前提**：商品来自 **本地 `ProductSPU`/`ProductSKU` 表**（Shopify 导入或拷贝 `db.sqlite3`），需有种子数据；`search_key` / `query_item_json` 由 intake recognize 写入。

### 4.4 客户端对应

| 功能 | 客户端 | 接口 |
|------|--------|------|
| 购物建议 | `SmartCardsSection` → `services/smartCards.ts` | BFF 的 `bundle.cards` 或 `GET /smart-cards` |
| 比价列表 | `ProductListScreen` → `services/products.ts` | `POST /products` |
| 卡片跳转 | `utils/cardNavigation.ts` | 带 `cardAction` / `filters` 进列表 |

### 4.5 Recall 冒烟

```powershell
cd server
.\scripts\test_recall.ps1    # Django 内 upload+recognize，再 GET cards + POST products
```

---

## 五、Intake + Recall 端到端（已调通路径）

### 5.1 服务端串联（BFF）

```text
POST /api/v1/upload
       ↓
POST /api/v1/mobile/recognition-flow  { taskId, imageUrl }
       ↓
orchestration/flow.run_recognition_flow
       ├─ intake.recognize              ← Intake
       ├─ recall.fetch_smart_cards      ← 静态快捷入口（无预召回）
       └─ save_snapshot → result_snapshot_json
       ↓
MobileResultBundle → 客户端
```

属性更新：

```text
PATCH /api/v1/mobile/result/{taskId}/attributes  { ...attrs, version? }
       ↓
intake.update_attributes → bump version → rebuild bundle → save_snapshot
```

### 5.2 客户端串联（Dev）

```text
Camera → Preview
  → uploadImage()                    POST /upload
  → RecognitionResult
  → useRecognition()
       → runRecognitionFlow()        POST /mobile/recognition-flow  (主)
       → recognize()                 POST /recognize                 (fallback)
  → SmartCardsSection(initialCards?)  BFF 有则不再 GET /smart-cards
  → 卡片点击 → ProductList
       → fetchProducts()              POST /products
```

### 5.3 模式对照

| 配置 | Intake | Recall | 说明 |
|------|--------|--------|------|
| `APP_MODE=mock` | 本地 mock | 本地 mock | 无需 Django |
| `APP_MODE=dev` | 真实 API + BFF 优先 | BFF 内嵌或分步 fallback | 当前联调默认 |
| BFF 失败 | `POST /recognize` | `GET /smart-cards` | `useRecognition` 自动 fallback |

### 5.4 关键环境变量（联调）

| 变量 | 默认 | 影响 |
|------|------|------|
| `USE_REAL_VISION` | false | false → **不会**启用 Vision Provider；调用 `recognize` 会提示“豆包识图未配置” |
| `ENABLE_HOME_PERSONALIZED` | false | 首页是否走 Alignment |
| `RECOMMEND_RANK_HTTP_URL` | — | 比价列表综合推荐模型 |
见 `server/.env.example` 与 [ARCHITECTURE.md § 环境变量](./ARCHITECTURE.md#env-matrix)。

---

## 六、推荐联调顺序（跑通 intake + recall）

按依赖从底到顶，**任一步失败先停**，不要跳步：

| 顺序 | 动作 | 验证点 |
|------|------|--------|
| 1 | `runserver 0.0.0.0:8000` + `migrate` | `GET /health/` → `{ ok: true }` |
| 2 | `test_upload.ps1` | 返回 `taskId`，DB 有 `RecognitionTask` |
| 3 | `test_recall.ps1` | `cards` ≥ 1，`products.items` 有数据（需 ProductSPU/SKU） |
| 4 | `test_mobile_bff.ps1` | `recognition` + `cards`；PATCH 后 `version` 递增 |
| 5 | 客户端 `npm run start:dev:clear` | `.env.dev` 用 WLAN IP，非 127.0.0.1 |
| 6 | 真机/模拟器走拍照全流程 | 结果页属性 + 卡片 + 进列表 |

---

## 七、常见问题速查

| 现象 | 可能原因 | 排查 |
|------|----------|------|
| 有 taskId 但结果页一直 loading | BFF / recognize 500 | 看 Django 日志；先跑 `test_mobile_bff.ps1` |
| 卡片有、商品空 | `ProductSPU` 无匹配数据 | 查 `search_key`、`query_item_json`；跑 `test_recall.ps1` |
| 客户端连不上 | `API_BASE_URL` 用了 127.0.0.1 | 真机改 WLAN IPv4 |
| 改属性后卡片不更新 | 走了旧 API 未刷新 cards | Dev 应走 `patchMobileAttributes`；或 `cardsRefreshKey++` |
| PATCH 409 | `version` 与服务器不一致 | 用 bundle 返回的最新 `version` 再 PATCH |

---

## 八、相关文档索引

| 文档 | 内容 |
|------|------|
| [ARCHITECTURE.md](./ARCHITECTURE.md) | 分层、BFF API、Provider、契约 |
| [TRACELINK.md](./TRACELINK.md) | 改造涉及文件清单 |
| [../readme.md](../readme.md) | 启动命令与脚本列表 |

---

*最后更新：与 BFF + intake/recall 拆分后的仓库状态一致。*
