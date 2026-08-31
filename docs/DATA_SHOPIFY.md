# Shopify 商品数据源

## 数据集来源

- 上游：[Shopify/product-catalogue](https://huggingface.co/datasets/Shopify/product-catalogue)（Apache 2.0）
- **本地缓存**（勿提交 Git）：`server/data/shopify-catalogue/` 或项目根 **`data3/`**（训练正式数据）
- **业务库**（勿提交 Git）：`server/db.sqlite3`

项目**不再提供** `download_shopify_catalogue` 命令；导入命令只读取已存在的本地缓存，不会联网下载。

## 灌库工具位置

商品数据导入已从 `server/` 分离至 **[`catalog-tools/`](../catalog-tools/)**（离线批处理，不参与 HTTP 运行时）。

```powershell
cd catalog-tools
.\scripts\install-deps.ps1
..\server\.venv\Scripts\python.exe manage.py migrate
```

## 表结构

| 表名 | 说明 |
|------|------|
| `compare_productspu` / `compare_productsku` | 商品主表（SPU/SKU 架构，与 Gallery `spu_id` 对齐） |

`server/media/` 仅用于识物任务上传图。

## 图片访问

商品主图统一使用 `ProductSPU.image_url` / `image_urls` 中的 **Cloudinary CDN URL**（见 [SPU_CLOUDINARY_UPLOAD.md](./SPU_CLOUDINARY_UPLOAD.md)）。运行时不再提供 BLOB 代理 API。

## 新电脑部署

**推荐**：拷贝 `server/db.sqlite3` → `cd server` → `migrate` → `runserver`。

**重新导入**（需同时拷贝 `server/data/shopify-catalogue/`）：

```powershell
cd catalog-tools
pip install -r requirements.txt
..\server\.venv\Scripts\python.exe manage.py migrate
..\server\.venv\Scripts\python.exe manage.py import_shopify_catalogue --target spu-sku --limit 100
..\server\.venv\Scripts\python.exe manage.py upload_spu_images_cloudinary
```

**data3 向量试点（覆盖旧 100 条）**：见 [RECALL_VECTOR.md](./RECALL_VECTOR.md)，或 `catalog-tools/scripts/import_data3_pilot.ps1`。

## 管理命令（catalog-tools）

| 命令 | 作用 |
|------|------|
| `import_shopify_catalogue` | HF 缓存或 Arrow → ProductSPU/SKU |
| `upload_spu_images_cloudinary` | DATA arrow → Cloudinary → ProductSPU.image_url |
| `backfill_product_skus` | 补齐 ProductSKU |

## 字段映射（ProductSPU / ProductSKU）

| 字段 | 来源 |
|------|------|
| `spu_id` | `{split}_{row_index}`（如 `train_0`），与 Gallery / `sku_ids.json` 对齐 |
| `title` / `description` | `product_title` / `product_description` |
| `category_l1/l2/l3` | `ground_truth_category` 按 `>` 拆分，≥3 级合并为 l3 |
| `brand` / `is_secondhand` | `ground_truth_brand` / `ground_truth_is_secondhand` |
| `title_ch` / `description_ch` / `category_l*_ch` | data3 arrow 译文（可选） |
| SKU `price` / 评论 | 按 `spu_id` 确定性合成 |

- 列表与详情 API（`recall/mapper`）展示优先 `_ch`，无译文时回退英文；向量召回仍用英文字段 + `gallery.npy`。
