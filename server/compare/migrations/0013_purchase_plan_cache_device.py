# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0012_promotions_user_state'),
    ]

    operations = [
        migrations.AddField(
            model_name='purchaseplancache',
            name='device_id',
            field=models.CharField(db_index=True, default='guest', max_length=128, verbose_name='设备ID'),
        ),
        migrations.AlterField(
            model_name='purchaseplancache',
            name='product_id',
            field=models.CharField(db_index=True, max_length=64, verbose_name='商品ID'),
        ),
        migrations.AddConstraint(
            model_name='purchaseplancache',
            constraint=models.UniqueConstraint(fields=('product_id', 'device_id'), name='unique_purchase_plan_per_device'),
        ),
    ]
