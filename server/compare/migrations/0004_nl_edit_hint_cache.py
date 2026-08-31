from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0003_jdgoods_media_prices'),
    ]

    operations = [
        migrations.CreateModel(
            name='NlEditHintCache',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('category_l1', models.CharField(db_index=True, max_length=64, verbose_name='一级类目')),
                ('category_l2', models.CharField(db_index=True, max_length=64, verbose_name='二级类目')),
                ('suggestions_json', models.JSONField(blank=True, default=list, verbose_name='推荐语JSON')),
                ('placeholder', models.CharField(blank=True, default='', max_length=64, verbose_name='占位例句')),
                ('source', models.CharField(default='llm', max_length=16, verbose_name='来源')),
                ('generated_at', models.DateTimeField(auto_now=True, verbose_name='生成时间')),
            ],
            options={
                'verbose_name': 'AI编辑推荐语缓存',
                'verbose_name_plural': 'AI编辑推荐语缓存',
                'unique_together': {('category_l1', 'category_l2')},
            },
        ),
    ]
