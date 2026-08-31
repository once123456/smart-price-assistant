from django.db import migrations, models


def backfill_myfollow_scope(apps, schema_editor):
    MyFollow = apps.get_model('compare', 'MyFollow')
    ProductSKU = apps.get_model('compare', 'ProductSKU')

    for row in MyFollow.objects.all():
        product_id = (row.product_id or '').strip()
        pk = None
        if product_id.lower().startswith('jd-'):
            try:
                pk = int(product_id[3:])
            except (TypeError, ValueError):
                pk = None

        spu_id = ''
        sku_id = 0
        scope = 'sku'

        if pk is not None:
            sku = ProductSKU.objects.select_related('spu').filter(pk=pk).first()
            if sku:
                spu = sku.spu
                spu_id = (getattr(spu, 'spu_id', '') if spu else '') or f'jd-{pk}'
                sku_id = pk
            else:
                spu_id = f'jd-{pk}'
                sku_id = pk
        else:
            spu_id = product_id or 'unknown'
            sku_id = 0

        row.spu_id = spu_id
        row.sku_id = sku_id
        row.scope = scope
        row.anchor_price = row.current_price_at_follow
        row.save(update_fields=['spu_id', 'sku_id', 'scope', 'anchor_price'])


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0009_drop_jdgoods_embedding_table'),
    ]

    operations = [
        migrations.AddField(
            model_name='myfollow',
            name='spu_id',
            field=models.CharField(db_index=True, default='', max_length=100, verbose_name='SPU ID'),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='sku_id',
            field=models.IntegerField(default=0, verbose_name='SKU主键'),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='scope',
            field=models.CharField(
                choices=[('spu', 'SPU级'), ('sku', 'SKU级'), ('shop', '店铺级')],
                default='spu',
                max_length=16,
                verbose_name='关注范围',
            ),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='shop_name',
            field=models.CharField(blank=True, default='', max_length=100, verbose_name='店铺名'),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='platform',
            field=models.CharField(blank=True, default='', max_length=32, verbose_name='平台'),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='title',
            field=models.CharField(blank=True, default='', max_length=500, verbose_name='标题快照'),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='anchor_price',
            field=models.FloatField(default=0, verbose_name='订阅锚定价格'),
        ),
        migrations.AlterField(
            model_name='myfollow',
            name='product_id',
            field=models.CharField(
                blank=True, db_index=True, default='', max_length=64, verbose_name='商品ID快照',
            ),
        ),
        migrations.RunPython(backfill_myfollow_scope, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='myfollow',
            name='jd_id',
        ),
        migrations.RemoveField(
            model_name='myfollow',
            name='current_price_at_follow',
        ),
        migrations.AlterUniqueTogether(
            name='myfollow',
            unique_together=set(),
        ),
        migrations.AddConstraint(
            model_name='myfollow',
            constraint=models.UniqueConstraint(
                fields=[
                    'device_id', 'spu_id', 'scope', 'sku_id', 'shop_name', 'platform',
                ],
                name='unique_follow_scope',
            ),
        ),
        migrations.AddIndex(
            model_name='myfollow',
            index=models.Index(
                fields=['device_id', 'is_active', '-created_at'],
                name='follow_dev_active_created',
            ),
        ),
        migrations.AddIndex(
            model_name='myfollow',
            index=models.Index(
                fields=['spu_id', 'scope', 'is_active'],
                name='follow_spu_scope_active',
            ),
        ),
    ]
