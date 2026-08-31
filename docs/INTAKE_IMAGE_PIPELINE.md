# Intake 图片流水线（延迟落盘 + 并行处理）

> 模块总览见 [INTAKE.md](./INTAKE.md) · 向量召回读图见 [RECALL_VECTOR.md](./RECALL_VECTOR.md)

## 概述

上传与识图拆为两步 API，但 **upload 不再写入 `RecognitionTask.image`**。原图字节暂存于 `media/tasks_staging/`，在 **recognize** 阶段：

1. 从 staging 读取原图（内存字节，只读一次）
2. **并行**：豆包视觉识图 → JSON 属性；`intake/recognition` rembg 抠图（可选去噪）
3. 将 **处理后的 JPEG** 写入 `media/tasks/{taskId}.jpg`
4. 删除 staging；`_persist_recognition` 写入 `attributes` / `query_item_json`（逻辑未变）

下游 recall 通过 `task_id` 读取 `task.image.path`，得到的是抠图/裁剪后的图，召回更准确。

## 时序

```mermaid
sequenceDiagram
    participant Client
    participant Upload
    participant Staging
    participant Recognize
    participant Doubao
    participant Subject
    participant DB

    Client->>Upload: POST /upload
    Upload->>DB: task_id, image=null
    Upload->>Staging: raw bytes
    Client->>Recognize: POST /recognize
    Recognize->>Staging: load_staged
    par Vision
        Recognize->>Doubao: chat_vision_recognize_bytes
    and Subject
        Recognize->>Subject: prepare_subject
    end
    Recognize->>DB: task.image = processed JPEG
    Recognize->>Staging: clear_staged
    Recognize->>DB: attributes, query_item_json
```

## 代码位置

| 职责 | 文件 |
|------|------|
| 暂存原图 | [`server/compare/intake/staging.py`](../server/compare/intake/staging.py) |
| upload 仅建任务 + stash | [`server/compare/intake/upload.py`](../server/compare/intake/upload.py) |
| 并行流水线 | [`server/compare/intake/pipeline.py`](../server/compare/intake/pipeline.py) |
| recognize 入口 | [`server/compare/intake/recognize.py`](../server/compare/intake/recognize.py) |
| 豆包内存图 API | [`server/compare/intake/llm_rec/client.py`](../server/compare/intake/llm_rec/client.py) |
| rembg 抠图 | [`server/compare/intake/recognition/`](../server/compare/intake/recognition/) |

## 路径与目录

| 路径 | 说明 |
|------|------|
| `{MEDIA_ROOT}/tasks_staging/{task_id}.jpg` | upload 后原图暂存（扩展名随上传） |
| `{MEDIA_ROOT}/tasks/{task_id}.jpg` | recognize 后处理图（统一 JPEG） |
| `server/compare/intake/recognition/weights/rembg/u2net.onnx` | rembg 模型（自行下载或 `sync_recognition_weights.py`） |

`MEDIA_ROOT` 默认为 `server/media`（见 `smart_price/settings.py`）。

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `INTAKE_SUBJECT_MODE` | `rembg` | 主体处理：`rembg` / `none` |
| `INTAKE_ENABLE_DENOISE` | `true` | rembg 后 OpenCV 去噪 |
| `USE_REAL_VISION` | — | 须为 `true` 且配置豆包密钥（见 INTAKE.md） |
| `DOUBAO_API_KEY` / `DOUBAO_VISION_MODEL` | — | `intake/llm_rec/.env` |


## 部署权重

在 `server/` 目录执行：

```bash
python scripts/sync_recognition_weights.py
python scripts/sync_recognition_weights.py --download-rembg   # 可选，下载 u2net.onnx
```

目标路径：

```text
server/compare/intake/recognition/weights/rembg/u2net.onnx
```

依赖：`INSTALL_RECOGNITION=1 .\scripts\install-deps.ps1`（见 [RECOGNITION.md](./RECOGNITION.md)）。

无 `u2net.onnx` 且 `INTAKE_SUBJECT_MODE=rembg` 时 recognize 会失败；仅抠图联调可设 `INTAKE_SUBJECT_MODE=none` 跳过 rembg。

## 失败与清理

- recognize 任一路失败：`status=failed`，并 `clear_staged(task_id)`。
- 仅 upload、未 recognize：staging 文件残留；可定期清理 `tasks_staging/` 下过期文件（当前无自动 cron）。

## 测试

```powershell
cd server
python manage.py runserver 0.0.0.0:8000
```

1. `POST /api/v1/upload`（multipart `image`）→ 得到 `taskId`
2. DB：`RecognitionTask.image` 为空；`media/tasks_staging/{taskId}.jpg` 存在
3. `POST /api/v1/recognize` body `{"taskId":"..."}`
4. DB：`status=ready`，`image` 非空；staging 已删；`query_item_json.image` 为 `/media/tasks/...`
5. 日志含 `[TIMING]` 的 `doubao_vision` 与 `subject_preprocess`

Mobile：`POST /api/v1/mobile/recognition-flow` 使用同一 `recognize()` 路径，行为一致。

## 性能说明

识图阶段耗时近似 **`max(豆包 API, 主体处理)` + 处理图落盘**，而非串行相加。豆包仍使用 **原图字节**（与 staging 一致），主体处理与识图互不阻塞。
