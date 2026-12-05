"""Наполняю базу мерчем, курсами кафедры и тремя учётками для проверки."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from isms.models import InfoAsset, RiskItem
from shop.article_text import ARTICLES
from shop.goods_text import TEXTS
from shop.models import Article, Category, Product, ProductVolume, Profile, Review, Storefront, sync_default_pack


GOODS = [
    ("tolstovki", "Кафедра", "tolstovka-kafedra", "Толстовка кафедры", "M", "2500", "2700"),
    ("kantselyariya", "Кафедра", "bloknot-kafedra", "Блокнот кафедры", "A5", "350", ""),
    ("kantselyariya", "Кафедра", "kruzhka-kafedra", "Кружка кафедры", "керамика", "450", ""),
    ("kursy", "Кафедра", "kurs-bazy", "Курс «Базы данных»", "поток", "1500", ""),
    ("kursy", "Кафедра", "kurs-bezopasnost", "Курс «Защита данных»", "поток", "1500", ""),
    ("kursy", "Кафедра", "kurs-veb", "Курс «Веб на Django»", "поток", "2000", ""),
]


# Размер или вид вместо фасовки канистры: подпись, цена, старая цена, наличие.
PACKS = {
    "tolstovka-kafedra": [("S", "2500", "", True), ("M", "2500", "2700", True), ("L", "2700", "", True), ("XL", "2700", "", True)],
    "bloknot-kafedra": [("A5", "350", "", True)],
    "kruzhka-kafedra": [("керамика", "450", "", True)],
    "kurs-bazy": [("поток", "1500", "", True)],
    "kurs-bezopasnost": [("поток", "1500", "", True)],
    "kurs-veb": [("поток", "2000", "", True)],
}


class Command(BaseCommand):
    help = "Заполняю категории, товары, статьи и три роли."

    def handle(self, *args, **options):
        cats = {
            "tolstovki": ("Толстовки", "Толстовки кафедры информационных систем, размеры S–XL.", 1),
            "kantselyariya": ("Канцелярия", "Блокнот и кружка кафедры.", 2),
            "kursy": ("Курсы", "Короткая запись слушателя на курс кафедры. Оплата картой на сайте не принимается.", 3),
        }
        ready = {}
        for slug, (name, text, sort) in cats.items():
            ready[slug], _ = Category.objects.update_or_create(
                slug=slug, defaults={"name": name, "description": text, "sort": sort}
            )
        for cat, brand, slug, name, volume, price, old in GOODS:
            old_price = Decimal(old) if old else None
            product, _created = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "category": ready[cat],
                    "brand": brand,
                    "name": name,
                    "volume": volume,
                    "price": Decimal(price),
                    "old_price": old_price,
                    "description": TEXTS[slug],
                    "in_stock": True,
                },
            )
            rows = PACKS.get(slug) or [(volume, price, old, True)]
            product.volumes.all().delete()
            for sort, (label, pack_price, pack_old, stock) in enumerate(rows, start=1):
                ProductVolume.objects.create(
                    product=product,
                    label=label,
                    price=Decimal(pack_price),
                    old_price=Decimal(pack_old) if pack_old else None,
                    in_stock=stock,
                    sort=sort,
                )
            sync_default_pack(product)
        Product.objects.filter(slug__startswith="totek-").update(in_stock=False)
        Product.objects.filter(slug__startswith="grin-").update(in_stock=False)
        face = Storefront.objects.filter(pk=1).first()
        if face and ("Тотек" in (face.title or "") or "масл" in (face.title or "").casefold() or "Малыгина" in (face.lead or "")):
            face.title = ""
            face.lead = ""
            face.save(update_fields=["title", "lead"])
        self._users()
        self._texts()
        self._risks()
        self.stdout.write("Базу заполнил.")

    def _users(self):
        rows = [
            ("admin", "Parol-Admin-26", "Администратор", "admin"),
            ("manager", "Parol-Manager-26", "Менеджер", "manager"),
            ("buyer", "Parol-Buyer-26", "Покупатель", "buyer"),
        ]
        for login, password, name, role in rows:
            user, created = User.objects.get_or_create(username=login, defaults={"first_name": name})
            user.first_name = name
            user.set_password(password)
            user.save()
            Profile.objects.update_or_create(user=user, defaults={"role": role, "phone": "", "city": "Москва"})

    def _texts(self):
        for slug, title, tag, body in ARTICLES:
            Article.objects.update_or_create(
                slug=slug,
                defaults={"title": title, "tag": tag, "body": body, "published": date(2026, 11, 1)},
            )
        keep = [row[0] for row in ARTICLES]
        Article.objects.exclude(slug__in=keep).delete()
        buyer = User.objects.get(username="buyer")
        review, _created = Review.objects.get_or_create(
            user=buyer,
            author_name="Алексей",
            defaults={"text": "Заказывал толстовку размера M, забрал на кафедре в тот же день.", "rating": 5},
        )
        if "5W30" in review.text or "Малыгина" in review.text or "Канистра" in review.text:
            review.text = "Заказывал толстовку размера M, забрал на кафедре в тот же день."
            review.save(update_fields=["text"])

    def _risks(self):
        pairs = [
            ("Заказы покупателей", "Менеджер", "высокая", "Адрес и состав заказа", "Подмена статуса заказа", "Меняет статус только менеджер или администратор."),
            ("Телефоны и почта", "Администратор", "высокая", "Персональные данные из формы", "Утечка через общий доступ", "Покупатель не открывает чужие обращения."),
            ("Учётные записи", "Администратор", "высокая", "Пароли и роли", "Подбор пароля", "Десять ошибок закрывают вход на 5 минут."),
            ("Каталог и цены", "Менеджер", "средняя", "Цены мерча и курсов кафедры", "Правка цены без следа", "Товар правит администратор, действие пишется в журнал панели."),
        ]
        for name, owner, value, note, threat, control in pairs:
            asset, _ = InfoAsset.objects.get_or_create(name=name, defaults={"owner": owner, "value": value, "note": note})
            item, _ = RiskItem.objects.get_or_create(
                asset=asset,
                threat=threat,
                defaults={"likelihood": 3, "impact": 4, "treatment": "reduce", "control": control},
            )
            if item.control != control:
                item.control = control
                item.save(update_fields=["control"])
