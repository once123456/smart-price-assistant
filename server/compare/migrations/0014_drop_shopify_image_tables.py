"""删除 Shopify 图片 BLOB 侧表（商品图已改用 ProductSPU Cloudinary URL，不再依赖 catalog-image API）。"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0013_purchase_plan_cache_device'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            DROP TABLE IF EXISTS compare_jdgoods_shopify_image_legacy_jdgoods;
            DROP TABLE IF EXISTS compare_jdgoods_shopify_image;
            DROP TABLE IF EXISTS compare_jdgoods_shopify_meta;
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
