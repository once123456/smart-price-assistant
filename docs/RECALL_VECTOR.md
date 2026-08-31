# 向量召回（data3 + RecallService）

> 快速启动 [GETTING_STARTED.md](./GETTING_STARTED.md) · 层编排 [RECALL_LAYER.md](./RECALL_LAYER.md) · 模型包 [RECALL_MODEL.md](./RECALL_MODEL.md) · 商品数据 [DATA_SHOPIFY.md](./DATA_SHOPIFY.md)

## 概述

- **推理包**：[`server/compare/recall/recall/`](../server/compare/recall/recall/)（`RecallService`、checkpoint、Gallery）
- **接入层**：[`compare/recall/engine.py`](../server/compare/recall/engine.py) → `recall_queryset_for_task`
- **DB 侧表**：向量召回读 `gallery.npy`（FAISS），**不再**写 `compare_jdgoods_embedding`

Gallery `sku_id` 与导入 `jd_id` 对齐：`train_0`、`test_0`（`--jd-id-format data3`）。

召回层**仅向量路径**（已移除规则 SQL 召回）；`ENABLE_VECTOR_RECALL` 已废弃，有产物即启用。

## 产物准备

默认产物目录（相对仓库）：

```text
server/compare/recall/recall/artifacts/data3_template/
  checkpoint_best_val.pt    # 模型权重
  manifest.json
  index/
    gallery.npy             # 全库 Item embedding（召回检索用，不依赖 DB 侧表）
    sku_ids.json
    categories.json
```

本机示例：`D:\智能识物app助手\APP\server\compare\recall\recall\artifacts\data3_template`（权重在根目录，embedding 在 `index\`）。未设置 `RECALL_ARTIFACTS_DIR` 时即使用该路径。

若目录已齐全，无需再拷入；缺文件时从训练输出拷贝：

源路径（structure 仓库）：

```text
outputs/formal_run_data3_template/checkpoint_best_val.pt
  -> artifacts/data3_template/checkpoint_best_val.pt

outputs/formal_run_data3_template/index_best_val/*
  -> artifacts/data3_template/index/
```

`checkpoint` 与 `index` 须为同一次 `formal_run_data3_template` 训练且 `text_mode=template`。

### OpenCLIP 骨干（与 checkpoint 同目录，推荐预下载）

首次加载若缺少 `open_clip_model.safetensors`，会从 HuggingFace 在线下载约 814MB，易导致 `POST /products` 长时间阻塞。

与 `checkpoint_best_val.pt` **放在同一目录** `artifacts/data3_template/`：

```text
open_clip_model.safetensors   # 约 814MB，SigLIP webli 预训练
```

一次性下载（需网络，`INSTALL_RECALL=1` 已装依赖时）：

```powershell
cd server
.\scripts\download_recall_backbone.ps1
# 或: .\.venv\Scripts\python.exe manage.py download_recall_backbone
```

存在该文件后，RecallService 直接读本地路径，不再在请求时下载。

安装依赖（含 `transformers`，SigLIP 文本分词器必需；缺则 `POST /products` 500）：

```powershell
cd server
$env:INSTALL_RECALL = "1"
.\scripts\install-deps.ps1
# 或仅补装：.\.venv\Scripts\pip.exe install transformers safetensors
```

## 环境变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `RECALL_TOP_K` | `200` | Gallery 检索 Top-K（再与 DB 求交，上限 200） |
| `RECALL_ARTIFACTS_DIR` | — | 覆盖 artifacts 目录 |
| `RECALL_PACKAGE_ROOT` | — | 覆盖 recall 包根目录 |

## 试点（100 条）

**先启动** `.\scripts\runserver.ps1`，再：

```powershell
cd catalog-tools
.\scripts\import_data3_pilot.ps1
```

或手动：

```powershell
cd catalog-tools
$py = "..\server\.venv\Scripts\python.exe"
& $py manage.py migrate
& $py manage.py import_shopify_catalogue `
  --target spu-sku `
  --clear --limit 100 --split train `
  --cache-dir "..\data3"
```

`--clear` 会删除全部 ProductSPU/SKU 数据。

向量索引（仍在 server）：

```powershell
cd server
.\.venv\Scripts\python.exe manage.py build_recall_ann_index
```

重启 server 后联调：

```powershell
.\scripts\test_recall.ps1
```

验收：`ProductSPU.spu_id` 为 `train_0`…`train_99`；`POST /products` 的 `_meta.recallBackend` 为 `vector`。

## 全量覆盖

```powershell
cd catalog-tools
$py = "..\server\.venv\Scripts\python.exe"
& $py manage.py import_shopify_catalogue --target spu-sku --clear --limit 0 --split train --cache-dir "..\data3"
& $py manage.py import_shopify_catalogue --target spu-sku --limit 0 --split test --cache-dir "..\data3"
cd ..\server
.\.venv\Scripts\python.exe manage.py build_recall_ann_index
```

全库 Gallery 检索后 **仅保留 DB 已入库的 jd_id**。

## 故障排查

| 现象 | 处理 |
|------|------|
| `recall_artifacts_ready: false` | 补齐 checkpoint 与 gallery.npy |
| `recallBackend: unavailable` | 安装 `requirements-recall.txt`、检查产物路径 |
| 向量召回结果为空 | `jd_id` 与 `sku_ids.json` 是否一致 |
| 改库后列表不变 | 重启 server 或清列表缓存；导入 `--clear` |
