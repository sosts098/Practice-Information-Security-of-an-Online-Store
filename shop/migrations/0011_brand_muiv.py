from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0010_brand_kafedra"),
    ]

    operations = [
        migrations.AlterField(
            model_name="product",
            name="brand",
            field=models.CharField(default="МУИВ", max_length=80, verbose_name="бренд"),
        ),
    ]
