# 智能识物价助手（APP）

通过拍照识物，将一张商品图片转化为可比较的跨平台商品列表、购买建议与降价关注。客户端为 Expo React Native，服务端为 Django 单体 API。

## 荣誉

- **字节 AI 全栈挑战赛 — 优秀奖**

## 团队成员

- Huang Huakai
- Huang Huakun

---

## 模块划分

系统按「写路径 / 读路径 / LLM 旁路」组织，核心逻辑集中在 `server/compare/`。

| 模块 | 路径 | 职责 |
|------|------|------|
| **Intake（识物入库）** | `server/compare/intake/` | 图片上传、豆包 Vision 识图、rembg 抠图、属性编辑；**写** `RecognitionTask` |
| **Orchestration（编排）** | `server/compare/orchestration/` | 串起识图 → 静态卡片 → 结果快照；`effective_query` 合并 NL 补充条件 |
| **Recall（商品召回）** | `server/compare/recall/` | 向量 + 多路召回、SmartCard、商品列表、平台总结；**只读** Task |
| **Rerank（综合重排）** | `server/compare/rerank/` | 比价列表「综合推荐」排序；`vendor/` 为 rec 重排引擎 |
| **Detail（商品详情）** | `server/compare/detail/` | 价格走势、购买方案、降价关注（Follow） |
| **Commerce（跨平台比价）** | `server/compare/commerce/` | 优惠比较、合成报价、促销上下文 |
| **Filters（列表筛选）** | `server/compare/filters/` | 商品列表筛选规则；NL Agent 失败时的 fallback |
| **Home（首页推荐）** | `server/compare/home/` | 基于识物历史的个性化推荐（与列表推荐独立） |
| **LLM Agents** | `server/compare/llm/` | NL 自然语言筛选、平台选择、购买决策三个 Agent |
| **Providers（能力接入）** | `server/compare/providers/` | Vision / NL / Rerank / Alignment 等模型的**唯一切换位** |
| **Mobile BFF** | `server/compare/mobile/` | 移动端聚合接口（`recognition-flow`、`result` 等） |
| **API 入口** | `server/compare/api/v1/` | 统一 HTTP 路由，前缀 `/api/v1/` |
| **Client（移动端）** | `client/src/` | Expo RN 界面与 HTTP 调用，不直连模型 |

**主链路**：拍照 → 上传 → 识图（Intake）→ 结果页（BFF）→ 平台选择 / 商品列表（Recall + Rerank）→ 详情与购买方案（Detail + LLM）。

更完整的架构说明见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)、[docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md)。

---

## 目录结构

```text
APP_final/
├── client/                         # Expo React Native 客户端
│   ├── src/
│   │   ├── screens/                # 页面：拍照、预览、识图结果、列表、详情、降价提醒等
│   │   ├── components/             # 可复用 UI 组件
│   │   ├── navigation/             # 路由与 Tab 导航
│   │   ├── services/               # API 调用（upload、recognize、products 等）
│   │   ├── hooks/                  # 识图进度、降价监控等自定义 Hook
│   │   ├── constants/              # 配置、主题、平台与类目常量
│   │   ├── types/                  # TypeScript 类型定义
│   │   ├── utils/                  # 图片处理、文本解析等工具
│   │   ├── mocks/                  # 开发期 Mock 数据
│   │   └── contexts/               # 主题等全局 Context
│   ├── assets/                     # 应用图标与启动图
│   ├── scripts/                    # 带环境变量的启动脚本
│   └── .env.dev                    # 前端服务端地址等配置
│
├── server/                         # Django 后端
│   ├── smart_price/                # Django 项目配置（settings、根 urls、wsgi）
│   ├── manage.py
│   ├── requirements.txt
│   ├── db.sqlite3                  # SQLite 数据库（需单独下载）
│   └── compare/                    # 核心业务 App
│       ├── api/v1/                 # HTTP 路由与视图
│       ├── mobile/                 # 移动端 BFF
│       ├── orchestration/          # 识图流程编排
│       ├── intake/                 # 上传 / 识图 / 属性
│       │   ├── llm_rec/            # 豆包 Vision 识图配置（.env）
│       │   └── recognition/        # rembg 抠图与权重
│       ├── recall/                 # 召回与商品列表
│       │   └── recall/             # data3 向量召回引擎与 artifacts
│       ├── rerank/                 # 重排适配层
│       │   └── vendor/             # rec 重排引擎（线上实际代码）
│       ├── detail/                 # 详情、走势、关注
│       ├── commerce/               # 跨平台优惠与合成报价
│       ├── filters/                # 列表筛选
│       ├── home/                   # 首页个性化推荐
│       ├── llm/                    # DeepSeek Agent（NL / 平台 / 购买）
│       ├── providers/              # 模型能力注册与切换
│       ├── alignment/              # Item-Alignment 打分
│       ├── management/commands/    # 管理命令（建索引、种子数据等）
│       ├── migrations/             # 数据库迁移
│       └── models.py               # ORM 模型（RecognitionTask、ProductSPU/SKU 等）
│
└── docs/                           # 技术文档（API、架构、各模块说明）
```

**配置与权重要点**：

| 配置项 | 路径 |
|--------|------|
| 前端连接服务端 | `client/.env.dev` |
| 图像理解（豆包） | `server/compare/intake/llm_rec/.env` |
| 语言模型（DeepSeek） | `server/compare/llm/.env` |
| 向量召回权重 | `server/compare/recall/recall/artifacts/data3_template/` |

---

## 快速启动

### 安装环境

```powershell
# 终端 1 — 后端
cd server
python -m pip install -r requirements.txt         # 首次
# 终端 2 — 客户端
cd client
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
npm install                           # 首次
```


### 配置API
根据目录下的.env.example 创建.env 文件来配置API 
- 配置前端链接服务端IPv4地址： client\.env.dev
- 图像理解模型：server\compare\intake\llm_rec
- 语言模型： server\compare\llm
---

### 下载模型权重和数据库
- 模型权重下载地址：https://drive.google.com/drive/folders/13WCztOvLH2TBQNjU0-hJ9bvp07Iru6R_?usp=sharing
- 模型权重：下载到 server\compare\recall\recall\artifacts 中 变为server\compare\recall\recall\artifacts\data3_template\...
- 数据库下载地址： https://drive.google.com/file/d/1lf7Zpo7BpS9vMxz-DlTcTCDlpfUjBMu6/view?usp=sharing
- 数据库：下载到 \server 中 变为 server\db.sqlite3

### 启动
```powershell
# 终端 1 — 后端
cd server
python manage.py runserver 0.0.0.0:8000

# 终端 2 — 客户端
cd client
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
npm run start:dev:clear
使用expo手机端扫码浏览体验
```


## 文档导航

| 文档 | 说明 |
|------|------|
| **[docs/README.md](docs/README.md)** | 文档总索引 |
| [docs/API.md](docs/API.md) | **API 接口文档**（联调入口：约定、主链路、请求/响应示例） |
| [docs/GETTING_STARTED.md](docs/GETTING_STARTED.md) | 安装、启动、冒烟、FAQ |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层、BFF、Provider、环境变量 |
| [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md) | 模块开发流程、intake/recall 联调 |
| [docs/RERANK.md](docs/RERANK.md) | rec 重排、vendor 目录、列表缓存 |
| [docs/RECALL_VECTOR.md](docs/RECALL_VECTOR.md) | data3 向量召回、embedding、试点导入 |
| [docs/RECALL_DATA_BOUNDARIES.md](docs/RECALL_DATA_BOUNDARIES.md) | Recall 层数据边界（读写契约、缓存、禁止清单） |
| [docs/NL_FILTERS.md](docs/NL_FILTERS.md) | 列表 NL（DeepSeek）与 rec 筛选统一、收敛路线 |
| [docs/LLM.md](docs/LLM.md) | DeepSeek API Key、NL、购买方案 |
| [docs/INTAKE.md](docs/INTAKE.md) | 上传 / 识图 / 属性 |
| [docs/PRODUCT_DETAIL.md](docs/PRODUCT_DETAIL.md) | 详情、走势、关注 |
| [docs/DATA_SHOPIFY.md](docs/DATA_SHOPIFY.md) | 商品库、Shopify 导入（catalog-tools） |
| [docs/PERFORMANCE_TIMING.md](docs/PERFORMANCE_TIMING.md) | 接口耗时 `[TIMING]` |
| [rec/BACKUP.md](rec/BACKUP.md) | 根目录 `rec/` 备份说明（非运行时） |

---


## 程序瓶颈
### 视图模型API调用时间长，需要15~30秒左右
### 首次加载向量数据库时间久，再次使用时就不会了

---

## 开源协议

本项目采用 [Apache License 2.0](LICENSE) 开源。
