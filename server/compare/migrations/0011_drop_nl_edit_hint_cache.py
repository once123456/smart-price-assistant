from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('compare', '0010_myfollow_scope_redesign'),
    ]

    operations = [
        migrations.DeleteModel(
            name='NlEditHintCache',
        ),
    ]
