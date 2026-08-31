# SPU 商品图 Cloudinary 上传（工作记录）

> 更新日期：2026-06-07  
> 状态：**已完成**（39,673 / 39,673，数据库 URL 已全部回填）

## 1. 今日目标

将 Shopify 商品目录中的 SPU 主图从本地 Arrow 数据（`APP/DATA/{split}`）上传到 Cloudinary，并把返回的 **真实 CDN URL** 写入数据库 `compare_productspu` 表的 `image_url` / `image_urls` 字段。

- **只处理 SPU 主图**，不涉及 SKU（`compare_productsku` 无图片字段）
- 图片与商品通过 `spu_id = {split}_{row_index}` 一一对应（如 `train_0`、`test_1068`）

## 2. 架构与数据流

```mermaid
flowchart LR
  subgraph source [本地数据源]
    Arrow["APP/DATA/train|test/*.arrow\nproduct_image"]
  end
  subgraph shopify [catalog-tools/shopify]
    Extract["image_extract.py\niter_arrow_images"]
    Upload["cloudinary_upload.py\nupload_spu_image"]
  end
  subgraph db [SQLite]
    SPU["compare_productspu\nimage_url / image_urls"]
  end
  subgraph cdn [Cloudinary]
    CDN["spu-catalog/{spu_id}"]
  end
  Arrow --> Extract --> Upload --> CDN
  Upload -->|"UPDATE"| SPU
```

### 与旧 jdgoods 路径的区别（已废弃）

| 路径 | 图片存储 | `image_url` 形式 | 状态 |
|------|----------|------------------|------|
| 旧 `jdgoods` | BLOB 侧表 + `/api/v1/catalog-image/` | `/api/v1/catalog-image/{jd_id}/` | 已删除（migration 0014/0015） |
| 当前 **SPU** | Cloudinary CDN | `https://res.cloudinary.com/.../spu-catalog/{spu_id}.jpg` | 主路径 |

召回层 [`compare/recall/mapper.py`](../server/compare/recall/mapper.py) 的 `resolve_spu_images()` 直接读取 `ProductSPU.image_url` / `image_urls`，上传完成后前端/API 即展示 CDN 图。

## 3. 涉及文件

| 文件 | 作用 |
|------|------|
| [`catalog-tools/catalog_tools/shopify/cloudinary_upload.py`](../catalog-tools/catalog_tools/shopify/cloudinary_upload.py) | Cloudinary 配置、上传、**失败时 JPEG 压缩重试** |
| [`catalog-tools/catalog_tools/shopify/image_extract.py`](../catalog-tools/catalog_tools/shopify/image_extract.py) | 从 Arrow 按行序提取 `product_image` → JPEG bytes |
| [`catalog-tools/catalog_tools/management/commands/upload_spu_images_cloudinary.py`](../catalog-tools/catalog_tools/management/commands/upload_spu_images_cloudinary.py) | 批量上传管理命令 |
| [`catalog-tools/catalog_tools/management/commands/import_shopify_catalogue.py`](../catalog-tools/catalog_tools/management/commands/import_shopify_catalogue.py) | SPU/SKU 元数据导入（`--target spu-sku`，导入时 `image_url` 留空） |
| [`catalog-tools/.env`](../catalog-tools/.env) | Cloudinary 密钥（已 gitignore，由 catalog_tools env_loader 加载） |
| [`catalog-tools/requirements.txt`](../catalog-tools/requirements.txt) | `cloudinary`、`Pillow`、`pyarrow`、`datasets` |

## 4. 数据库字段

表名：`compare_productspu`（模型 `ProductSPU`）

| 列名 | 说明 |
|------|------|
| `spu_id` | 外部 ID，唯一，如 `train_0` |
| `image_url` | 主图 URL（Cloudinary `secure_url`） |
| `image_urls` | 图集 URL 列表（当前单图场景写 `[image_url]`） |

上传命令每成功一条即执行：

```python
ProductSPU.objects.filter(pk=spu.pk).update(
    image_url=url,
    image_urls=[url],
)
```

## 5. 今日完成事项

### 5.1 环境与预检

- 安装 `catalog-tools/requirements.txt`（cloudinary、Pillow、pyarrow）
- 确认 Cloudinary 配置可读（`catalog-tools/.env` → Django settings）
- 确认本地 Arrow 与 SPU 数量对齐：**39,673** 条（train 31,932 + test 7,741）

### 5.2 批量上传（可断点续传）

使用管理命令分批上传，支持多次暂停/恢复：

```powershell
cd catalog-tools
..\server\.venv\Scripts\python.exe manage.py upload_spu_images_cloudinary --split all --skip-existing --delay-ms 50
```

| 参数 | 说明 |
|------|------|
| `--split all` | 处理 train + test |
| `--skip-existing` | 已是 Cloudinary URL 的 SPU 跳过（断点续传关键） |
| `--delay-ms 50` | 每张间隔 50ms，降低限流风险 |
| `--dry-run` | 只统计不上传 |
| `--limit N` | 每个 split 最多 N 条（试点用） |

### 5.3 代码改动

1. **`import_shopify_catalogue.py`**：`spu-sku` 导入时若 `spu_id` 已存在则跳过，支持补导而不 `--clear`
2. **`cloudinary_upload.py`**：上传失败（如超过 Cloudinary 免费版 **10MB** 单文件上限）时自动压缩 JPEG（降 quality + 缩小尺寸）后重试  
   - 实测：`test_1068` 原图 12.8MB → 压缩 7.9MB → 上传成功

### 5.4 进度记录

| 日期 | 已写入 Cloudinary URL | 仍为空 | 完成率 |
|------|----------------------|--------|--------|
| 2026-06-06 末 | 38,652 | 1,021 | ≈ 97.4% |
| 2026-06-07 续传前 | 39,209 | 464 | ≈ 98.8% |
| **2026-06-07 完成** | **39,673** | **0** | **100%** |

> 上传过程中 URL **已实时写入** `compare_productspu`；并非等全部传完才一次性入库。

## 6. 收尾与验收（已完成）

### 6.1 续传剩余图片（2026-06-07）

```powershell
cd catalog-tools
..\server\.venv\Scripts\python.exe manage.py upload_spu_images_cloudinary --split all --skip-existing --delay-ms 50
```

结果：计划上传 **464**，成功 **464**，失败 **0**，耗时约 **6 分钟**。

### 6.2 验收 SQL / shell

```powershell
python manage.py shell -c "
from compare.models import ProductSPU
t = ProductSPU.objects.count()
ok = ProductSPU.objects.filter(image_url__contains='res.cloudinary.com').count()
empty = ProductSPU.objects.filter(image_url='').count()
print(f'Cloudinary: {ok}/{t}, empty: {empty}')
for sid in ('train_0', 'test_0'):
    u = ProductSPU.objects.filter(spu_id=sid).values_list('image_url', flat=True).first()
    print(sid, u or '(empty)')
"
```

**验收结果（2026-06-07）：**

- `Cloudinary: 39673/39673, empty: 0, mismatch: 0` — 全部通过
- `train_0` / `test_0` / `test_1068` URL 均含 `res.cloudinary.com/.../spu-catalog/`
- `image_urls` 与 `image_url` 一致（单图场景写 `[image_url]`）

### 6.3 业务验证

- 启动 `runserver`，走召回/列表 API，确认商品卡片展示 CDN 图而非空图或本地 BLOB 路径
- SKU 表无需改动

### 6.4 若仍有失败

- 查看命令 stderr 中的 `上传失败 {spu_id}: ...`
- 对失败条目重跑同一命令（`--skip-existing` 会跳过已成功项）
- 超大图已内置压缩重试；若仍失败，检查 Cloudinary 配额或网络

## 7. 完整流程（新环境参考）

商品数据统一使用 SPU 架构（旧 jdgoods 表已删除，见 migration 0015）。推荐导入流程：

```powershell
cd catalog-tools
pip install -r requirements.txt

# 1. 导入 SPU/SKU 元数据（图片 URL 留空）
..\server\.venv\Scripts\python.exe manage.py import_shopify_catalogue --target spu-sku --split train --limit 0
..\server\.venv\Scripts\python.exe manage.py import_shopify_catalogue --target spu-sku --split test --limit 0

# 2. 上传 Cloudinary 并写回 image_url
..\server\.venv\Scripts\python.exe manage.py upload_spu_images_cloudinary --split all --skip-existing --delay-ms 50
```

**前置条件：**

- 本地目录 `APP/DATA/{train,test}` 含 Arrow 分片（gitignore，需本机或拷贝）
- 本地目录 `data3/{train,test}` 含中文 Arrow（导入 `_ch` 字段用）
- `catalog-tools/.env` 配置 `CLOUDINARY_CLOUD_NAME` / `API_KEY` / `API_SECRET` / `CLOUDINARY_FOLDER`

## 8. 风险与注意事项

- **Cloudinary 免费版**：单文件 ≤ 10MB；今日已加压缩重试
- **密钥安全**：`.env` 勿提交 Git（已在 `.gitignore`）
- **耗时**：全量约 4 万张，首次完整上传约 3–6 小时，可多次暂停续传
- **SKU 无关**：每个 SPU 下 10 条合成 SKU 不包含图片字段
