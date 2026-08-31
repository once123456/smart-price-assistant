"""删除 compare_jdgoods 主表（商品数据已统一由 ProductSPU/ProductSKU 提供）。"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0014_drop_shopify_image_tables'),
    ]

    operations = [
        migrations.DeleteModel(
            name='JDGoods',
        ),
        migrations.RunSQL(
            sql='DROP TABLE IF EXISTS compare_jdgoods1;',
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
