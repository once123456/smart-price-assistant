from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0015_drop_jdgoods_table'),
    ]

    operations = [
        migrations.AddField(
            model_name='userpromotionstate',
            name='opted_out',
            field=models.BooleanField(default=False, verbose_name='用户取消使用'),
        ),
    ]
