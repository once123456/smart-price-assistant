# 文档索引

智能识物价助手（`APP/`）技术文档入口。按使用场景选择阅读路径。

## 快速上手

| 文档 | 适合谁 | 内容 |
|------|--------|------|
| [GETTING_STARTED.md](./GETTING_STARTED.md) | 新同学 / 新电脑部署 | **从零启动** server + client、环境、常见报错 |
| [../readme.md](../readme.md) | 所有人 | 仓库根目录速查（API Key、脚本列表） |

## 架构与开发

| 文档 | 内容 |
|------|------|
| [SYSTEM_DESIGN.md](./SYSTEM_DESIGN.md) | **系统设计（导师版）**：全局工作流、各模块数据流、踩坑与取舍、技术选型 |
| [API.md](./API.md) | **HTTP API 接口文档**（零基础联调：约定、主链路、全接口说明与示例） |
| [openapi.yaml](./openapi.yaml) | **OpenAPI 3.0 契约**（可导入 Swagger / Postman；与 API.md 同步） |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | 分层、BFF、Provider、环境变量总表 |
| [PROVIDER_PLUGGABLE.md](./PROVIDER_PLUGGABLE.md) | **AI 模型热插拔**（换 API / HTTP Agent，无需改业务代码） |
| [DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md) | 模块开发 7 步、intake/recall 联调 |
| [RERANK.md](./RERANK.md) | rec 重排引擎、vendor 目录、比价列表排序 |
| [NL_FILTERS.md](./NL_FILTERS.md) | 列表 NL（DeepSeek）与 rec 过滤统一、列表缓存、收敛路线 |
| [FILTER_RULES.md](./FILTER_RULES.md) | Mock / nl_rules / Agent 筛选规则对照 |
| [TRACELINK.md](./TRACELINK.md) | 文件溯源与变更登记 |
| [PERFORMANCE_TIMING.md](./PERFORMANCE_TIMING.md) | `[TIMING]` 日志与接口耗时 |

## 业务能力

| 文档 | 内容 |
|------|------|
| [INTAKE.md](./INTAKE.md) | 上传 / 识图 / 属性、豆包 Vision |
| [INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md) | 延迟落盘、并行识图与主体处理 |
| [RECOGNITION.md](./RECOGNITION.md) | rembg 抠图预处理包、权重与依赖 |
| [LLM.md](./LLM.md) | DeepSeek、NL 解析、购买方案 |
| [PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md) | 详情页、走势、购买方案、关注 |
| [PRICE_FOLLOW.md](./PRICE_FOLLOW.md) | 降价提醒订阅交互与 Follow API |
| [PRICE_ALERT_MONITORING.md](./PRICE_ALERT_MONITORING.md) | **降价提醒监控现状**：是否有真实扫价/推送（结论：无） |
| [SHOPPING_ADVICE_FLOW.md](./SHOPPING_ADVICE_FLOW.md) | **购物信息模块**：详情页购买意见流程、模块调用图 |
| [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md) | **三层决策链路**：平台总结 / 平台商品 / 商品决策、延迟 rerank |
| [DATA_SHOPIFY.md](./DATA_SHOPIFY.md) | ProductSPU/SKU 数据、Shopify 导入（[`catalog-tools/`](../catalog-tools/)） |
| [RECALL_VECTOR.md](./RECALL_VECTOR.md) | data3 向量召回、试点/全量 |
| [RECALL_LAYER.md](./RECALL_LAYER.md) | Django recall 层编排、intake/rerank 边界 |
| [RECALL_DATA_BOUNDARIES.md](./RECALL_DATA_BOUNDARIES.md) | **Recall 层数据边界**：读写范围、字段契约、缓存与禁止清单 |
| [RECALL_MODEL.md](./RECALL_MODEL.md) | RecallService 推理包、VLM 模板与降级 |

## 备份目录（勿作运行时引用）

| 路径 | 说明 |
|------|------|
| [../rec/BACKUP.md](../rec/BACKUP.md) | 根目录 `rec/` 仅为离线脚本与文档备份 |
| `server/compare/rerank/vendor/` | **线上重排引擎**实际代码位置 |
| `server/scripts/diff-vendor-rec.ps1` | vendor 与 `rec/rerank` 漂移检测（`install-deps.ps1` 安装后自动执行） |

## 推荐阅读顺序（30 分钟）

1. [GETTING_STARTED.md](./GETTING_STARTED.md) — 跑通 server + client  
2. [SYSTEM_DESIGN.md](./SYSTEM_DESIGN.md) §1 — 全局工作流与模块边界（写文档 / 新人 onboarding 首选）  
3. [ARCHITECTURE.md](./ARCHITECTURE.md) §1–5 — 分层与主链路  
3. [DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md) §三 — intake + recall 冒烟  
4. 按需：[LLM.md](./LLM.md)、[NL_FILTERS.md](./NL_FILTERS.md)、[RERANK.md](./RERANK.md)
