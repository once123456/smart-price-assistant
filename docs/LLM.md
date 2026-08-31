# DeepSeek LLM 接入说明

> 架构总览：[ARCHITECTURE.md](./ARCHITECTURE.md) · 开发工作流：[DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md) · 文件溯源：[TRACELINK.md](./TRACELINK.md)

本文档记录 **LLM 功能的设计、配置与联调**，对应独立模块 `server/compare/llm/`。

---

## 1. 功能概览

| # | 场景 | 客户端入口 | API | Agent |
|---|------|------------|-----|--------|
| 1 | 比价列表 · 二次描述 / 筛选 | `NlSearchBar` | `POST /api/v1/nl-filter` | `nl_query`（`list_refine`，属性变更会落库并刷新召回） |
| 2 | 商品详情 · 购买方案 | `PurchasePlanSection` | `GET /api/v1/purchase-plan` | `purchase_decision`（`run_purchase_decision_agent`） |
| 3 | 平台总结 · 平台选择说明 | `PlatformSelectScreen` | `GET /api/v1/platform-summary` | `platform_selection`（`run_platform_selection_agent`） |

**列表 NL 与 rec 过滤**：功能 1 是 App 主链路上 **自然语言 → `ProductFilters` 的唯一入口**；综合推荐重排（rec）通过 `client_filters_to_rec` 消费同一套 `filters`，**不应**在 rec 内再用 `QueryFilterParser` 重复解析用户原句。两套机制对照与收敛计划见 [NL_FILTERS.md](./NL_FILTERS.md)。

识别结果页属性修改现为 **手动表单**（`EditAttributesModal` → PATCH attributes），不再走 NL API。

暂不做：会话记忆、长期用户画像存储、`price_insight` 列表 AI 摘要。

---

## 2. API Key 在哪里配置（必读）

### 推荐位置（本地密钥，不提交 Git）

**[`server/compare/llm/.env`](../server/compare/llm/.env)**

1. 若尚无该文件，从模板复制：

   ```powershell
   cd server\compare\llm
   copy .env.example .env
   ```

2. 编辑 `.env`，填入 DeepSeek Key 并开启 LLM：

   ```env
   USE_REAL_LLM=true
   DEEPSEEK_API_KEY=sk-你的真实Key
   DEEPSEEK_BASE_URL=https://api.deepseek.com
   DEEPSEEK_MODEL=deepseek-chat
   LLM_MAX_TOOL_ROUNDS=5
   DEEPSEEK_TIMEOUT=60
   ```

3. **勿将 `.env` 提交到 Git**（已在根目录 `.gitignore` 中忽略 `server/compare/llm/.env`）。

Key 获取：[DeepSeek 开放平台](https://platform.deepseek.com)。

### 可选位置

| 文件 | 说明 |
|------|------|
| [`server/.env`](../server/.env) | 与 Django 其它变量共用；若存在，启动时先加载，可被 `compare/llm/.env` **覆盖** |
| 系统环境变量 | 适合 CI/部署；本地开发建议只用 `compare/llm/.env` |

模板（无真实 Key，可提交）：[`server/compare/llm/.env.example`](../server/compare/llm/.env.example)、[`server/.env.example`](../server/.env.example)。

### 加载时机

- `manage.py` / `wsgi.py` / `settings.py` 启动时通过 `compare/llm/env_loader.py` 自动 `load_dotenv`。
- 修改 `.env` 后需 **重启** `runserver` 才生效。

### 如何确认已生效

```powershell
.\server\scripts\test_llm_agent.ps1
```

期望输出：`nl_provider llm_v1`、`llm_configured True`。若为 `rules` / `False`，检查 Key 是否为占位符 `your-deepseek-api-key-here` 或 `USE_REAL_LLM` 未设为 `true`。

---

## 3. 模块结构

```text
server/compare/llm/
  .env                 # 本地 Key（Git 忽略）
  .env.example         # 模板
  env_loader.py        # 加载 server/.env + llm/.env
  config.py            # DEEPSEEK_* 读取
  client.py            # DeepSeek Chat Completions + 工具循环
  schemas.py           # 各 Agent 常量 re-export
  nl_query/            # 列表 NL（list_refine）
    agent.py
    prompts.py
    tools.py
    rules.py           # 规则 fallback（原 filters/nl_rules）
  purchase_decision/   # 购买决策
    agent.py
    prompts.py
    tools.py
  platform_selection/  # 平台选择说明
    agent.py
    prompts.py
    tools.py
```

Provider 薄适配（不改 HTTP 路由）：

- [`providers/nl_parser.py`](../server/compare/providers/nl_parser.py) — `LlmNlParser` / `RuleNlParser`
- [`providers/purchase_plan_agent.py`](../server/compare/providers/purchase_plan_agent.py) — `LlmPurchasePlanProvider`
- [`providers/registry.py`](../server/compare/providers/registry.py) — `USE_REAL_LLM` + `DEEPSEEK_API_KEY` 选型

---

## 4. 数据流

```mermaid
flowchart LR
  subgraph client [Client Dev]
    NlBar[NlSearchBar]
    Detail[ProductDetail]
  end
  subgraph api [API v1]
    NLFilter[nl-filter]
    Plan[purchase-plan]
  end
  subgraph llm [compare/llm]
    NLAgent[nl_query]
    PlanAgent[purchase_decision]
    PSAgent[platform_selection]
    DS[DeepSeek API]
  end
  subgraph db [DB]
    Task[RecognitionTask]
    Recall[recall/products]
  end
  NlBar --> NLFilter --> NLAgent --> DS
  NLAgent -->|updates| Task --> Recall
  Detail --> Plan --> PlanAgent --> DS
```

- **列表 NL**：`nl-filter` 返回 `{ filters, sortBy, interpretation, updates?, persisted? }`；服务端在 `list_refine` 且含 `updates` 时会写库并刷新 `query_item_json`。客户端随后带 `filters` 调 `POST /products`；rec 侧见 [NL_FILTERS.md](./NL_FILTERS.md)。
- **购买方案**：读商品快照 + 价格走势 → 工具提交 `plans` → 写入 `PurchasePlanCache`（`source`: `llm_v1` / `rule`）。

---

## 5. API 契约摘要

### POST `/api/v1/nl-filter`

请求：`{ "query": "2000以内 便宜 好评", "taskId": "..." }`  
响应：`{ "filters": { "maxPrice": 2000 }, "sortBy": "good_rate", "interpretation": "...", "updates": {}, "persisted": false }`

### GET `/api/v1/purchase-plan?taskId=&productId=`

响应：`{ "productId", "plans": [...], "source": "llm_v1" }`（字段对齐 `client/src/types/purchasePlan.ts`）

---

## 6. 提示词工程

修改后重启 `runserver`：

| 文件 | 用途 |
|------|------|
| [`nl_query/prompts.py`](../server/compare/llm/nl_query/prompts.py) | NL 系统提示 + `list_refine` 场景模板 |
| [`purchase_decision/prompts.py`](../server/compare/llm/purchase_decision/prompts.py) | 购买决策系统提示与约束（禁止编造价格等） |
| [`platform_selection/prompts.py`](../server/compare/llm/platform_selection/prompts.py) | 平台选择系统提示与约束 |

---

## 7. 回退策略

- 未配置 Key、`USE_REAL_LLM=false` 或 DeepSeek 请求失败 → NL 回退 [`nl_query/rules.py`](../server/compare/llm/nl_query/rules.py)，购买/平台选择回退编排器内规则逻辑（[`commerce/orchestrator.py`](../server/compare/commerce/orchestrator.py)）。
- 不会因 LLM 失败直接 500（`LlmNlParser` 内 `try/except`）。

---

## 8. 联调脚本

| 脚本 | 说明 |
|------|------|
| [`install-deps.ps1`](../server/scripts/install-deps.ps1) | 安装 `requirements.txt` |
| [`test_llm_agent.ps1`](../server/scripts/test_llm_agent.ps1) | Django 内直接测 Agent（可不启 runserver） |
| [`test_llm_nl.ps1`](../server/scripts/test_llm_nl.ps1) | HTTP 测 `nl-filter`（需 runserver） |

**PowerShell 乱码说明**：若 `test_llm_nl.ps1` 里 `interpretation` 显示乱码，多为终端用 GBK 解码 UTF-8 响应；脚本已用 UTF-8 解码。App 内 axios 不受影响。

---

## 9. Python 环境

服务端使用 **`server/.venv`**（Python 3.10+），由 [`install-deps.ps1`](../server/scripts/install-deps.ps1) 创建；依赖见 [`server/requirements.txt`](../server/requirements.txt)。

---

## 10. 客户端相关文件

| 文件 | 说明 |
|------|------|
| `client/src/services/llmFilter.ts` | 列表 NL |
| `client/src/screens/ProductListScreen.tsx` | NL 后刷新列表 |
| `client/src/components/EditAttributesModal.tsx` | 手动改属性（不走 NL） |

客户端 **不需要** 配置 DeepSeek Key；Key 仅存在于服务端。

---

## 11. 与 rec `QueryFilterParser` 的分工

| 能力 | 列表 NL（本文档） | rec 内置解析 |
|------|-------------------|--------------|
| 用户入口 | `NlSearchBar` → `nl-filter` | 仅当 `RerankRequest.query.raw_text` 非空（独立 rec API / 评测） |
| 实现 | `nl_query`（`agent` + `tools`） | `QueryFilterParser` / 可选 `LLMQueryFilterParser` |
| 输出 | 客户端 `filters` 对象 | `query.filters` + `preferences` |
| 线上列表 | **负责** | **只读**适配层映射后的 filters |

逐步收敛：扩展 `client_filters_to_rec`、减少 `raw_text`、让 rec 在 filters 已齐全时跳过规则解析。详见 [NL_FILTERS.md](./NL_FILTERS.md) §6–7。
