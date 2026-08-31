# API 处理耗时监控

> 仅统计**服务端处理时间**（视图入口到返回 JSON），不含用户在客户端的输入、思考、网络传输与渲染时间。

## 控制台输出格式

Django `runserver` 终端会出现类似日志：

```text
[TIMING] 确认识别→结果页(BFF) | POST /api/v1/mobile/recognition-flow | 1234.5ms | status=200 | taskId=abc-123
```

字段说明：`场景标签 | 方法 路径 | 耗时(ms) | HTTP状态 | taskId`

## 用户场景 ↔ 接口 ↔ 代码位置

| 用户操作 | 监控指标 key | HTTP 接口 | 修改文件 |
|----------|--------------|-----------|----------|
| 预览页点击「确认并识别」上传图片并保存到 media，拿到 taskId | `upload_media` | `POST /api/v1/upload` | `server/compare/intake/views.py` → `upload_view` |
| 预览页点击「确认识别」，到识别结果页展示所需数据 | `recognition_flow` | `POST /api/v1/mobile/recognition-flow` | `server/compare/mobile/views.py` → `recognition_flow_view` |
| 同上（BFF 失败时客户端 fallback） | `recognize` | `POST /api/v1/recognize` | `server/compare/intake/views.py` → `recognize_view` |
| 服务端调用豆包视觉识图（分段计时） | `doubao_vision` | -（内部步骤） | `server/compare/intake/llm_rec/recognizer.py` → `recognize_task_image` |
| 服务端处理模型结果并持久化 attributes/query_item（分段计时） | `result_process` | -（内部步骤） | `server/compare/intake/recognize.py` → `_persist_recognition` |
| 手动编辑商品参数并保存（BFF） | `mobile_attributes_apply` | `PATCH /api/v1/mobile/result/{taskId}/attributes` | `server/compare/mobile/views.py` → `result_attributes_view` |
| 手动编辑保存 / BFF 失败 fallback | `attributes_apply` | `PATCH /api/v1/attributes` | `server/compare/intake/views.py` → `attributes_view` |
| 识别结果页点击「立即比价」进入列表 | `products_list` | `POST /api/v1/products` | `server/compare/recall/views.py` → `products_view` |
| 商品详情页加载 — 价格走势 | `price_trend` | `GET /api/v1/price-trend` | `server/compare/detail/views.py` → `price_trend_view` |
| 商品详情页加载 — 购买方案 | `purchase_plan` | `GET /api/v1/purchase-plan` | `server/compare/detail/views.py` → `purchase_plan_view` |

### 客户端对应调用（便于对照）

| 场景 | 客户端入口 |
|------|------------|
| 确认识别 | `client/src/hooks/useRecognition.ts` → `runRecognitionFlow` / `recognize` |
| 手动改属性 | `client/src/screens/RecognitionResultScreen.tsx` → `handleEditSubmit` → `patchMobileAttributes` |
| 立即比价 | `client/src/screens/ProductListScreen.tsx` → `fetchProducts` |
| 商品详情 | `client/src/screens/ProductDetailScreen.tsx` → `fetchPriceTrend` + `fetchPurchasePlans`（并行） |

### 实测结论（2026-05 样例）

| 指标 | 典型耗时 | 主要原因 |
|------|----------|----------|
| `recognition_flow`（优化前 ~6s） | 已瘦身 | 曾含双次 `fetch_products` + `purchaseHint` LLM；现 bundle 仅 `recognition` + 静态 `cards` |
| `purchase_plan` 5ms vs 8s | 缓存 | `PurchasePlanCache` 命中则毫秒级；未命中且 `USE_REAL_LLM` 时走 DeepSeek Agent |
| `price_trend` ~18ms | 稳定 | 库内快照/规则生成，无 LLM |
| 客户端 Dev 详情 | 无 mock sleep | `ProductDetailScreen` 串行 `await` 走势再方案，感知时间 ≈ 走势 + 方案（非 max） |

逻辑重规划见下文「确认识别」；Mock 模式已去掉 `priceTrend`/`purchasePlan` 的 `mockDelay`。

### 组合耗时说明

- **确认识别**：Dev 模式通常只打 `recognition_flow` 一条；看该条 ms 即可。
- **手动改属性**：单次 `mobile_attributes_apply`（或 fallback `attributes_apply`）。
- **商品详情**：客户端并行请求 `price_trend` 与 `purchase_plan`，用户感知加载时间 ≈ `max(两条 TIMING)` + 一次 RTT，而非相加。

## 新增/修改的文件

| 文件 | 作用 |
|------|------|
| `server/compare/utils/timing.py` | `timed_view` 装饰器与 `[TIMING]` 日志 |
| `server/smart_price/settings.py` | **修改** — 注册 `compare.timing` logger 输出到控制台 |
| `server/compare/mobile/views.py` | **修改** — `recognition_flow`、`result_attributes` |
| `server/compare/intake/views.py` | **修改** — `recognize`、`attributes` |
| `server/compare/api/v1/views.py` | **修改** — `nl_filter` 等 |
| `server/compare/recall/views.py` | **修改** — `products` |
| `server/compare/detail/views.py` | **修改** — `price_trend`、`purchase_plan` |
| `docs/PERFORMANCE_TIMING.md` | **新建** — 本文档 |

## 关闭计时日志

在 `server/.env` 或环境变量中设置：

```bash
API_TIMING=false
```

`server/smart_price/settings.py` 会将 `compare.timing` logger 级别降为 `WARNING`，不再输出 `[TIMING]` 行。
