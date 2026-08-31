# 智能识物价助手 — API 接口文档

> **面向读者**：零基础也能上手的联调与接入说明。  
> **相关文档**：[ARCHITECTURE.md](./ARCHITECTURE.md)（架构）· [GETTING_STARTED.md](./GETTING_STARTED.md)（启动）· [INTAKE.md](./INTAKE.md) · [PRODUCT_DETAIL.md](./PRODUCT_DETAIL.md) · [LLM.md](./LLM.md)

---

## 1. 文档简介

本文档说明 **智能识物价助手** 后端 HTTP API 的用法：每个接口**解决什么问题**、**怎么调用**、**返回什么**、**可能出什么错**。

**机器可读契约**：同目录 [openapi.yaml](./openapi.yaml)（OpenAPI 3.0.3），覆盖当前对客户端开放的 HTTP API，可导入 Swagger UI / Postman / Insomnia 做联调与代码生成。

**读完本文档，你应该能回答：**

- 用户拍照后，客户端该按什么顺序调哪些接口？
- `taskId` 是什么，为什么几乎所有接口都要带它？
- Mobile BFF 和旧接口有什么区别，该用哪一套？

---

## 2. 系统背景

### 2.1 产品做什么

用户用手机拍一件商品（或上传图片），系统自动识别品牌、品类、颜色等属性，再帮用户在多个电商平台中**召回同类商品、比价、看走势、生成购买建议**。

### 2.2 面向谁

| 角色 | 如何使用本文档 |
|------|----------------|
| **移动端 / 前端** | 按 §5 主链路对接；优先使用 Mobile BFF |
| **联调 / 测试** | 用 §8 调试脚本 + §6 各接口示例 |
| **后端 / 算法** | 模块边界见 [ARCHITECTURE.md](./ARCHITECTURE.md)；模型接入走 Provider 层 |

### 2.3 核心概念（第一次出现会解释）

| 术语 | 含义 |
|------|------|
| **taskId** | 一次「识物会话」的唯一 ID。用户上传图片后获得，后续识别、召回、详情都靠它串联 |
| **BFF** | Backend For Frontend，面向移动端的聚合接口。一次请求返回识图结果 + 卡片，减少客户端往返 |
| **Provider** | 后端能力接入层。识图（豆包）、NL 解析（DeepSeek）、重排（rec）等通过 Provider 切换，HTTP 路径不变 |
| **乐观锁 version** | 属性 PATCH 时携带的版本号。服务端比对不一致则返回 409，防止并发修改覆盖 |
| **RecognitionTask** | 服务端核心数据对象，存图片、属性、识图状态、结果缓存 |

---

## 3. 统一约定

### 3.1 基础地址

| 环境 | Base URL | 说明 |
|------|----------|------|
| 本地开发 | `http://127.0.0.1:8000` | `server/scripts/runserver.ps1` 默认 `0.0.0.0:8000` |
| 真机联调 | `http://<电脑WLAN_IP>:8000` | 勿用 `127.0.0.1`；见 [GETTING_STARTED.md](./GETTING_STARTED.md) |
| 健康检查 | `GET /health/` | 返回 `{ "ok": true }` |

所有业务接口前缀：**`/api/v1/`**。

### 3.2 版本号

当前版本：**v1**。路径形如 `/api/v1/upload`。未来若有破坏性变更，将新增 `/api/v2/` 等，旧版保留。

### 3.3 认证方式

**当前版本无需登录**。接口使用 `@csrf_exempt`，客户端直接发 HTTP 请求即可。

降价关注、`purchase-plan` 等接口用 `deviceId` 区分设备与用户优惠状态（客户端可按需传入 UUID）。

### 3.4 请求 / 响应格式

| 项目 | 约定 |
|------|------|
| 编码 | UTF-8 |
| Content-Type | JSON 接口：`application/json`；上传：`multipart/form-data` |
| 字段命名 | **camelCase**（如 `taskId`、`productId`） |
| 成功响应 | HTTP 2xx + JSON  body |
| 失败响应 | HTTP 4xx/5xx + `{ "error": "错误说明" }` |

### 3.5 通用 HTTP 状态码

| 状态码 | 含义 | 常见场景 |
|--------|------|----------|
| 200 | 成功 | 正常返回 |
| 400 | 请求参数错误 | 缺少必填字段、JSON 无效 |
| 404 | 资源不存在 | `taskId` 找不到、商品图不存在 |
| 409 | 冲突 | 属性 PATCH 时 `version` 与服务器不一致 |
| 413 | 请求体过大 | 上传图片过大（客户端 axios 会提示） |
| 500 | 服务器内部错误 | 识图失败、数据库异常等 |

### 3.6 幂等与重试

| 接口类型 | 是否幂等 | 重试建议 |
|----------|----------|----------|
| `POST /upload` | 否（每次新建 task） | 网络失败可重试；会生成新 taskId |
| `POST /recognize`、`POST /mobile/recognition-flow` | 否（会触发识图） | 同一 taskId 重复调用会重新识图 |
| `GET` 类查询 | 是 | 可安全重试 |
| `PATCH /attributes` | 部分幂等 | 建议带 `version`；409 时先 GET 再 PATCH |

### 3.7 分页约定

`POST /products` 使用 body 分页：

- `page`：页码，从 **1** 开始，默认 `1`
- `pageSize`：每页条数，默认 **10**，最大 **50**
- 响应含 `total`、`hasMore`

---

## 4. 整体架构

### 4.1 请求怎么流转

```text
Client (Expo RN)
    │  HTTP JSON / multipart
    ▼
/api/v1/                    ← 统一入口 (smart_price/urls.py)
    ├── mobile/             ← BFF：聚合识图 + 卡片
    ├── intake/             ← 上传 / 识图 / 属性
    ├── recall/             ← 卡片 / 平台摘要 / 商品列表
    ├── detail/             ← 走势 / 购买方案 / 关注
    └── nl-* / personalized-rank  ← 自然语言 & 首页
         │
         ▼
    orchestration/          ← 场景编排（BFF 内部）
    intake / recall / detail ← 领域逻辑
    providers/              ← 豆包 / DeepSeek / rec 重排
         │
         ▼
    SQLite (RecognitionTask, ProductSPU, …)
```

### 4.2 主业务链路（推荐）

移动端 **Dev 模式** 典型流程：

```text
1. 用户拍照
2. POST /api/v1/upload                    → 获得 taskId
3. POST /api/v1/mobile/recognition-flow   → 识图 + 返回 MobileResultBundle
4. 用户修改属性
   PATCH /api/v1/mobile/result/{taskId}/attributes
5. 用户点「立即比价」
   GET  /api/v1/platform-summary         → 各平台摘要
   POST /api/v1/products                 → 商品列表（可带 platform / sort / filters）
6. 用户进商品详情
   GET  /api/v1/price-trend              → 价格走势
   GET  /api/v1/purchase-plan            → 购买方案
```

**设计要点**：识图阶段**不预拉商品列表**；列表与购买方案在用户明确操作时按需请求，降低首屏延迟。

### 4.3 API 设计思路

这套 API 的核心不是按数据库表拆 CRUD，而是按移动端真实路径拆能力：**识物会话 → 结果确认 → 比价列表 → 详情决策 → 关注提醒**。这样客户端只需要围绕 `taskId` 串联一次用户会话，不需要理解后端内部的识图、召回、优惠、LLM、重排等实现细节。

| 设计原则 | 具体做法 | 为什么这样设计 |
|----------|----------|----------------|
| `taskId` 作为会话边界 | `upload` 创建 `RecognitionTask`，后续识图、列表、详情都带 `taskId` | 避免客户端在多个接口间重复传整份识图属性，也方便服务端缓存和追踪 |
| Mobile BFF 优先 | 移动端主链路走 `/mobile/recognition-flow`、`/mobile/result`、BFF PATCH | 一次返回结果页需要的识图结果和快捷卡片，减少移动端编排复杂度 |
| 按需加载重能力 | 识图阶段不拉商品列表；用户进入比价后再调 `platform-summary` / `products` | 降低拍照后首屏等待，把召回、重排、购买决策延后到明确操作时 |
| 写操作集中且可重试 | 属性修改走 PATCH + `version` 乐观锁；关注用 upsert；优惠偏好按 `deviceId` 持久化 | 防止并发覆盖，同时让客户端在网络波动时能安全恢复 |
| Provider 隔离外部能力 | 视觉、NL、LLM、重排都挂在 Provider / orchestration 后面 | HTTP 契约稳定，真实模型、规则兜底、调试 mock 可以替换 |
| 文档分层 | `openapi.yaml` 是机器契约，`API.md` 解释调用时机、链路和设计取舍 | 保证联调工具可用，也让新人能理解为什么按这个顺序调用 |

因此，判断“我们所有 API”时以 `docs/openapi.yaml` 为准；`API.md` 负责解释这些接口的业务意图。`/media/*` 静态文件调试路径、Django 管理/内部函数、Provider 内部调用不算对客户端开放的业务 API。

### 4.4 接口总览

| 分组 | 方法 | 路径 | 一句话说明 |
|------|------|------|------------|
| 健康 | GET | `/health/` | 服务是否存活 |
| Intake | POST | `/api/v1/upload` | 上传图片，创建识物任务 |
| Intake | POST | `/api/v1/recognize` | 触发识图（旧接口） |
| Intake | PATCH | `/api/v1/attributes` | 修正属性（旧接口） |
| **Mobile BFF** | POST | `/api/v1/mobile/recognition-flow` | 识图 + 卡片聚合 |
| **Mobile BFF** | GET | `/api/v1/mobile/result` | 读取或重建结果 bundle |
| **Mobile BFF** | PATCH | `/api/v1/mobile/result/{taskId}/attributes` | 改属性并刷新 bundle |
| Recall | GET | `/api/v1/smart-cards` | 智能快捷卡片 |
| Recall | GET | `/api/v1/platform-summary` | 平台比价摘要 |
| Commerce | PATCH | `/api/v1/platform-promotions/preference` | 用户优惠勾选持久化 |
| Recall | POST | `/api/v1/products` | 商品列表（召回 + 筛选 + 重排） |
| Detail | GET | `/api/v1/price-trend` | 30 日价格走势 |
| Detail | GET | `/api/v1/purchase-plan` | 购买方案 |
| Detail | POST | `/api/v1/follow` | 创建/更新降价关注（upsert） |
| Detail | POST/DELETE | `/api/v1/follow/remove` | 按 scope 取消关注 |
| Detail | GET | `/api/v1/follow/status` | 查询关注状态 |
| Detail | GET | `/api/v1/follow/list` | 设备下有效订阅列表 |
| Detail | POST | `/api/v1/follow/check` | 扫描订阅现价，返回命中降价项并标记已提醒 |
| NL | POST | `/api/v1/nl-filter` | 自然语言 → 列表筛选条件 |
| NL | POST | `/api/v1/nl-session` | 同步自然语言标签会话 |
| Home | POST | `/api/v1/personalized-rank` | 首页个性化排行榜 |

---

## 5. 接口详情

> **每个接口固定结构**：接口名称 → 解决什么问题 → 请求 → 响应 → 错误 → 备注

---

### 5.1 Upload — 上传图片

**解决什么问题**  
用户拍照或选图后，先把图片交给服务端，获得本次识物会话 ID（`taskId`）。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/upload` |
| Content-Type | `multipart/form-data` |

**请求参数（Body）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| image | File | 是 | 图片文件 |

**响应示例**

```json
{
  "taskId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 400 | 缺少 image 字段 | 未传文件 |
| 500 | （具体消息） | 落盘或建任务失败 |

**备注**

- 上传后图片暂存至 `media/tasks_staging/`，**尚未写入识图结果**
- 每次 upload 都会创建**新** taskId，不可复用
- 无需登录

**curl 示例**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/upload \
  -F "image=@/path/to/photo.jpg"
```

---

### 5.2 Recognize — 触发识图（旧接口）

**解决什么问题**  
对已有 `taskId` 调用视觉模型（豆包），识别商品属性并返回结构化结果。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/recognize` |

**请求参数（Body JSON）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | upload 返回的任务 ID |
| imageUrl | string | 否 | 可选覆盖图片 URL |

**响应示例**

```json
{
  "taskId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "imageUrl": "/media/tasks/a1b2c3d4....jpg",
  "searchKey": "Apple iPhone 15 Pro 256GB",
  "productTitle": "Apple iPhone 15 Pro",
  "categoryL1": "电子产品",
  "categoryL2": "手机",
  "categoryL3": "智能手机",
  "brand": "Apple",
  "color": "原色钛金属",
  "style": "",
  "scene": "日常 / 通讯",
  "spec": "256GB",
  "material": "",
  "description": "",
  "confidence": 0.92
}
```

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 400 | 缺少 taskId / 无效 JSON | 参数问题 |
| 404 | 任务不存在 | taskId 无效 |
| 500 | （具体消息） | 豆包未配置或识图失败 |

**备注**

- 移动端主链路推荐用 **§5.3 Mobile BFF**，本接口保留供脚本联调
- 需配置 `USE_REAL_VISION=true` 及豆包 Key，见 [INTAKE.md](./INTAKE.md)
- 识图耗时较长，客户端超时建议 ≥ 60s（Dev 模式）

---

### 5.3 Attributes — 修正属性（旧接口）

**解决什么问题**  
用户手动修改识别出的品牌、颜色等属性，服务端更新搜索关键词并返回最新识别结果。

| 项目 | 说明 |
|------|------|
| 方法 | `PATCH` |
| 路径 | `/api/v1/attributes` |

**请求参数（Body JSON）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |
| imageUrl | string | 否 | 可选 |
| brand / color / spec / … | string | 否 | 要修改的属性字段，见 §7 RecognizeResult |

**响应**：与 §5.2 相同结构的 `RecognizeResult`。

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 404 | 任务不存在 | taskId 无效 |
| 400 | 无效 JSON | body 格式错误 |

**备注**

- Mobile 端推荐使用 §5.6 的 BFF PATCH（带 `version` 乐观锁）

---

### 5.4 Mobile BFF — 识图聚合流程

#### 5.4.1 Recognition Flow — 识图 + 卡片

**解决什么问题**  
一次请求完成「识图 + 生成快捷卡片」，移动端结果页只需调这一个接口（upload 之后）。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/mobile/recognition-flow` |

**请求参数（Body JSON）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | upload 返回的任务 ID |
| imageUrl | string | 否 | 可选 |

**响应示例（MobileResultBundle）**

```json
{
  "taskId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "status": "ready",
  "version": 1,
  "recognition": {
    "taskId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "imageUrl": "/media/tasks/....jpg",
    "searchKey": "Apple iPhone 15 Pro 256GB",
    "productTitle": "Apple iPhone 15 Pro",
    "categoryL1": "电子产品",
    "categoryL2": "手机",
    "categoryL3": "智能手机",
    "brand": "Apple",
    "color": "原色钛金属",
    "style": "",
    "scene": "日常 / 通讯",
    "spec": "256GB"
  },
  "cards": [
    {
      "id": "lowest_price",
      "title": "手机 · 最低价",
      "subtitle": "进入后按价格从低到高",
      "icon": "pricetag",
      "action": { "type": "lowest_price" }
    },
    {
      "id": "best_rating",
      "title": "手机 · 高好评",
      "subtitle": "进入后按好评率排序",
      "icon": "shield-checkmark",
      "action": { "type": "best_rating" }
    },
    {
      "id": "compare_all",
      "title": "全部同类比价",
      "subtitle": "查看全部同类商品",
      "icon": "sparkles",
      "action": { "type": "compare_all" }
    }
  ],
  "_meta": {
    "visionProvider": "doubao",
    "nlProvider": "rules",
    "generatedAt": "2026-06-07T12:00:00Z"
  }
}
```

**常见错误**：同 §5.2（404 任务不存在、500 识图失败）。

**备注**

- **不包含商品列表**；列表在用户点「立即比价」后通过 `POST /products` 获取
- 结果会缓存到 `RecognitionTask.result_snapshot_json`

---

#### 5.4.2 Get Result — 读取结果 Bundle

**解决什么问题**  
App 重新打开结果页、或需要刷新缓存时，按 taskId 拉取完整 bundle。

| 项目 | 说明 |
|------|------|
| 方法 | `GET` |
| 路径 | `/api/v1/mobile/result` |

**请求参数（Query）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |

**响应**：与 §5.4.1 相同结构的 `MobileResultBundle`（优先读 snapshot，必要时重建）。

**示例**

```bash
curl "http://127.0.0.1:8000/api/v1/mobile/result?taskId=a1b2c3d4-..."
```

---

#### 5.4.3 Patch Attributes — 改属性并刷新 Bundle

**解决什么问题**  
用户在结果页修改属性后，服务端更新属性、递增版本号，并返回最新 bundle。

| 项目 | 说明 |
|------|------|
| 方法 | `PATCH` |
| 路径 | `/api/v1/mobile/result/{taskId}/attributes` |

**Path 参数**

| 字段 | 说明 |
|------|------|
| taskId | 任务 ID（URL 路径中） |

**Body JSON**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| version | number | 建议 | 客户端当前版本；不一致返回 409 |
| brand / color / spec / … | string | 否 | 要修改的属性 |

**响应**：更新后的 `MobileResultBundle`，`version` 会 +1。

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 409 | version 冲突 | 并发修改，需先 GET 再 PATCH |
| 400 | version 须为整数 | version 格式错误 |

**示例**

```bash
curl -X PATCH "http://127.0.0.1:8000/api/v1/mobile/result/{taskId}/attributes" \
  -H "Content-Type: application/json" \
  -d '{"brand":"Apple","version":1}'
```

---

### 5.5 Recall — 召回与商品列表

#### 5.5.1 Smart Cards — 智能快捷卡片

**解决什么问题**  
根据识图属性生成「最低价」「官方店」「热销」等快捷入口卡片。

| 项目 | 说明 |
|------|------|
| 方法 | `GET` |
| 路径 | `/api/v1/smart-cards` |

**Query 参数**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |

**响应示例**

```json
{
  "cards": [
    {
      "id": "lowest_price",
      "title": "手机 · 最低价",
      "subtitle": "进入后按价格从低到高",
      "icon": "pricetag",
      "action": { "type": "lowest_price" }
    }
  ]
}
```

**备注**：BFF 识图流程已内嵌 cards；本接口供单独调试或旧客户端使用。

---

#### 5.5.2 Platform Summary — 平台比价摘要

**解决什么问题**  
用户点「立即比价」时，展示各电商平台（京东、天猫等）的召回数量、最低价、推荐理由，帮助选平台。

| 项目 | 说明 |
|------|------|
| 方法 | `GET` |
| 路径 | `/api/v1/platform-summary` |

**Query 参数**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |
| deviceId | string | 否 | 设备 ID；用于读取 `UserPromotionState` 与计算用户可达价 |

**响应示例**

```json
{
  "taskId": "a1b2c3d4-...",
  "totalSkuCount": 128,
  "recommendedPlatformKey": "jd",
  "platforms": [
    {
      "platformKey": "jd",
      "platformLabel": "京东",
      "rank": 1,
      "score": 0.91,
      "recommendReason": "建议优先浏览 京东，当前可达最优价 ¥374",
      "recallCount": 45,
      "highConfidenceCount": 32,
      "minPrice": 399,
      "avgPrice": 429,
      "priceBand": "偏低",
      "priceRank": 1,
      "hasCoupon": true,
      "maxSavings": 25,
      "discountTags": ["SPU通用店铺券"],
      "tags": ["低价优先", "折扣强"]
    }
  ],
  "aiDecision": {
    "recommended_platform": "jd",
    "summary": "建议优先浏览 京东，当前可达最优价 ¥374",
    "why": ["京东 可达最低价 ¥374"],
    "warnings": []
  },
  "bestOfferSummary": {
    "recommended_platform": "jd",
    "best_theoretical_price": 374,
    "best_reachable_price": 374,
    "comparison": [
      {
        "platform": "jd",
        "final_price": 374,
        "theoretical_price": 374,
        "reachable": true
      }
    ]
  },
  "platformOffers": [
    {
      "platform_key": "jd",
      "platform_label": "京东",
      "list_price": 399,
      "final_reachable_price": 374,
      "reachable": true,
      "promotions": [
        {
          "promotion_key": "jd:jd_promotions:34",
          "promotion_id": 34,
          "promotion_model": "jd_promotions",
          "title": "SPU通用店铺券",
          "discount_amount": 25,
          "threshold_amount": null,
          "is_stackable": false,
          "is_claim_required": true,
          "effective_status": "active",
          "claimed": true,
          "opted_out": false,
          "usable": true,
          "blocked_reason": "",
          "required_action": ""
        }
      ]
    }
  ],
  "_meta": {
    "taskVersion": 1,
    "recallBackend": "vector",
    "recallStatus": "ok"
  }
}
```

**备注**

- 仅做 recall + 统计，**不做 rerank**
- `platforms[].maxSavings` / `hasCoupon` / `discountTags` 来自 DB 优惠表 + 用户状态（[`commerce/unified_reader.py`](../server/compare/commerce/unified_reader.py)），与 `bestOfferSummary` 同源
- `platformOffers[].promotions` 为当前平台 recall 最低价 SKU 对应 SPU 下的**全量**优惠记录（含不可用原因与用户 `opted_out` 勾选状态）
- 联调前执行：`python manage.py seed_promotions --device-id <客户端UUID> --task-id <taskId>`
- 详见 [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)

---

#### 5.5.2.1 Platform Promotion Preference — 用户优惠勾选

**解决什么问题**  
平台选择页用户勾选/取消某张券是否参与计价，按 `deviceId` 持久化到 `UserPromotionState.opted_out`。

| 项目 | 说明 |
|------|------|
| 方法 | `PATCH` |
| 路径 | `/api/v1/platform-promotions/preference` |

**请求参数（Body JSON）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| deviceId | string | 是 | 设备 ID |
| platformKey | string | 是 | 平台 key，如 `jd` |
| promotionModel | string | 是 | 优惠表名，如 `jd_promotions` |
| promotionId | number | 是 | 优惠主键 |
| optedOut | boolean | 是 | `true` 表示用户不用该券 |
| taskId | string | 否 | 传入时清除该平台 AI 缓存，便于下次 `platform-summary` 重算文案 |

**响应示例**

```json
{
  "ok": true,
  "deviceId": "test-device-detail",
  "platformKey": "jd",
  "promotionModel": "jd_promotions",
  "promotionId": 34,
  "optedOut": true
}
```

---

#### 5.5.3 Products — 商品列表

**解决什么问题**  
按识图结果召回同类商品，支持排序、筛选、平台过滤和综合推荐重排；比价列表页的核心接口。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/products` |

**请求参数（Body JSON）**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |
| page | number | 否 | 页码，默认 1 |
| pageSize | number | 否 | 每页条数，默认 10，最大 50 |
| sort | string | 否 | `recommend`（默认）\| `price_asc` \| `price_desc` \| `sales` \| `rating` \| `near_history_low` |
| sortBy | string | 否 | 服务端排序键别名（优先于 `sort` 映射） |
| sortOrder / sortDir | string | 否 | `desc`（默认）\| `asc` |
| platform | string | 否 | 单平台 key，如 `jd`、`tmall` |
| platforms | string[] | 否 | 多平台 key，优先于 `platform` |
| filters | object | 否 | 见下表 |
| cardId | string | 否 | 快捷卡片 ID（与 `cardAction.type` 等价） |
| cardAction | object | 否 | SmartCard 动作，如 `{ "type": "lowest_price" }` |
| skipRerank | boolean | 否 | `true` 时跳过重排（调试用） |

**filters 对象**

| 字段 | 类型 | 说明 |
|------|------|------|
| minPrice / maxPrice | number | 价格区间 |
| color | string | 颜色 |
| minRating | number | 最低评分 |
| excludeBrands | string[] | 排除品牌 |
| keyword | string | 关键词（如「女」「男」） |
| shop | string | 店铺关键词（如「自营」） |
| isSelfOperated | boolean | 仅自营 |
| platformInclude | string[] | 平台 key 白名单 |

**响应示例**

```json
{
  "taskId": "a1b2c3d4-...",
  "searchKey": "Apple iPhone 15 Pro 256GB",
  "items": [
    {
      "id": "jd-12345",
      "spuId": "train_0",
      "title": "Apple iPhone 15 Pro 256GB 原色钛金属",
      "imageUrl": "https://res.cloudinary.com/example/spu-catalog/train_0.jpg",
      "price": 7999,
      "originalPrice": 8999,
      "platformKey": "jd",
      "platform": "京东",
      "shopType": "自营",
      "tags": ["包邮"],
      "sales": 1200,
      "rating": 4.9,
      "rank": 1
    }
  ],
  "stats": {
    "minPrice": 7799,
    "avgPrice": 8199,
    "maxSpread": 400,
    "lowestPlatform": "jd",
    "summary": "当前京东自营价格最低",
    "highlights": ["多款低于历史均价"]
  },
  "total": 45,
  "page": 1,
  "hasMore": true,
  "_meta": {
    "taskVersion": 1,
    "recallBackend": "vector",
    "recallLabel": "Apple iPhone 15 Pro 256GB",
    "recallStatus": "ok",
    "cacheKey": "...",
    "rerankProvider": "rec_v0.2.2",
    "requestSort": "recommend",
    "requestPlatform": "jd",
    "requestFilters": { "maxPrice": 8500 }
  }
}
```

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 400 | 缺少 taskId | 未传任务 ID |

**备注**

- `sort=recommend` 时走 rec 重排引擎，见 [RERANK.md](./RERANK.md)
- 平台过滤可用 body 级 `platform` / `platforms`，或 `filters.platformInclude`
- 全量排序结果有进程内缓存（默认 TTL 300s），翻页复用同一排序
- 传入 `platform` 时可在平台摘要之后延迟 rerank，见 [PLATFORM_DECISION_FLOW.md](./PLATFORM_DECISION_FLOW.md)

**示例**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/products \
  -H "Content-Type: application/json" \
  -d '{
    "taskId": "a1b2c3d4-...",
    "sort": "recommend",
    "page": 1,
    "pageSize": 10,
    "platform": "jd",
    "filters": { "maxPrice": 8500 }
  }'
```

---

### 5.6 Detail — 商品详情增值

#### 5.6.1 Price Trend — 价格走势

**解决什么问题**  
在商品详情页展示近 30 日价格曲线及当前价、历史最低价等统计。

| 项目 | 说明 |
|------|------|
| 方法 | `GET` |
| 路径 | `/api/v1/price-trend` |

**Query 参数**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID（关联识物上下文） |
| productId | string | 否 | 商品 ID；不传则返回任务级占位 |

**响应示例**

```json
{
  "productId": "jd-12345",
  "title": "Apple iPhone 15 Pro 256GB",
  "currentPrice": 7999,
  "lowestPrice": 7799,
  "lowestPriceDaysAgo": 12,
  "points": [
    { "date": "2026-05-08", "price": 8199 },
    { "date": "2026-06-07", "price": 7999 }
  ],
  "forecastPoints": []
}
```

**备注**

- `points` 优先读 `PriceSnapshot`；数据不足时用确定性占位曲线
- `forecastPoints` 由价格预测 Provider 返回，无预测时为空数组

---

#### 5.6.2 Purchase Plan — 购买决策

**解决什么问题**  
为单个商品生成结构化购买决策：立即购买 / 等等再买 / 换平台，并附带跨平台最优价说明。

| 项目 | 说明 |
|------|------|
| 方法 | `GET` |
| 路径 | `/api/v1/purchase-plan` |

**Query 参数**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |
| productId | string | 是 | 商品 ID（如 `jd-12345`） |
| deviceId | string | 否 | 设备 ID，用于优惠可达价与结果缓存 |
| userId | string | 否 | 预留用户 ID |

**响应示例（PurchaseDecisionResponse）**

```json
{
  "productId": "jd-12345",
  "source": "rule",
  "bestOfferSummary": {
    "recommended_platform": "jd",
    "best_theoretical_price": 374,
    "best_reachable_price": 374,
    "comparison": [
      {
        "platform": "jd",
        "final_price": 374,
        "theoretical_price": 374,
        "reachable": true
      }
    ]
  },
  "decision": {
    "decision": "buy_now",
    "recommended_platform": "jd",
    "summary": "当前价格接近近期低点，建议现在购买",
    "why": ["京东自营可达最低价 ¥374"],
    "steps": [
      { "order": 1, "title": "确认规格", "detail": "核对颜色与容量" }
    ],
    "warnings": []
  }
}
```

**decision.decision 枚举**

| 值 | 含义 |
|----|------|
| `buy_now` | 建议立即购买 |
| `wait` | 建议观望 / 设置降价提醒 |
| `switch_platform` | 建议换平台购买 |

**备注**

- 响应按 `productId` + `deviceId` 缓存至 `PurchasePlanCache`
- `USE_REAL_LLM=true` 且配置 DeepSeek Key 时，`source` 可为 `llm_v1`，见 [LLM.md](./LLM.md)
- 详见 [SHOPPING_ADVICE_FLOW.md](./SHOPPING_ADVICE_FLOW.md)

---

#### 5.6.3 Follow — 降价关注

**解决什么问题**  
用户按 SPU/SKU scope 订阅降价提醒；客户端通过 `deviceId` 与服务端 `MyFollow` 同步。

| 接口 | 方法 | 路径 | 主要参数 |
|------|------|------|----------|
| 创建/更新 | POST | `/api/v1/follow` | 见下表 |
| 取消关注 | POST/DELETE | `/api/v1/follow/remove` | `deviceId` + (`spuId` 或 `productId`)，可选 `scope`、`skuId`、`shopName`、`platform` |
| 查询状态 | GET | `/api/v1/follow/status` | Query 同 remove |
| 订阅列表 | GET | `/api/v1/follow/list` | Query: `deviceId`，可选 `scope` |
| 降价检查 | POST | `/api/v1/follow/check` | Body: `deviceId`；返回 `checked` 与 `triggered[]` |

**POST /follow/check Body**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| deviceId | string | 是 | 设备 UUID |

**响应**：`{ "checked": 3, "triggered": [{ "followId", "title", "productId", "taskId", "spuId", "scope", "targetPrice", "currentPrice" }] }`

同一 `targetPrice` 仅提醒一次；用户修改目标价后 `upsert` 会重置提醒状态，可再次命中。

**POST /follow Body**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| deviceId | string | 是 | 设备 UUID |
| spuId | string | 条件 | 与 `productId` 二选一；传 `productId` 时服务端自动解析 |
| productId | string | 条件 | 如 `jd-12345` |
| scope | string | 否 | `spu`（默认）\| `sku` \| `shop` |
| skuId | number | 条件 | `scope=sku` 时必填 |
| shopName / platform | string | 否 | 预留店铺级字段 |
| userId | string | 否 | 预留 |
| targetPrice | number | 否 | 目标价；缺省时按历史低价推算 |
| anchorPrice | number | 否 | 订阅时锚定价 |
| taskId / title | string | 否 | 展示与溯源 |

**scope 说明**

| scope | 含义 | 备注 |
|-------|------|------|
| `spu` | 同款全网最低价 | 默认 |
| `sku` | 仅当前 SKU 报价 | 需 `skuId` 或由 `productId` 解析 |
| `shop` | 店铺级 | **未开放**，返回 400 `SHOP_SCOPE_NOT_AVAILABLE` |

**响应示例（POST /follow）**

```json
{
  "id": 1,
  "deviceId": "uuid",
  "userId": null,
  "spuId": "train_0",
  "scope": "spu",
  "skuId": null,
  "shopName": null,
  "platform": null,
  "productId": "jd-12345",
  "taskId": "a1b2c3d4-...",
  "title": "商品标题",
  "targetPrice": 3500,
  "anchorPrice": 3999,
  "isActive": true,
  "createdAt": "2026-06-07T12:00:00+00:00",
  "updatedAt": "2026-06-07T12:00:00+00:00"
}
```

**响应示例（GET /follow/status）**

```json
{
  "following": true,
  "follow": { }
}
```

**响应示例（POST /follow/remove）**

```json
{
  "ok": true,
  "spuId": "train_0",
  "scope": "spu"
}
```

---

### 5.7 NL — 自然语言接口

> NL 解析默认走**规则引擎**；配置 `USE_REAL_LLM=true` + `DEEPSEEK_API_KEY` 后走 DeepSeek。见 [LLM.md](./LLM.md)、[NL_FILTERS.md](./NL_FILTERS.md)。

#### 5.7.1 NL Filter — 列表筛选

**解决什么问题**  
用户用自然语言描述筛选意图（如「只要京东、价格 8000 以下」），服务端解析为结构化 `filters`。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/nl-filter` |

**Body JSON**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| query | string | 是 | 用户输入的自然语言 |
| taskId | string | 否 | 可选，用于上下文 |

**响应示例**

```json
{
  "filters": {
    "maxPrice": 8000,
    "keyword": "256GB"
  },
  "sortBy": "price_asc",
  "interpretation": "筛选价格不超过 8000 元的 256GB 版本"
}
```

LLM 模式下还可能返回 `updates`、`persisted`、`searchKey` 等扩展字段。

客户端通常将返回的 `filters`（及可选 `sortBy`）合并进 `POST /products` 请求。

识别结果页属性修改走 `PATCH /api/v1/mobile/result/{taskId}/attributes` 或 `PATCH /api/v1/attributes`（手动表单），不再提供 NL 属性 API。

#### 5.7.2 NL Session — 同步标签会话

**解决什么问题**  
自然语言筛选以「标签」形式在客户端展示。用户删除标签后，客户端用本接口把当前标签列表同步回服务端，服务端据此更新 `RecognitionTask.nl_session_json` 和补充查询状态。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/nl-session` |

**Body JSON**

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| taskId | string | 是 | 任务 ID |
| tags / nlTags | NlSearchTag[] | 否 | 客户端当前保留的标签；不传等价于空数组 |
| supplementJson | object | 否 | 补充查询状态；不传时服务端从 tags 重建 |

**响应示例**

```json
{
  "ok": true,
  "persisted": true
}
```

**常见错误**

| HTTP | error | 原因 |
|------|-------|------|
| 400 | 缺少 taskId | 未传任务 ID |
| 400 | tags 须为数组 | tags / nlTags 不是数组 |

**备注**

- 本接口不重新调用 LLM，也不直接返回商品列表
- 同步后客户端继续用 `POST /products` 按最新 `filters` / `supplementJson` 拉列表

---

### 5.8 Home — 首页个性化

#### 5.8.1 Personalized Rank — 个性化排行榜

**解决什么问题**  
首页「为你推荐」榜单，基于用户历史识物记录聚合画像排序（**不使用当前 taskId**）。

| 项目 | 说明 |
|------|------|
| 方法 | `POST` |
| 路径 | `/api/v1/personalized-rank` |

**Body JSON（示例）**

```json
{
  "history": [
    { "attributes": { "categoryL1": "电子产品", "categoryL2": "手机", "brand": "Apple" } }
  ],
  "historyCount": 3,
  "limit": 10
}
```

也支持 `lastAttributes` / `attributes` 作为单条历史简写（无 `history` 数组时）。

**响应示例**

```json
{
  "title": "推荐榜单",
  "subtitle": "根据你的识物历史",
  "reason": "根据你的识物历史偏好推荐",
  "basedOnHistory": true,
  "items": [
    {
      "id": "jd-99",
      "spuId": "train_0",
      "title": "Sony WH-1000XM5 Headphones",
      "price": 2199,
      "platform": "Shopify",
      "platformKey": "shopify",
      "shopType": "Sony 官方店",
      "tags": [],
      "imageUrl": "https://example.com/img.jpg",
      "rank": 1
    }
  ],
  "_meta": {
    "homePersonalizer": "rule_home",
    "alignmentProvider": "alignment_stub",
    "basedOnHistory": true,
    "historyCount": 3
  }
}
```

**备注**：`items` 为 `ProductItem[]` 扁平结构（非嵌套 `item` 包装）；无历史时冷启动返回目录热门商品，`basedOnHistory` 为 `false`。

---

## 6. 数据模型

### 6.1 RecognizeResult / ProductAttributes

识图与属性修正的统一结构：

| 字段 | 类型 | 说明 |
|------|------|------|
| taskId | string | 任务 ID |
| imageUrl | string | 处理后图片 URL |
| searchKey | string | 服务端生成的搜索关键词 |
| productTitle | string | 商品标题（英文为主） |
| categoryL1 / L2 / L3 | string | 三级类目；L1 标准名见 `intake/mapper.py` `CATEGORY_L1_CANONICAL` |
| brand | string | 品牌 |
| color / style / scene / spec / material | string | 属性 |
| description | string | 用户自填描述 |
| confidence | number | 识图置信度（0–1，可选） |

### 6.2 MobileResultBundle

| 字段 | 类型 | 说明 |
|------|------|------|
| taskId | string | 任务 ID |
| status | string | `uploaded` \| `recognizing` \| `ready` \| `failed` |
| version | number | 乐观锁版本 |
| recognition | RecognizeResult | 识图结果 |
| cards | SmartCard[] | 快捷卡片 |
| _meta | object | Provider 名称、生成时间等 |

### 6.3 ProductItem（列表项）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | 商品唯一 ID（格式 `jd-{sku_pk}`） |
| spuId | string | 同款 SPU（多平台多 SKU 共享） |
| title / description | string | 标题与描述 |
| categoryL1 / L2 / L3, brand | string | 类目与品牌 |
| imageUrl / imageUrls | string / string[] | 主图 / 图集 |
| price / originalPrice | number | 现价 / 原价 |
| historyLowPrice | number | 历史低价参考 |
| platformKey / platform | string | 平台 key / 展示名 |
| shopType | string | 店铺类型 |
| tags | string[] | 标签（如自营、官方正品） |
| isSecondhand | boolean | 是否二手 |
| sales / rating | number | 销量 / 评分 |
| url | string | 商品外链 |
| rank | number | 列表排序序号（服务端写入） |

### 6.4 RecognitionTask（服务端内部）

客户端不直接访问，但理解它有助于联调：

| 字段 | 说明 |
|------|------|
| task_id | 即 API 中的 taskId |
| status / version | 任务状态与乐观锁 |
| attributes | 当前属性 JSON |
| query_item_json | 标准化搜索 query，供 recall / rerank |
| result_snapshot_json | BFF bundle 缓存 |

---

## 7. 错误码汇总

所有错误响应格式统一：

```json
{
  "error": "人类可读的错误说明"
}
```

| HTTP | 典型 error 文案 | 处理建议 |
|------|-----------------|----------|
| 400 | 缺少 taskId / 缺少 query / 无效 JSON | 检查必填参数与 Content-Type |
| 400 | 缺少 deviceId 或 productId | follow 接口参数不全 |
| 404 | 任务不存在 | 确认 taskId 来自有效 upload |
| 404 | 推荐语不存在 / 商品图片不存在 | 资源 ID 无效 |
| 409 | version 冲突 | GET result 取最新 version 后重试 PATCH |
| 500 | 识图/召回/LLM 异常消息 | 查服务端日志、`[TIMING]` 行 |

客户端（`client/src/services/api.ts`）对网络超时、413、5xx 有统一友好提示。

---

## 8. 调试说明

### 8.1 启动服务

```powershell
cd server
.\scripts\install-deps.ps1   # 首次
.\scripts\runserver.ps1      # http://0.0.0.0:8000
```

### 8.2 联调脚本（推荐）

均在 `server/scripts/`，自动使用 `.venv` Python：

| 脚本 | 覆盖链路 |
|------|----------|
| `test_upload.ps1` | Upload |
| `test_mobile_bff.ps1` | Upload → recognition-flow → GET result → PATCH attributes |
| `test_recall.ps1` | smart-cards + platform-summary + products |
| `test_platform_commerce.ps1` | platform-summary + purchase-plan（需 `-TaskId`） |
| `test_detail.ps1` | price-trend + purchase-plan + follow |
| `test_llm_nl.ps1` | nl-filter（需 Key + runserver） |
| `smoke_api.ps1` | 综合冒烟 |

### 8.3 耗时日志

服务端关键视图会打 `[TIMING]` 日志，见 [PERFORMANCE_TIMING.md](./PERFORMANCE_TIMING.md)。

### 8.4 客户端模式

| 模式 | 命令 | API |
|------|------|-----|
| Mock（离线） | `npm run start:clear` | 不调后端 |
| Dev（联调） | `npm run start:dev:clear` | 真实 `/api/v1/*` |

---

## 9. 附录

### 9.1 SmartCard action.type 枚举

**当前 BFF 默认卡片**（`recall/smart_cards.py`）：

| type | 含义 |
|------|------|
| lowest_price | 按价格从低到高 |
| best_rating | 按好评率排序 |
| compare_all | 全部同类比价 |

**列表 `cardAction` / `cardId` 还支持**：

| type | 含义 |
|------|------|
| hot_sales | 按销量排序 |
| official_only | 仅自营/旗舰 |
| similar_style | 相似款式（不过滤） |
| price_trend | 客户端预留 |
| precise_filter | 客户端预留 |

### 9.2 products sort 枚举

| sort | 含义 |
|------|------|
| recommend | 综合推荐（rec 重排，默认） |
| price_asc | 价格升序 |
| price_desc | 价格降序 |
| sales | 销量 |
| rating | 评分 |
| near_history_low | 接近历史低价 |

### 9.3 旧接口 vs Mobile BFF 选型

| 场景 | 推荐接口 |
|------|----------|
| 移动端识物结果页 | BFF：`recognition-flow` + `result` + PATCH attributes |
| PowerShell / 单元联调 | 旧接口：`upload` → `recognize` → `attributes` |
| 商品列表 / 详情 | 共用：`products`、`price-trend`、`purchase-plan` |

### 9.4 相关源码与契约索引

| 模块 | 路径 |
|------|------|
| OpenAPI 3.0 | `docs/openapi.yaml` |
| 入口 | `server/smart_price/urls.py` |
| v1 聚合 | `server/compare/api/v1/urls.py` |
| Intake | `server/compare/intake/urls.py` |
| Mobile BFF | `server/compare/mobile/urls.py` |
| Recall | `server/compare/recall/urls.py` |
| Detail | `server/compare/detail/urls.py` |
| 客户端类型 | `client/src/types/*.ts` |

### 9.5 文档编写原则（本文结构说明）

本文按「**先懂业务 → 再懂约定 → 再查接口 → 最后查模型与调试**」组织，每个接口固定包含：

1. **解决什么问题**（何时调用）  
2. **方法与路径**（怎么调）  
3. **请求参数**（传什么）  
4. **响应示例**（得到什么）  
5. **错误与备注**（出错怎么办）

---

**一句话总结**：API 文档的价值，是让读者**立刻知道什么时候调、怎么调、调完得到什么** —— 按 taskId 串联「上传 → 识图 → 比价 → 详情」即可跑通全链路。
