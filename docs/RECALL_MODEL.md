# 向量召回模型包（RecallService）

非对称双塔（Query / Item），默认 **data3 + template** 权重。代码位于 [`server/compare/recall/recall/`](../server/compare/recall/recall/)。

## 作用

- 输入：用户实拍图 + VLM 结构化字段（title、brand、category、description 等）
- 输出：全库 Top-K `sku_id` 及余弦相似度
- 不包含：训练、批量评测、demo

## 目录结构

```text
compare/recall/recall/
├── requirements.txt
├── recall/                 # Python 包（import recall.infer）
│   ├── infer.py            # RecallService
│   ├── model.py
│   ├── text_template.py
│   ├── retrieval.py
│   └── ...
└── artifacts/data3_template/
    ├── checkpoint_best_val.pt
    └── index/gallery.npy, sku_ids.json, categories.json
```

## 依赖安装

```powershell
cd server
$env:INSTALL_RECALL = "1"
.\scripts\install-deps.ps1
```

推荐将 `open_clip_model.safetensors` 与 `checkpoint_best_val.pt` 放在同一 `artifacts/data3_template/` 目录（`manage.py download_recall_backbone`）。未放置时首次运行会从网络拉取 SigLIP（`webli`）。

## VLM 文本模板

与训练一致（`recall.text_template.format_product_text`）：

```text
[CAT] {category}
[BRAND] {brand}
[TITLE] {title}
[ATTR] {description}
[COND] secondhand={0|1|unknown}
```

Django 侧映射见 `compare/recall/engine.py` 中 `build_retrieve_kwargs`。

## 降级

- `vlm_status="timeout"` 或 `"fail"`：仅图检索（`image_only`）
- 可显式 `retrieve(..., image_only=True)`

## 与主系统边界

| 本包 | Django recall 层 + rerank |
|------|---------------------------|
| Top-K sku_id | Task 读入、ProductSPU 对齐、精排、比价 UI |

## 版本

`emb_version=data3_template_best_val`，`text_mode=template`，Gallery 约 39673 条（train+test）。

线上 Query 使用确定性预处理（Resize + CenterCrop），与离线随机增强评测分数可能略有差异。
