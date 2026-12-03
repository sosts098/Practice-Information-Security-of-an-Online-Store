from django.db import migrations


def rewrite_descriptions(apps, schema_editor):
    Product = apps.get_model("shop", "Product")
    from shop.goods_text import TEXTS

    for slug, text in TEXTS.items():
        Product.objects.filter(slug=slug).update(description=text)


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0002_maintenance_window"),
    ]

    operations = [
        migrations.RunPython(rewrite_descriptions, migrations.RunPython.noop),
    ]
