from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0004_order_guest"),
    ]

    operations = [
        migrations.AddField(
            model_name="category",
            name="image",
            field=models.FileField(blank=True, null=True, upload_to="razdely/", verbose_name="фото"),
        ),
        migrations.CreateModel(
            name="Storefront",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(blank=True, max_length=200, verbose_name="заголовок")),
                ("lead", models.TextField(blank=True, verbose_name="абзац")),
                ("banner", models.FileField(blank=True, null=True, upload_to="vitrina/", verbose_name="баннер")),
            ],
        ),
    ]
