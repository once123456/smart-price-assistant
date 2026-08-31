## Intake 模块完成情况评估（豆包识图版）

本文档描述当前 `server/compare/intake/` 的实现状态、端到端处理流程、数据契约、配置方式与测试方法。识图调用 **豆包视觉 API**；**upload 延迟落盘**，recognize 阶段 **并行** 豆包识图与 rembg 抠图，仅将处理图写入 `task.image`。详见 [INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md)。

### 1. 模块边界与目录结构

- **模块位置**：`server/compare/intake/`
- **职责**：
  - `upload`：创建任务并将原图暂存至 `media/tasks_staging/`（不写 `task.image`）
  - `recognize`：并行豆包识图 + `intake/recognition` 主体处理，处理图落盘并持久化 attributes
  - `attributes`：接收属性修正并刷新 search_key/query_item_json
- **豆包识图**：`server/compare/intake/llm_rec/`（独立于 `server/compare/llm/`）
- **主体处理**：`server/compare/intake/recognition/`（rembg 抠图 + 可选去噪）
- **并行流水线**：`server/compare/intake/pipeline.py`、`staging.py`

### 2. 外部 API（旧接口保留）

路由挂载：`/api/v1/` 下包含 intake 的三个旧接口（见 `server/compare/api/v1/urls.py`）。

- **POST** `/api/v1/upload`（multipart）
  - 入参：`image`（文件字段）
  - 出参：`{ "taskId": "..." }`

- **POST** `/api/v1/recognize`（JSON）
  - 入参：`{ "taskId": "...", "imageUrl": "" }`
  - 出参：`RecognizeResult`（面向客户端）

- **PATCH** `/api/v1/attributes`（JSON）
  - 入参：`{ "taskId": "...", "brand": "...", ... }`
  - 出参：`RecognizeResult`

接口实现见：
- `server/compare/intake/views.py`
- `server/compare/intake/urls.py`

### 3. 端到端处理流程（服务端）

#### 3.1 Upload → 暂存（不落 task.image）

1. `POST /upload` 上传图片
2. `create_task_from_upload()` 创建 `RecognitionTask(task_id=uuid)`，`image` 为空
3. `stash_upload()` 将原图写入 `media/tasks_staging/{task_id}.*`

数据落库模型见：`server/compare/models.py` 中 `RecognitionTask`。

#### 3.2 Recognize（并行识图 + 主体处理）→ 落盘 + attributes

识别入口：`server/compare/intake/recognize.py::recognize()`

流程：

1. 读取 `RecognitionTask`，`status = recognizing`
2. `load_staged(task_id)` 读取暂存原图字节
3. `run_parallel_recognition()`（`pipeline.py`，`ThreadPoolExecutor`）：
   - **并行 A**：`chat_vision_recognize_bytes()` → `normalize_recognition_attrs()`（豆包，用原图字节）
   - **并行 B**：`prepare_subject()`（`INTAKE_SUBJECT_MODE`，默认 rembg）
4. `save_processed_image()`：处理图以 JPEG 写入 `task.image`（`media/tasks/`）
5. `clear_staged(task_id)`
6. 将模型 JSON 归一化（已在 pipeline 内完成）后 `_persist_recognition()` 写入：
   - `task.attributes`
   - `task.search_key`（由 `build_search_key` 拼接）
   - `task.query_item_json`（统一由 `server/compare/orchestration/query_item.py::build_query_item` 构建）
   - `task.status = ready`
8. 返回对客户端的 `RecognizeResult`（由 `attrs_to_client_recognize` 映射）

#### 3.3 Attributes（属性修正）→ 同步持久化

入口：`server/compare/intake/recognize.py::update_attributes()`

1. 将客户端字段合并到 `attributes`：`server/compare/intake/mapper.py::merge_client_into_attrs()`
2. 走同一 `_persist_recognition()`：刷新 `search_key/query_item_json/status`

### 4. 数据契约与字段对齐

#### 4.1 DB：RecognitionTask

关键字段（见 `server/compare/models.py`）：

- `image`：recognize 后的**处理图**（`server/media/tasks/`；upload 后为空直至 recognize 完成）
- `attributes`：识别属性（JSON）
- `search_key`：召回/展示用关键词
- `query_item_json`：标准化 QueryItem（recall/排序等下游使用）
- `status`：uploaded / recognizing / ready / failed

#### 4.2 attributes（内部）

豆包识图要求必须输出的字段（Prompt 强约束）：

- `categoryL1` / `categoryL2` / `categoryL3`
- `confidence`

可选字段：

- `brand`, `model`, `color`, `storage`, `spec`, `material`, `scene`

归一化逻辑：`server/compare/intake/mapper.py::normalize_recognition_attrs()`。

兼容字段：

- `category = categoryL2`（recall 层仍按 `categoryL2/category` 召回，不改 recall）

#### 4.3 query_item_json（统一构建，避免 mobile 覆盖）

构建函数：`server/compare/orchestration/query_item.py::build_query_item(task)`

当前 shape（增强后）：

- `title`
- `category`（= categoryL2）
- `categoryL1`, `categoryL2`, `categoryL3`
- `brand`
- `itemPvs`（attributes 除 confidence 外的非空键）
- `skuPvs`（color/storage/spec）
- `image`（保持原逻辑：`task.image.url` 相对路径，如 `/media/tasks/...`）

说明：此前 mobile 编排会调用 `sync_query_item()` 重新生成 `query_item_json`，会覆盖 intake 写入。现在由于 `build_query_item` 已统一增强，覆盖不会丢字段。

### 5. 配置与环境变量（集中到 server/.env）

统一加载入口：`server/compare/env_loader.py::load_all_env_files()`

加载顺序：

1. `server/.env`（通用配置，不覆盖系统已有 env）
2. `server/compare/llm/.env`（DeepSeek 等 LLM 密钥，覆盖）
3. `server/compare/intake/llm_rec/.env`（豆包视觉密钥，覆盖）

#### 5.1 server/.env（通用项）

建议包含：

- `USE_REAL_VISION=true`（启用视觉识图 Provider）
- `PUBLIC_MEDIA_BASE_URL=...`（通用对外 base；当前 query_item_json.image 仍为相对路径，主要用于未来扩展/工具链）
- 以及 compare 其它通用开关（个性化/HTTP ranker 等）

模板：`server/.env.example`

#### 5.2 豆包视觉：compare/intake/llm_rec/.env（仅模型 API）

必须包含：

- `DOUBAO_API_KEY`
- `DOUBAO_VISION_MODEL`

可选：

- `DOUBAO_BASE_URL`（默认 `https://ark.cn-beijing.volces.com/api/v3`）
- `DOUBAO_TIMEOUT`

模板：`server/compare/intake/llm_rec/.env.example`

#### 5.3 主体处理（intake/recognition）

- `INTAKE_SUBJECT_MODE`：`rembg` | `none`（默认 `rembg`；旧值 `yolo` 视为 `rembg`）
- `INTAKE_ENABLE_DENOISE`：`true` | `false`（rembg 后是否 OpenCV 去噪，默认 `true`）
- rembg 权重：`server/compare/intake/recognition/weights/rembg/u2net.onnx`
- 依赖安装：`INSTALL_RECOGNITION=1 .\scripts\install-deps.ps1`（见 [RECOGNITION.md](./RECOGNITION.md)）
- 权重同步：`python scripts/sync_recognition_weights.py`（在 `server/` 下）

详见 [INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md)、[RECOGNITION.md](./RECOGNITION.md)。

### 6. 测试建议（不依赖客户端）

#### 6.1 通过 HTTP 验证豆包识图链路

1. 启动 server：`python manage.py runserver 0.0.0.0:8000`
2. 上传图片：`POST /api/v1/upload`
3. DB：`image` 为空；`media/tasks_staging/` 存在对应文件
4. 识图：`POST /api/v1/recognize`（body 仅需 taskId）
5. DB 验证：
   - `RecognitionTask.status == ready`
   - `image` 非空（处理图）
   - staging 文件已删除
   - `attributes` 包含 `categoryL1/L2/L3` 与 `confidence`
   - `query_item_json` 包含 `categoryL1/L2/L3` 且 `image` 为相对 `/media/...`

#### 6.2 Mobile 路径回归（验证不再覆盖）

1. `POST /api/v1/upload`
2. `POST /api/v1/mobile/recognition-flow`
3. DB 检查 `query_item_json` 仍包含 `categoryL1/L2/L3`

### 7. 完成度评估（当前状态）

- **已完成**：
  - upload 延迟落盘 + staging；recognize 并行豆包识图与主体处理（[INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md)）
  - 识图改为豆包视觉 API（Ark Chat Completions，多模态 image_url data URL）
  - Prompt 强制输出三级类目 + confidence，并约定输出为纯 JSON
  - attributes 归一化（三级类目、confidence clamp、category/categoryL2 兼容）
  - mock 数据已删除（不再回退 stub）
  - `query_item_json` 构建逻辑增强并统一，修复 mobile 覆盖问题
  - 环境变量加载集中（server/.env 通用；各模型目录仅放 key/endpoint）

- **已知限制/注意事项**：
  - 仅 upload 未 recognize 时，`tasks_staging/` 会残留文件，需定期清理或补调 recognize。
  - `compare.intake.__init__` 会导入 Django 相关模块，因此在独立脚本中 import `compare.intake.*` 前需初始化 Django settings。
  - Windows PowerShell 可能因 ExecutionPolicy 禁止 `.ps1` 脚本执行；可用 `-ExecutionPolicy Bypass` 运行脚本。
  - 控制台打印中文可能遇到编码问题（cp1252/cp936 环境差异）；不影响服务功能。

