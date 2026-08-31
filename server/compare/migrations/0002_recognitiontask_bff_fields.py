from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='recognitiontask',
            name='status',
            field=models.CharField(
                blank=True, default='uploaded', max_length=32, verbose_name='任务状态',
            ),
        ),
        migrations.AddField(
            model_name='recognitiontask',
            name='version',
            field=models.PositiveIntegerField(default=1, verbose_name='版本号'),
        ),
        migrations.AddField(
            model_name='recognitiontask',
            name='query_item_json',
            field=models.JSONField(blank=True, default=dict, verbose_name='标准商品表示'),
        ),
        migrations.AddField(
            model_name='recognitiontask',
            name='result_snapshot_json',
            field=models.JSONField(blank=True, default=dict, verbose_name='聚合结果快照'),
        ),
    ]
