# Provider 热插拔指南

> 架构总览 [ARCHITECTURE.md](./ARCHITECTURE.md#providers-layer) · LLM 配置 [LLM.md](./LLM.md)

## 设计原则

业务代码**只依赖** `compare.providers.registry` 工厂函数，不直接 import 具体模型：

```python
from compare.providers.registry import get_nl_parser, get_vision_recognizer

parser = get_nl_parser()
result = parser.parse_filter(query, task_id=task_id)
```

换模型 = 改环境变量或 `.env`，**无需改** `mobile/views`、`orchestration/flow.py`、客户端。

## 三层结构

```text
业务层 (intake / recall / detail / api)
    ↓ 只调 registry.get_*()
Provider 注册表 (providers/registry.py)
    ↓ 按 {CAPABILITY}_PROVIDER 选择
具体实现 (rules / openai / http / doubao / rec)
```

| 层 | 目录 | 职责 |
|----|------|------|
| 契约 | `providers/base.py` | Protocol：`VisionRecognizer`、`NlParser` 等 |
| 注册 | `providers/registry.py` | 根据 env 返回实现 |
| 配置 | `providers/capability_config.py` | 解析 `{CAPABILITY}_PROVIDER` |
| OpenAI 兼容 | `llm/backend.py` + `llm/client.py` | 任意 Chat Completions API |
| HTTP Agent | `providers/http_bridge.py` | 转发到自建推理服务 |

## 能力与环境变量

| 能力 | 工厂函数 | 环境变量 | 可选值 |
|------|----------|----------|--------|
| 视觉识物 | `get_vision_recognizer()` | `VISION_PROVIDER` | `doubao`（默认）、`http` |
| | | `VISION_HTTP_URL` | 自建识图 Agent URL |
| NL 列表筛选 | `get_nl_parser()` | `NL_PARSER_PROVIDER` | `rules`、`openai`、`http` |
| | | `NL_PARSER_HTTP_URL` | 自建 NL Agent URL |
| 购买方案 | `get_purchase_plan_provider()` | `PURCHASE_PLAN_PROVIDER` | `rule`、`openai`、`http` |
| | | `PURCHASE_PLAN_HTTP_URL` | 自建购买决策 Agent |
| 平台选择 | `get_platform_selection_provider()` | `PLATFORM_SELECTION_PROVIDER` | `rules`、`openai` |
| 列表综合推荐 | `get_recommend_ranker()` | `RECOMMEND_RANK_HTTP_URL` | HTTP 自研（预留） |
| 首页个性化 | `get_home_personalizer()` | `HOME_PERSONALIZED_HTTP_URL` | HTTP 自研（预留） |

未设置 `{CAPABILITY}_PROVIDER` 时行为与改造前一致（如 `USE_REAL_LLM=true` 时 NL 走 DeepSeek）。

## 方式一：换 OpenAI 兼容 API（最常见）

在 `server/compare/llm/.env` 配置：

```env
USE_REAL_LLM=true
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```

也支持通义、Moonshot、自建 vLLM 等任意 OpenAI Chat Completions 兼容端点。  
旧变量 `DEEPSEEK_*` 仍有效；**`LLM_*` 优先**。

指定能力强制走 LLM：

```env
NL_PARSER_PROVIDER=openai
PURCHASE_PLAN_PROVIDER=openai
```

重启 `runserver` 即可生效。

## 方式二：HTTP Agent（完全自建模型）

将请求 POST 到你的服务，响应 JSON 须符合现有契约。

### NL 筛选 `NL_PARSER_PROVIDER=http`

```http
POST {NL_PARSER_HTTP_URL}
Content-Type: application/json

{
  "query": "只要黑色的",
  "taskId": "uuid",
  "existing_tags": [],
  "existing_supplement": ""
}
```

响应：与 `compare.llm.nl_query.rules.parse_nl_filter` 相同结构的 `filters` 对象。  
失败时自动回退 `rules`。

### 视觉识物 `VISION_PROVIDER=http`

```http
POST {VISION_HTTP_URL}

{ "taskId": "uuid", "imageUrl": "/media/tasks/xxx.jpg" }
```

响应：识图 `attributes` dict（与豆包识图输出字段一致）。

### 购买方案 `PURCHASE_PLAN_PROVIDER=http`

```http
POST {PURCHASE_PLAN_HTTP_URL}

{ "taskId": "uuid", "productId": "train_0", "deviceId": "..." }
```

响应：与 `run_purchase_decision_pipeline` 返回结构一致。  
失败时回退规则引擎。

## 方式三：新增 Provider 类（扩展点）

1. 在 `providers/` 下实现类，含 `name` 与约定方法（见 `base.py`）。
2. 在 `registry.py` 对应 `get_*()` 增加分支。
3. 增加 `{CAPABILITY}_PROVIDER=your_mode` 环境变量。

业务层与编排层**不应**修改。

## 响应元数据

BFF bundle 的 `_meta` 会记录当前 Provider 名称，便于联调：

- `visionProvider`
- `nlProvider`
- `alignmentProvider`

## 验收

```powershell
cd server
.\scripts\test_llm_agent.ps1
.\scripts\test_llm_nl.ps1
```

切换 Provider 后复跑上述脚本，确认 `_meta` 中 provider 名称与预期一致。
