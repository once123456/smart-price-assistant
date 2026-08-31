# 文件溯源表

> 架构总览：[ARCHITECTURE.md](./ARCHITECTURE.md) · 快速启动：[GETTING_STARTED.md](./GETTING_STARTED.md) · 重排：[RERANK.md](./RERANK.md)

## 新增文件

| 路径 | 职责 |
|------|------|
| `docs/ARCHITECTURE.md` | 分层架构、API、Provider、契约 |
| `docs/DEVELOPMENT_WORKFLOW.md` | 模块开发工作流、intake/recall 联调总结 |
| `docs/PRODUCT_DETAIL.md` | 商品详情域、数据溯源、预留接口 |
| `docs/TRACELINK.md` | 本表 |
| `docs/README.md` | 文档索引 |
| `docs/GETTING_STARTED.md` | 安装、启动、FAQ |
| `docs/RERANK.md` | rec 重排、vendor 目录 |
| `docs/LLM.md` | DeepSeek LLM 功能、API Key、联调 |
| `docs/RECOGNITION.md` | intake/recognition 预处理包、权重、Django 连接 |
| `docs/INTAKE_IMAGE_PIPELINE.md` | upload 延迟落盘 + 并行识图与主体处理 |
| `server/requirements-recognition.txt` | rembg 可选依赖（INSTALL_RECOGNITION=1） |
| `server/scripts/sync_recognition_weights.py` | 同步 rembg u2net.onnx 到 recognition/weights/rembg/ |
| `server/compare/rerank/*` | rec 适配层 + `vendor/` 引擎 |
| `server/compare/filters/product_filters.py` | 客户端 ProductFilters 统一筛选 / rec 映射 |
| `server/compare/utils/timing.py` | API 耗时 `timed_view` / `log_step`（自根目录 `timing.py` 迁入） |
| `server/compare/commerce/synthetic.py` | 列表合成多平台报价（自根目录 `commerce_synthetic.py` 迁入） |
| `server/scripts/diff-vendor-rec.ps1` | vendor 与 `rec/rerank` 漂移检测 |
| `rec/BACKUP.md` | 根目录 `rec/` 备份说明 |
| `server/scripts/runserver.ps1` | `.venv` 启动 Django |
| `server/scripts/resolve-python.ps1` | 联调脚本 Python 解析 |
| `server/compare/providers/*` | 模型能力注册与实现 |
| `server/compare/orchestration/*` | BFF 编排 |
| `server/compare/home/alignment.py` | 首页 Item-Alignment 精排 adapter |
| `server/compare/mobile/*` | Mobile HTTP 路由 |
| `server/compare/detail/*` | 价格走势、购买方案、降价关注 |
| `server/compare/migrations/0002_recognitiontask_bff_fields.py` | 任务扩展字段 |
| `server/compare/migrations/0003_jdgoods_media_prices.py` | JDGoods 媒体/价格 + MyFollow 等 |
| `server/compare/providers/price_forecast.py` | 价格预测虚线 stub |
| `server/compare/providers/purchase_plan_agent.py` | 购买方案 Provider（rule / llm_v1） |
| `server/compare/llm/` | DeepSeek Agent 子包（`nl_query`、`purchase_decision`、`platform_selection`）+ 共享 `client`/`config` |
| `server/compare/llm/.env.example` | LLM 密钥模板（`.env` 本地，Git 忽略） |
| `server/scripts/install-deps.ps1` | 创建 `.venv`、安装 requirements、校验 rec、**自动执行 diff-vendor-rec** |
| `server/scripts/test_llm_agent.ps1` | LLM Agent Django 冒烟 |
| `server/scripts/test_llm_nl.ps1` | NL HTTP 冒烟 |
| `server/scripts/test_attributes_refresh.ps1` | 旧 API 属性冒烟 |
| `server/scripts/test_mobile_bff.ps1` | BFF 冒烟 |
| `server/scripts/test_detail.ps1` | 详情三接口 + follow 冒烟 |
| `client/src/types/mobileResult.ts` | Bundle 类型 |
| `client/src/services/mobileResult.ts` | BFF 客户端 |
| `client/src/types/follow.ts` | 降价关注类型（scope / PriceFollow） |
| `client/src/services/deviceId.ts` | 设备 ID（AsyncStorage `@device_id`） |
| `client/src/services/follow.ts` | follow API 封装 + 离线缓存 |
| `client/src/components/PriceAlertConfirmSheet.tsx` | 降价提醒确认弹窗 |
| `client/src/screens/PriceAlertSettingsScreen.tsx` | 降价提醒设置页 |
| `server/compare/migrations/0010_myfollow_scope_redesign.py` | MyFollow scope 重设计迁移 |

## 修改文件

| 路径 | 改动 |
|------|------|
| `server/compare/models.py` | +BFF 字段；+image_url/MyFollow/PriceSnapshot/PurchasePlanCache |
| `server/compare/recall/mapper.py` | 库内 image_url、URL 规范化、真实原价与历史低价；合成报价 import `commerce.synthetic` |
| `server/compare/recall/smart_cards.py` | 动态 subtitle、compare_all action |
| `server/compare/intake/recognize.py` | Provider + query_item 持久化 |
| `server/compare/recall/service.py` | recommend_rerank 钩子 |
| `server/compare/orchestration/bundle.py` | BFF 聚合：`recognition` + 静态 `cards`（无预召回） |
| `server/compare/api/v1/urls.py` | include mobile + detail |
| `server/compare/api/v1/views.py` | nl → registry；price/plan 迁至 detail |
| `server/compare/providers/registry.py` | +forecast / +purchase_plan provider |
| `server/compare/detail/product.py` | +`resolve_detail_product_item`（详情轻量查单条） |
| `server/compare/detail/price_trend.py` | 移除对 `fetch_products` 的依赖 |
| `server/compare/detail/purchase_plan.py` | 同上 |
| `server/smart_price/settings.py` | ENABLE_ALIGNMENT 等；已移除 auth/admin/accounts |
| `server/.env.example` | 新 env |
| `server/scripts/test_recall.ps1` | 输出 imageUrl |
| `client/src/constants/config.ts` | mobile 路径 |
| `client/src/hooks/useRecognition.ts` | BFF 主链路 + fallback |
| `client/src/screens/RecognitionResultScreen.tsx` | patchMobile + initialCards |
| `client/src/components/SmartCardsSection.tsx` | initialCards prop |
| `readme.md` | 联调说明 |

## 已删除（迁移 shim，无引用）

| 路径 | 说明 |
|------|------|
| `server/accounts/` | 未接入 API 的 Django 用户/登录 scaffold |
| `server/compare/admin.py` | Django Admin 模型注册；数据维护改走脚本或直连 DB |
| `server/compare/services/product_mapper.py` | 旧版 mapper，字段与现网不一致 |
| `server/compare/services/jd_goods.py` | re-export，已由 `recall.service` 替代 |
| `server/compare/services/recognition.py` | → `compare.intake` |
| `server/compare/services/smart_cards.py` | → `compare.recall.smart_cards` |
| `server/compare/services/price_trend.py` | → `compare.detail` |
| `server/compare/services/purchase_plan.py` | → `compare.detail` |
| `server/compare/services/nl_rules.py` | → `compare.filters.nl_rules` |
| `server/compare/services/personalized_rank.py` | → `compare.home.personalized` |
| `server/compare/services/__init__.py` | 已删除（薄层全部迁出） |

## 未改动（稳定资产）

- `server/compare/recall/query.py`
- 客户端 UI（除降价提醒域外，商品详情展示逻辑未改）
- 旧 API 路径：`/upload`、`/recognize`、`/attributes`、`/smart-cards`、`/products`、`/price-trend`、`/purchase-plan`

## 建议 Git 提交顺序

1. `feat(server): detail module + JDGoods media fields migration`
2. `feat(server): mapper images/urls + schema-aligned trend/plan`
3. `feat(server): follow API + provider stubs`
4. `docs: PRODUCT_DETAIL + ARCHITECTURE + test_detail script`
