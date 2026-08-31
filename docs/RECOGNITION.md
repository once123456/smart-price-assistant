# Recognition 图像预处理包（rembg 抠图）

> Intake 并行流水线见 [INTAKE_IMAGE_PIPELINE.md](./INTAKE_IMAGE_PIPELINE.md) · 识图总览见 [INTAKE.md](./INTAKE.md)

**物品识别**（品类、品牌等）由 [`intake/llm_rec`](../server/compare/intake/llm_rec/) 豆包 Vision 完成。本包位于 [`server/compare/intake/recognition/`](../server/compare/intake/recognition/)，只做 **rembg 抠出商品图**，可选 OpenCV 去噪。

## 与 Django Intake 的连接

```mermaid
flowchart TB
  subgraph api [HTTP]
    upload["POST /upload"]
    rec["POST /recognize"]
    mobile["POST /mobile/recognition-flow"]
  end
  subgraph intake [compare/intake]
    staging[staging.py]
    recEntry[recognize.py]
    orch["pipeline.py 并行编排"]
    llm[llm_rec 豆包识物]
    pkg[recognition rembg]
  end
  upload --> staging
  rec --> recEntry
  mobile --> recEntry
  recEntry --> orch
  orch --> llm
  orch --> pkg
  orch --> DB[(RecognitionTask.image)]
```

| 模块 | 路径 | 职责 |
|------|------|------|
| 并行编排 | [`compare/intake/pipeline.py`](../server/compare/intake/pipeline.py) | 豆包识图 + `prepare_subject` 并行 |
| 图像抠图 | [`compare/intake/recognition/pipeline.py`](../server/compare/intake/recognition/pipeline.py) | rembg → 可选去噪 |
| 环境 | `INTAKE_SUBJECT_MODE` | `rembg`（默认）/ `none` |

命名注意：**`compare.intake.pipeline`** 是 Django 编排；**`compare.intake.recognition.pipeline`** 是 rembg 算法。

## 安装依赖与预置 u2net

**推荐**（`.venv` 内安装 rembg + 自动下载权重）：

```powershell
cd server
$env:INSTALL_RECOGNITION = "1"
.\scripts\install-deps.ps1
.\scripts\runserver.ps1
```

权重目标路径：

```text
server/compare/intake/recognition/weights/rembg/u2net.onnx
```

仅手动补权重时（须使用与 runserver 相同的 Python）：

```powershell
.\.venv\Scripts\python.exe scripts\sync_recognition_weights.py --download-rembg
```

勿对全局 Python `pip install` 后对 `.venv` 启动 Django。

运行时 `U2NET_HOME` 指向 `weights/rembg`，`MODEL_CHECKSUM_DISABLED=1`。

## 处理模式

| 模式 | 行为 |
|------|------|
| `rembg`（默认） | rembg 抠图 + 去噪（`INTAKE_ENABLE_DENOISE=true` 时） |
| `none` | 原图，不加载 rembg 权重 |

旧环境变量 `INTAKE_SUBJECT_MODE=yolo` 会当作 `rembg`。

## Python API

```python
from compare.intake.recognition import prepare_subject, preload_rembg
from compare.intake.recognition.config import get_subject_mode, get_enable_denoise

preload_rembg()  # 可选预热
mode = get_subject_mode()
processed, used_mode, _ = prepare_subject(pil_image, mode, enable_denoise=True)
```

缺 `u2net.onnx` 时 `FileNotFoundError`。

## CLI

```bash
cd server
python -m compare.intake.recognition input.jpg -o output.jpg
python -m compare.intake.recognition input.jpg -o out.jpg --subject none
python -m compare.intake.recognition input.jpg -o out.jpg --no-denoise
```

## 与向量召回

召回读 `RecognitionTask.image`（抠图后的处理图），见 [RECALL_VECTOR.md](./RECALL_VECTOR.md)。
