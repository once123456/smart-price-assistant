# 快速启动指南

本文档说明如何在本机从零跑通 **Django 后端 + Expo 客户端**，含环境要求、首次安装与日常启动。

> 架构细节见 [ARCHITECTURE.md](./ARCHITECTURE.md) · 模块开发见 [DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md)

---

## 1. 环境要求

| 组件 | 要求 | 说明 |
|------|------|------|
| 操作系统 | Windows 10/11（文档以 PowerShell 为例） | macOS/Linux 命令类似 |
| Python（server） | **3.10 ~ 3.13** | 推荐 `server/.venv`，见下文 |
| Node.js（client） | 18+（建议 LTS） | 跑 Expo |
| 数据库 | `server/db.sqlite3` | 从开发机拷贝或 Shopify 导入 |

**不推荐**：Conda 环境 `priceai`（Python 3.8）— 无法加载 rec 重排，且部分机器 Conda 根环境已损坏。

**rec 重排** 需要 Python ≥ 3.10；`install-deps.ps1` 会自动用 `py -3.11` 等创建 `server/.venv`。

---

## 2. 首次安装（一次性）

### 2.1 后端

```powershell
cd G:\智能识物app助手\APP\server
.\scripts\install-deps.ps1
```

脚本会：

1. 优先使用已有 `server\.venv`（Python 3.10+）
2. 否则用 Windows `py` 启动器创建 `.venv`
3. 安装 `requirements.txt`（Django、rec 重排、rembg 抠图、向量召回、catalog-tools 等全部依赖）
4. 执行 `manage.py check` 并校验 rec 引擎是否可加载；自动下载 rembg 权重 `u2net.onnx`

务必用 **同一 `.venv`** 安装依赖并启动服务，不要用全局 `pip install` 后仍用 `.venv` 跑 `runserver`（会缺包或缺权重导致 500）。权重下载失败时可手动：

```powershell
.\.venv\Scripts\python.exe scripts\sync_recognition_weights.py --download-rembg
```

详见 [RECOGNITION.md](./RECOGNITION.md)。

### 2.2 数据库迁移

```powershell
cd G:\智能识物app助手\APP\server
.\.venv\Scripts\python.exe manage.py migrate
```

商品数据：将开发机的 **`server/db.sqlite3`** 复制到同路径（推荐）。详见 [DATA_SHOPIFY.md](./DATA_SHOPIFY.md)。

### 2.3 可选配置

| 能力 | 配置文件 | 开关 |
|------|----------|------|
| LLM（NL / 购买方案） | `server/compare/llm/.env` | `USE_REAL_LLM=true` + `DEEPSEEK_API_KEY` |
| 豆包识图 | `server/compare/intake/llm_rec/.env` | `server/.env` 中 `USE_REAL_VISION=true` |
| 服务端总开关 | `server/.env` | 从 `.env.example` 复制 |
| 列表翻页缓存 | `server/.env` | `PRODUCTS_LIST_CACHE_TTL=300`（默认） |

详见 [LLM.md](./LLM.md)、[INTAKE.md](./INTAKE.md)、[NL_FILTERS.md](./NL_FILTERS.md)（列表 NL 与 rec 筛选）。

### 2.4 前端

```powershell
cd G:\智能识物app助手\APP\client
npm install
```

---

## 3. 日常启动（两个终端）

### 终端 A — 后端 API

```powershell
cd G:\智能识物app助手\APP\server
.\scripts\runserver.ps1
```

默认监听 **`http://0.0.0.0:8000`**（本机 `http://127.0.0.1:8000`）。

等价命令：

```powershell
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

### 终端 B — Expo 客户端

| 模式 | 命令 | 说明 |
|------|------|------|
| Mock（离线） | `npm run start:clear` | 不连后端，演示 UI |
| Dev（联调） | `npm run start:dev:clear` | 读 `.env.dev`，连真实 API |

```powershell
cd G:\智能识物app助手\APP\client
# 先确保 server 已启动，再：
npm run start:dev:clear
```

**真机调试**：编辑 `client/.env.dev`，将 API 地址改为电脑 WLAN IPv4，例如：

```env
EXPO_PUBLIC_APP_MODE=dev
EXPO_PUBLIC_API_BASE_URL=http://192.168.1.100:8000
```

不要用 `127.0.0.1`（手机访问不到电脑本机回环地址）。改后重新 `npm run start:dev:clear`。

---

## 4. 启动模式对照

```text
┌─────────────────┐     Mock          ┌──────────┐
│  Expo Client    │ ───────────────►│ 本地 Mock │
└─────────────────┘                 └──────────┘

┌─────────────────┐     Dev           ┌──────────┐
│  Expo Client    │ ──HTTP:8000────►│  Django   │
└─────────────────┘                 │  server   │
                                    └──────────┘
```

| 你想… | Server | Client |
|--------|--------|--------|
| 只看 UI | 可不启 | `npm run start:clear` |
| 识物 + 比价全流程 | `runserver.ps1` | `npm run start:dev:clear` |
| 带 DeepSeek | server + `llm/.env` | `start:dev:clear` |
| 带豆包识图 | `USE_REAL_VISION` + `llm_rec/.env` | 同上 |

---

## 5. 冒烟验证

在**项目根目录**或 `server` 下（server 已启动时部分脚本需要）：

```powershell
# 从 APP 根目录
.\server\scripts\test_recall.ps1      # 卡片 + 商品列表（需 ProductSPU/SKU）
.\server\scripts\test_mobile_bff.ps1  # BFF 识物流程
.\server\scripts\test_llm_agent.ps1   # LLM 层（可不启 runserver）
```

脚本自动通过 `server/scripts/resolve-python.ps1` 选择 `.venv` 中的 Python。

验证 rec 重排已启用（在 server 目录）：

```powershell
.\.venv\Scripts\python.exe -c "
import os; os.environ.setdefault('DJANGO_SETTINGS_MODULE','smart_price.settings')
import django; django.setup()
from compare.rerank.service import _rec_runtime_ok
from compare.providers.registry import get_recommend_ranker
print('rec_runtime_ok:', _rec_runtime_ok())
print('ranker:', get_recommend_ranker().name)
"
```

期望：`rec_runtime_ok: True`、`ranker: rec_v0_recommend`（首页 Alignment 为 `rec_v0_alignment`）。

---

## 6. 常用脚本一览

| 脚本 | 用途 |
|------|------|
| `server/scripts/install-deps.ps1` | 创建/更新 `.venv`、依赖与 vendor/rec 漂移检测 |
| `server/scripts/diff-vendor-rec.ps1` | 单独对比 `vendor/rerank` 与 `rec/rerank` 是否一致 |
| `server/scripts/runserver.ps1` | 启动 Django |
| `server/scripts/resolve-python.ps1` | 解析当前应使用的 Python（被其它脚本调用） |
| `server/scripts/test_*.ps1` | 各模块联调 |

---

## 7. 常见问题

### `conda` 不是内部或外部命令

未加入 PATH。本项目**不依赖 conda**；使用 `server/.venv` 即可。

### `conda install` 报 `_ctypes` / `_socket` ModuleNotFoundError

说明 **Miniconda 根环境损坏**，无法用 conda 自我修复。请：

- 继续使用 **`server/.venv`**（推荐），或  
- 重装 [Miniconda](https://docs.conda.io/en/latest/miniconda.html) 后再建环境  

不要再用 `G:\miniconda3\envs\priceai`（Python 3.8）跑 server。

### 比价列表仍是简单规则排序（`rule_v1`）

检查：

1. `.\.venv\Scripts\python.exe --version` 是否 ≥ 3.10  
2. `server/.env` 中 `ENABLE_REC_RERANK` 是否为 `false`（默认应为 true）  
3. 上文「验证 rec 重排」输出是否为 `rec_v0_recommend`

### 客户端连不上后端

1. server 是否 `0.0.0.0:8000` 已监听  
2. `.env.dev` 的 IP 是否为 **WLAN IPv4**  
3. 手机与电脑是否同一 WiFi；防火墙是否放行 8000  

### 商品列表为空

`db.sqlite3` 中无匹配 `ProductSPU`；拷贝数据库或跑 `test_recall.ps1` 看 `total` 是否为 0。

---

## 8. 下一步

- 改业务逻辑：[DEVELOPMENT_WORKFLOW.md](./DEVELOPMENT_WORKFLOW.md)  
- 重排 / 综合推荐：[RERANK.md](./RERANK.md)  
- 列表 NL 与筛选统一：[NL_FILTERS.md](./NL_FILTERS.md)  
- API Key：[LLM.md](./LLM.md)
