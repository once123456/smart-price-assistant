from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0002_recognitiontask_bff_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='jdgoods',
            name='image_url',
            field=models.CharField(blank=True, default='', max_length=1000, verbose_name='主图URL'),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='image_urls',
            field=models.JSONField(blank=True, default=list, verbose_name='图集URL'),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='original_price',
            field=models.FloatField(blank=True, null=True, verbose_name='原价'),
        ),
        migrations.AddField(
            model_name='jdgoods',
            name='history_low_price',
            field=models.FloatField(blank=True, null=True, verbose_name='历史最低价'),
        ),
        migrations.RunSQL(
            sql='DROP TABLE IF EXISTS compare_myfollow;',
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.CreateModel(
            name='MyFollow',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('device_id', models.CharField(db_index=True, max_length=128, verbose_name='设备ID')),
                ('user_id', models.CharField(blank=True, db_index=True, default='', max_length=128, verbose_name='用户ID')),
                ('product_id', models.CharField(db_index=True, max_length=64, verbose_name='商品ID')),
                ('jd_id', models.CharField(blank=True, default='', max_length=100, verbose_name='京东SKU')),
                ('task_id', models.CharField(blank=True, default='', max_length=64, verbose_name='任务ID')),
                ('target_price', models.FloatField(blank=True, null=True, verbose_name='目标价')),
                ('current_price_at_follow', models.FloatField(default=0, verbose_name='关注时价格')),
                ('is_active', models.BooleanField(default=True, verbose_name='是否有效')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
            ],
            options={
                'verbose_name': '降价关注',
                'verbose_name_plural': '降价关注',
                'ordering': ['-created_at'],
                'unique_together': {('device_id', 'product_id')},
            },
        ),
        migrations.CreateModel(
            name='PriceSnapshot',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('product_id', models.CharField(db_index=True, max_length=64, verbose_name='商品ID')),
                ('recorded_at', models.DateField(db_index=True, verbose_name='记录日期')),
                ('price', models.FloatField(verbose_name='价格')),
                ('source', models.CharField(default='manual', max_length=32, verbose_name='来源')),
            ],
            options={
                'verbose_name': '价格快照',
                'verbose_name_plural': '价格快照',
                'ordering': ['-recorded_at'],
                'unique_together': {('product_id', 'recorded_at')},
            },
        ),
        migrations.CreateModel(
            name='PurchasePlanCache',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('product_id', models.CharField(db_index=True, max_length=64, unique=True, verbose_name='商品ID')),
                ('plans_json', models.JSONField(blank=True, default=list, verbose_name='方案JSON')),
                ('source', models.CharField(default='rule', max_length=16, verbose_name='来源')),
                ('generated_at', models.DateTimeField(auto_now=True, verbose_name='生成时间')),
            ],
            options={
                'verbose_name': '购买方案缓存',
                'verbose_name_plural': '购买方案缓存',
            },
        ),
    ]
