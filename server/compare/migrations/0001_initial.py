from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='JDGoods',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('jd_id', models.CharField(blank=True, default='0', max_length=100, null=True, verbose_name='商品ID')),
                ('jd_name', models.CharField(blank=True, default='0', max_length=1000, null=True, verbose_name='商品名称')),
                ('jd_shop', models.CharField(blank=True, default='0', max_length=100, null=True, verbose_name='店铺名称')),
                ('jd_price', models.FloatField(default=0.0, verbose_name='价格')),
                ('jd_allcomment', models.IntegerField(default=0, verbose_name='所有评论')),
                ('jd_goodcomment', models.IntegerField(default=0, verbose_name='好评')),
                ('jd_generalcomment', models.IntegerField(default=0, verbose_name='中评')),
                ('jd_poorcomment', models.IntegerField(default=0, verbose_name='差评')),
                ('goods_url', models.CharField(blank=True, default='0', max_length=1000, null=True, verbose_name='商品链接')),
            ],
            options={
                'verbose_name': '全部商品',
                'verbose_name_plural': '全部商品',
                'ordering': ['-id'],
            },
        ),
        migrations.CreateModel(
            name='RecognitionTask',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('task_id', models.CharField(db_index=True, max_length=64, unique=True, verbose_name='任务ID')),
                ('image', models.ImageField(blank=True, null=True, upload_to='tasks/', verbose_name='上传图片')),
                ('attributes', models.JSONField(blank=True, default=dict, verbose_name='识别属性')),
                ('search_key', models.CharField(blank=True, default='', max_length=300, verbose_name='搜索关键词')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='创建时间')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='更新时间')),
            ],
            options={
                'verbose_name': '识别任务',
                'verbose_name_plural': '识别任务',
                'ordering': ['-created_at'],
            },
        ),
    ]
