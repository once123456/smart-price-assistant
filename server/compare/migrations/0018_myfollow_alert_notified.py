from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0017_recognitiontask_nl_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='myfollow',
            name='alert_notified_at',
            field=models.DateTimeField(
                blank=True,
                null=True,
                verbose_name='上次降价提醒时间',
            ),
        ),
        migrations.AddField(
            model_name='myfollow',
            name='alert_notified_target',
            field=models.FloatField(
                blank=True,
                null=True,
                verbose_name='已提醒时的目标价',
            ),
        ),
    ]
