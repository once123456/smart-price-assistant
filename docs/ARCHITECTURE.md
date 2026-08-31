# 智能识物价助手 — 架构说明

> **快速启动** [GETTING_STARTED.md](./GETTING_STARTED.md) · 文档索引 [README.md](./README.md) · 文件溯源 [TRACELINK.md](./TRACELINK.md) · 开发工作流 [DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md) · **LLM** [LLM.md](./LLM.md) · **NL/筛选** [NL_FILTERS.md](./NL_FILTERS.md) · **重排** [RERANK.md](./RERANK.md) · 耗时 [PERFORMANCE_TIMING.md](./PERFORMANCE_TIMING.md)

## 1. 仓库结构

```text
APP/
├── client/                 # Expo React Native（只调 HTTP，不直连模型）
├── server/                 # Django API
│   ├── smart_price/        # Django 项目配置（settings / 根 urls / wsgi）
│   └── compare/
│       ├── api/v1/         # 旧 API + mobile 路由挂载
│       ├── mobile/         # BFF 薄路由
│       ├── orchestration/  # 场景编排
│       ├── llm/            # DeepSeek Agent（NL 查询 + 购买方案）
│       ├── providers/      # 模型/能力 Provider（★ 唯一接入位）
│       ├── rerank/         # rec 适配 + vendor/ 重排引擎
│       ├── intake/         # 上传 / 识别 / 属性 / 编辑推荐语编排
│       ├── recall/         # 召回 + SmartCard + 商品列表
│       ├── detail/         # 商品详情：走势 / 购买方案 / 降价关注
│       ├── filters/        # 列表筛选 + NL 规则 fallback
│       ├── commerce/       # 跨平台优惠比较、合成报价（synthetic）
│       ├── utils/          # 横切工具（API 耗时 timing 等）
│       ├── models.py       # Django ORM（须在 app 根目录）
│       └── home/           # 首页个性化（含 /personalized-rank、alignment 精排）
├── rec/                    # 备份（脚本/单测/docs，Django 不引用）
└── docs/                   # 技术文档
```

## 2. 逻辑分层

| 层 | 目录 | 职责 |
|----|------|------|
| Client | `client/src` | UI、调用 BFF/旧 API |
| BFF | `compare/mobile/` | HTTP 校验，调 orchestration |
| 编排 | `compare/orchestration/` | 串 recognize + recall + bundle |
| 领域 | `intake/` `recall/` `detail/` `filters/` `home/` | 业务规则、DB、映射 |
| 能力 | `compare/providers/` | Vision / NL / Alignment 实现切换 |
| 数据 | `models.py` | RecognitionTask、ProductSPU/ProductSKU、MyFollow、PriceSnapshot |
| 向量召回 | `compare/recall/recall/` + `vector_recall.py` | data3 RecallService（见 [RECALL_VECTOR.md](./RECALL_VECTOR.md)） |

## 3. 主链路（Dev）

```text
Camera → Preview → POST /api/v1/upload
                 → POST /api/v1/mobile/recognition-flow
                 → RecognitionResultScreen（一次 bundle）
属性修正 → PATCH /api/v1/mobile/result/{taskId}/attributes
平台选择 → GET /api/v1/platform-summary（立即比价路径）
商品列表 → POST /api/v1/products（支持 platform 延迟 rerank）
商品详情 → GET /api/v1/price-trend、GET /api/v1/purchase-plan
降价关注 → POST/GET/DELETE /api/v1/follow/*（预留，客户端未接）
```

旧接口 **全部保留**：`/upload`、`/recognize`、`/attributes`、`/smart-cards`、`/platform-summary`、`/products`、`/price-trend`、`/purchase-plan`。

## 4. Mobile BFF API {#mobile-bff-api}

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/mobile/recognition-flow` | recognize + 静态快捷入口 cards（无预召回） |
| GET | `/api/v1/mobile/result?taskId=` | 读 snapshot 或重建 bundle |
| PATCH | `/api/v1/mobile/result/{taskId}/attributes` | 更新属性并刷新 bundle |

响应体 `MobileResultBundle`：`taskId`、`status`、`version`、`recognition`、`cards`、`_meta`。商品列表与购买方案仅在用户点击「立即比价」/详情时再请求。

## 5. Provider 层 {#providers-layer}

| 能力 | 默认 | 开关 | 实现文件 |
|------|------|------|----------|
| 视觉识物 | **必须配置豆包**（否则直接报错） | `USE_REAL_VISION=true` + `compare/intake/llm_rec/.env` | `providers/vision_recognizer.py`（`DoubaoVisionRecognizer`） |
| NL 解析（列表/属性） | `rules` | `USE_REAL_LLM` + `DEEPSEEK_API_KEY` | `providers/nl_parser.py` → `compare/llm/nl_query/`（列表 filters 为 rec 上游，见 [NL_FILTERS.md](./NL_FILTERS.md)） |
| 首页个性化 | `rule_home` / `alignment` | `ENABLE_HOME_PERSONALIZED`、`HOME_PERSONALIZED_HTTP_URL` | `providers/home_personalizer.py`、`home/personalized.py` |
| 综合推荐（比价列表） | `rec_v0_recommend` | `ENABLE_REC_RERANK=false` → `rule_v1`；`RECOMMEND_RANK_HTTP_URL` | `compare/rerank/vendor/` + 适配层 |
| Item-Alignment 打分 | `off` / `rec_v0_alignment` | `ENABLE_HOME_PERSONALIZED` + `ENABLE_REC_RERANK` | `home/alignment.py` → `compare/rerank/ranker.py` |
| 比价洞察 | 预留 | — | `providers/price_insight.py` |
| 价格预测虚线 | `null` | `ENABLE_PRICE_FORECAST` | `providers/price_forecast.py` |
| 购买方案 | `rule` | `USE_REAL_LLM` + Key | `providers/purchase_plan_agent.py` → `compare/llm/purchase_decision/` |

注册表：`get_vision_recognizer()` / `get_nl_parser()` / `get_home_personalizer()` / `get_recommend_ranker()` / `get_alignment_scorer()` / `get_price_forecast_provider()` / `get_purchase_plan_provider()`。

**接入新模型时**：只改对应 Provider 文件 + registry 分支，不改 `mobile/views` 与 `orchestration/flow.py`。

## 6. 数据契约 {#data-contracts}

### RecognitionTask 扩展字段

- `status`：`uploaded` | `recognizing` | `ready` | `failed`
- `version`：属性 PATCH 乐观锁
- `query_item_json`：Vision 后标准化，供 recall；首页 Alignment 用历史聚合画像（非当前 task）
- `result_snapshot_json`：BFF 聚合缓存

### query_item_json

```json
{
  "title": "搜索关键词",
  "category": "手机",
  "brand": "Apple",
  "itemPvs": { },
  "skuPvs": { "color": "", "storage": "" },
  "image": "/media/tasks/..."
}
```

### result_snapshot_json._meta

记录 `visionProvider`、`alignmentProvider`、`homePersonalizer`、`nlProvider`、`generatedAt`。

## 7. 首页个性化与综合推荐 {#home-vs-recommend}

| 场景 | 入口 | 排序 |
|------|------|------|
| 首页推荐榜 | `POST /personalized-rank` + 客户端 `history[]` | `get_home_personalizer()`（历史画像 → 粗召回 → Alignment/HTTP/规则） |
| 比价列表「综合推荐」 | `POST /products` `sort=recommend` | `get_recommend_ranker()` → `rec` RerankService（`ENABLE_REC_RERANK`） |

[`home/personalized.py`](../server/compare/home/personalized.py)：**不使用** `taskId` 拍摄会话；基于用户识物历史聚合 `query_item`。

## 8. Python 环境与依赖 {#python-env}

服务端推荐 **`server/.venv`**（Python 3.10+，由 `scripts/install-deps.ps1` 创建）：

```powershell
cd server
.\scripts\install-deps.ps1
.\scripts\runserver.ps1
```

依赖清单：[`server/requirements.txt`](../server/requirements.txt)（Django 5.1 + pydantic v2）。

**rec 重排** 依赖 **Python ≥ 3.10** 与 `compare/rerank/vendor/`。Python 3.8 的 `priceai` 会自动回退 `rule_v1`。根目录 `rec/` 仅为备份，见 `rec/BACKUP.md`。

**LLM / DeepSeek API Key**：见专用文档 [LLM.md](./LLM.md)。本地密钥文件为 [`server/compare/llm/.env`](../server/compare/llm/.env)（Git 已忽略），模板为 [`compare/llm/.env.example`](../server/compare/llm/.env.example)。

## 9. 环境变量 {#env-matrix}

| 变量 | 默认 | 说明 |
|------|------|------|
| `USE_REAL_VISION` | false | 真实识图 |
| `USE_REAL_LLM` | false | LLM 解析 NL / 购买方案 |
| `DEEPSEEK_API_KEY` | — | DeepSeek API（建议写在 `compare/llm/.env`） |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | API 基址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `ENABLE_HOME_PERSONALIZED` | false | 首页走 Item-Alignment |
| `HOME_PERSONALIZED_HTTP_URL` | — | 首页自研模型 HTTP |
| `RECOMMEND_RANK_HTTP_URL` | — | 比价列表综合推荐 HTTP |
| `ENABLE_REC_RERANK` | true | 使用 `compare/rerank/vendor` 重排；false 回退 `rule_v1` |
| `REC_RERANK_TOP_K` | 50 | rec `controls.top_k` |
| `REC_RERANK_DEBUG` | false | rec 响应 `debug_info` |
| `REC_ROOT` | — | 自定义 vendor 根目录（默认 `compare/rerank/vendor`，勿填 `rec/` 备份） |
| `PRODUCTS_LIST_CACHE_TTL` | 300 | 比价列表全量排序进程内缓存（秒），翻页复用 |
| `ALIGNMENT_BACKEND` | rule | 首页 Alignment HTTP：`rule` \| `http` |
| `ALIGNMENT_HTTP_URL` | — | Alignment HTTP 服务 |
| `ENABLE_PRICE_FORECAST` | false | 价格预测虚线（占位） |
| `PURCHASE_PLAN_AGENT_URL` | — | 购买方案 Agent HTTP |

## 10. 联调脚本

| 脚本 | 用途 |
|------|------|
| `server/scripts/install-deps.ps1` | 创建/更新 `server/.venv` 并安装依赖 |
| `server/scripts/runserver.ps1` | 使用 `.venv` 启动 `runserver 0.0.0.0:8000` |
| `server/scripts/resolve-python.ps1` | 解析 Python 路径（`.venv` 优先） |
| `server/scripts/test_upload.ps1` | upload |
| `server/scripts/test_recall.ps1` | smart-cards + products |
| `server/scripts/test_detail.ps1` | price-trend + purchase-plan + follow |
| `server/scripts/test_attributes_refresh.ps1` | 属性 PATCH 旧 API |
| `server/scripts/test_mobile_bff.ps1` | Mobile BFF 全链路 |
| `server/scripts/test_llm_agent.ps1` | LLM Agent（Django 层） |
| `server/scripts/test_llm_nl.ps1` | NL LLM HTTP（需 Key + runserver） |

## 11. 未来 Provider {#future-providers}

- `price_insight`：为 `ProductListStats.summary` 生成 LLM 文案
- `HttpAlignmentScorer`：`ALIGNMENT_BACKEND=http`
- `DoubaoVisionRecognizer`：`USE_REAL_VISION=true` 且配置 `compare/intake/llm_rec/.env`
- `AgentPurchasePlanProvider`：`PURCHASE_PLAN_AGENT_URL` 接 Agent
- `PriceForecast`：长时预测写入 `forecastPoints`

## 12. 商品详情

详见 [PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md)。

## 13. rec 重排 {#rerank}

比价列表 `sort=recommend` 与（可选）首页 Alignment 使用 `compare/rerank/vendor/` 中的 `RerankService`（协议 v0.2.2）。

- 适配：`compare/rerank/mapper.py`、`service.py`、`ranker.py`
- 注册：`get_recommend_ranker()` → `rec_v0_recommend`；`get_alignment_scorer()` → `rec_v0_alignment`（HTTP 响应 `_meta.rerankProvider` 仍为引擎版本 `rec_v0.2.2`）
- 根目录 `rec/` 仅为备份，见 [RERANK.md](./RERANK.md)、[../rec/BACKUP.md](../rec/BACKUP.md)
- 列表 NL（DeepSeek）与 rec `QueryFilterParser` 分工：[NL_FILTERS.md](./NL_FILTERS.md)
