from django.db import migrations


def rewrite_articles(apps, schema_editor):
    Article = apps.get_model("shop", "Article")
    from shop.article_text import ARTICLES

    for slug, title, tag, body in ARTICLES:
        Article.objects.filter(slug=slug).update(title=title, tag=tag, body=body)


class Migration(migrations.Migration):

    dependencies = [
        ("shop", "0008_product_volume"),
    ]

    operations = [
        migrations.RunPython(rewrite_articles, migrations.RunPython.noop),
    ]
