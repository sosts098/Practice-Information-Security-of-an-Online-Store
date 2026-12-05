from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0009_article_texts"),
    ]

    operations = [
        migrations.AlterField(
            model_name="product",
            name="brand",
            field=models.CharField(default="Кафедра", max_length=80, verbose_name="бренд"),
        ),
    ]
