from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0016_userpromotionstate_opted_out'),
    ]

    operations = [
        migrations.AddField(
            model_name='recognitiontask',
            name='query_supplement_json',
            field=models.JSONField(blank=True, default=dict, verbose_name='NL 补充查询（不覆盖识图 JSON）'),
        ),
        migrations.AddField(
            model_name='recognitiontask',
            name='nl_session_json',
            field=models.JSONField(blank=True, default=dict, verbose_name='NL 会话（标签/偏好累积）'),
        ),
    ]
