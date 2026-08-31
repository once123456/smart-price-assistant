"""删除 compare_jdgoods_embedding 侧表（召回已改用 gallery.npy / FAISS，不再依赖 DB embedding）。"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0008_productspu_productsku'),
    ]

    operations = [
        migrations.RunSQL(
            sql='DROP TABLE IF EXISTS compare_jdgoods_embedding;',
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
