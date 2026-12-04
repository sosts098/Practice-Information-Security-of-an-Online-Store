from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0005_storefront"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="changed",
            field=models.DateTimeField(auto_now=True, verbose_name="изменён"),
        ),
    ]
