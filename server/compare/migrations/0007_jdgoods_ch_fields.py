from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0006_auto_20260528_1742'),
    ]

    operations = [
        migrations.AddField(
            model_name='jdgoods',
            name='jd_name_ch',
            field=models.CharField(
                blank=True, default='', max_length=1000, verbose_name='商品名称(中文)',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='description_ch',
            field=models.TextField(blank=True, default='', verbose_name='商品描述(中文)'),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l1_ch',
            field=models.CharField(
                blank=True, default='', max_length=128, verbose_name='一级类目(中文)',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l2_ch',
            field=models.CharField(
                blank=True, default='', max_length=128, verbose_name='二级类目(中文)',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l3_ch',
            field=models.CharField(
                blank=True, default='', max_length=500, verbose_name='三级类目(中文)',
            ),
        ),
    ]
