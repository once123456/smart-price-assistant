from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0004_nl_edit_hint_cache'),
    ]

    operations = [
        migrations.AddField(
            model_name='jdgoods',
            name='description',
            field=models.TextField(blank=True, default='', verbose_name='商品描述'),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l1',
            field=models.CharField(
                blank=True, default='', max_length=128, verbose_name='一级类目',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l2',
            field=models.CharField(
                blank=True, default='', max_length=128, verbose_name='二级类目',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='category_l3',
            field=models.CharField(
                blank=True, default='', max_length=500, verbose_name='三级类目',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='brand',
            field=models.CharField(
                blank=True, default='', max_length=200, verbose_name='品牌',
            ),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='is_secondhand',
            field=models.BooleanField(default=False, verbose_name='是否二手'),
        ),
    ]
