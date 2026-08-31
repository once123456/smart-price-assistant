# Generated manually for SPU/SKU split

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0007_jdgoods_ch_fields'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProductSPU',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('spu_id', models.CharField(db_index=True, max_length=100, unique=True, verbose_name='SPU外部ID')),
                ('title', models.CharField(blank=True, default='', max_length=1000, verbose_name='商品名称')),
                ('description', models.TextField(blank=True, default='', verbose_name='商品描述')),
                ('category_l1', models.CharField(blank=True, default='', max_length=128, verbose_name='一级类目')),
                ('category_l2', models.CharField(blank=True, default='', max_length=128, verbose_name='二级类目')),
                ('category_l3', models.CharField(blank=True, default='', max_length=500, verbose_name='三级类目')),
                ('brand', models.CharField(blank=True, default='', max_length=200, verbose_name='品牌')),
                ('is_secondhand', models.BooleanField(default=False, verbose_name='是否二手')),
                ('image_url', models.CharField(blank=True, default='', max_length=1000, verbose_name='主图URL')),
                ('image_urls', models.JSONField(blank=True, default=list, verbose_name='图集URL')),
                ('title_ch', models.CharField(blank=True, default='', max_length=1000, verbose_name='商品名称(中文)')),
                ('description_ch', models.TextField(blank=True, default='', verbose_name='商品描述(中文)')),
                ('category_l1_ch', models.CharField(blank=True, default='', max_length=128, verbose_name='一级类目(中文)')),
                ('category_l2_ch', models.CharField(blank=True, default='', max_length=128, verbose_name='二级类目(中文)')),
                ('category_l3_ch', models.CharField(blank=True, default='', max_length=500, verbose_name='三级类目(中文)')),
            ],
            options={
                'verbose_name': '商品SPU',
                'verbose_name_plural': '商品SPU',
                'ordering': ['-id'],
            },
        ),
        migrations.CreateModel(
            name='ProductSKU',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('shop_name', models.CharField(blank=True, default='', max_length=100, verbose_name='店铺名称')),
                ('price', models.FloatField(default=0.0, verbose_name='价格')),
                ('original_price', models.FloatField(blank=True, null=True, verbose_name='原价')),
                ('history_low_price', models.FloatField(blank=True, null=True, verbose_name='历史最低价')),
                ('comment_count', models.IntegerField(default=0, verbose_name='所有评论')),
                ('good_comment_count', models.IntegerField(default=0, verbose_name='好评')),
                ('general_comment_count', models.IntegerField(default=0, verbose_name='中评')),
                ('poor_comment_count', models.IntegerField(default=0, verbose_name='差评')),
                ('goods_url', models.CharField(blank=True, default='', max_length=1000, verbose_name='商品链接')),
                ('platform', models.CharField(blank=True, default='shopify', max_length=32, verbose_name='平台')),
                ('is_synthetic', models.BooleanField(default=False, verbose_name='是否合成报价')),
                ('spu', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='skus', to='compare.productspu', verbose_name='所属SPU')),
            ],
            options={
                'verbose_name': '商品SKU',
                'verbose_name_plural': '商品SKU',
                'ordering': ['price', 'id'],
            },
        ),
    ]
