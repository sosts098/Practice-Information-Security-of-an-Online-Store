"""Наполняю базу мерчем, курсами, мероприятиями и тремя учётками для проверки."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db.models import Count, Q
from django.utils.crypto import get_random_string

from isms.models import InfoAsset, RiskItem
from shop.article_text import ARTICLES
from shop.goods_text import TEXTS
from shop.models import (
    Article,
    CartItem,
    Category,
    Order,
    OrderLine,
    Product,
    ProductVolume,
    Profile,
    Review,
    Storefront,
    sync_default_pack,
)


GOODS = [
    ("tolstovki", "МУИВ", "tolstovka-kafedra", "Толстовка МУИВ", "M", "2500", "2700"),
    ("kantselyariya", "МУИВ", "bloknot-kafedra", "Блокнот МУИВ", "A5", "350", ""),
    ("kantselyariya", "МУИВ", "kruzhka-kafedra", "Кружка МУИВ", "керамика", "450", ""),
    ("kursy", "МУИВ", "kurs-bazy", "Курс «Базы данных»", "поток", "1500", ""),
    ("kursy", "МУИВ", "kurs-bezopasnost", "Курс «Защита данных»", "поток", "1500", ""),
    ("kursy", "МУИВ", "kurs-veb", "Курс «Веб на Django»", "поток", "2000", ""),
    ("meropriyatiya", "МУИВ", "den-otkrytyh", "День открытых дверей", "место", "0", ""),
    ("meropriyatiya", "МУИВ", "vstrecha-kafedry", "Встреча кафедры", "место", "0", ""),
    ("meropriyatiya", "МУИВ", "konferenciya-is", "Конференция по информационным системам", "место", "0", ""),
]


# Размер или вид вместо фасовки канистры: подпись, цена, старая цена, наличие.
PACKS = {
    "tolstovka-kafedra": [("S", "2500", "", True), ("M", "2500", "2700", True), ("L", "2700", "", True), ("XL", "2700", "", True)],
    "bloknot-kafedra": [("A5", "350", "", True)],
    "kruzhka-kafedra": [("керамика", "450", "", True)],
    "kurs-bazy": [("поток", "1500", "", True)],
    "kurs-bezopasnost": [("поток", "1500", "", True)],
    "kurs-veb": [("поток", "2000", "", True)],
    "den-otkrytyh": [("место", "0", "", True)],
    "vstrecha-kafedry": [("место", "0", "", True)],
    "konferenciya-is": [("место", "0", "", True)],
}


class Command(BaseCommand):
    help = "Заполняю категории, товары, статьи и три роли."

    def add_arguments(self, parser):
        parser.add_argument(
            "--katalog",
            action="store_true",
            help="Обновить витрину и убрать старые масла, пароли учёток не менять.",
        )

    def handle(self, *args, **options):
        cats = {
            "tolstovki": ("Толстовки", "Толстовки МУИВ, размеры S, M, L и XL.", 1),
            "kantselyariya": ("Канцелярия", "Блокнот A5 и керамическая кружка.", 2),
            "kursy": ("Курсы", "Короткие дополнительные занятия. Запись в том же заказе, что и мерч.", 3),
            "meropriyatiya": ("Мероприятия", "День открытых дверей, встреча кафедры и конференция. В заказе имя и телефон.", 4),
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
        self._drop_old()
        face = Storefront.objects.filter(pk=1).first()
        oily = ("тотек", "масл", "малыгина", "учебн", "практик")
        if face and any(word in f"{face.title} {face.lead}".casefold() for word in oily):
            face.title = ""
            face.lead = ""
            face.save(update_fields=["title", "lead"])
        if not options["katalog"]:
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
        buyer = User.objects.filter(username="buyer").first()
        if buyer is None:
            return
        review, _created = Review.objects.get_or_create(
            user=buyer,
            author_name="Алексей",
            defaults={"text": "Заказывал толстовку размера M, забрал в тот же день на 2-м Кожуховском проезде.", "rating": 5},
        )
        review.text = "Заказывал толстовку размера M, забрал в тот же день на 2-м Кожуховском проезде."
        review.save(update_fields=["text"])

    def _drop_old(self):
        """Убираю масла, старые заказы и отзывы. Пароли учёток здесь не трогаю."""
        old_sections = ["motornye-masla", "prisadki", "promyvka", "avtohimiya"]
        keep = [row[2] for row in GOODS]
        oil = Product.objects.exclude(slug__in=keep).filter(
            Q(slug__startswith="totek-")
            | Q(slug__startswith="grin-")
            | Q(category__slug__in=old_sections)
            | Q(brand__in=["ТОТЕК", "GREENOL", "Тотек"])
            | Q(name__icontains="масл")
            | Q(name__icontains="тотек")
            | Q(name__icontains="присад")
            | Q(name__icontains="greenol")
            | Q(name__icontains="гринол")
        )
        OrderLine.objects.filter(
            Q(product__in=oil)
            | Q(title__icontains="тотек")
            | Q(title__icontains="greenol")
            | Q(title__icontains="присад")
            | Q(title__icontains="5W")
            | Q(title__icontains="масл")
        ).delete()
        CartItem.objects.filter(product__in=oil).delete()
        oil.delete()
        Order.objects.annotate(line_count=Count("lines")).filter(line_count=0).delete()
        Category.objects.filter(slug__in=old_sections).delete()
        Review.objects.filter(
            Q(text__icontains="5W30")
            | Q(text__icontains="Малыгина")
            | Q(text__icontains="канистр")
            | Q(text__icontains="Тотек")
            | Q(text__icontains="тотек")
            | Q(text__icontains="масл")
        ).delete()
        for order in Order.objects.filter(number__startswith="AR-"):
            fresh = "MV-" + order.number[3:]
            if Order.objects.filter(number=fresh).exclude(pk=order.pk).exists():
                fresh = "MV-" + get_random_string(6).upper()
            order.number = fresh
            order.save(update_fields=["number"])

    def _risks(self):
        pairs = [
            ("Заказы покупателей", "Менеджер", "высокая", "Адрес и состав заказа", "Подмена статуса заказа", "Меняет статус только менеджер или администратор."),
            ("Телефоны и почта", "Администратор", "высокая", "Персональные данные из формы", "Утечка через общий доступ", "Покупатель не открывает чужие обращения."),
            ("Учётные записи", "Администратор", "высокая", "Пароли и роли", "Подбор пароля", "Десять ошибок закрывают вход на 5 минут."),
            ("Каталог и цены", "Менеджер", "средняя", "Цены мерча, курсов и мероприятий", "Правка цены без следа", "Товар правит администратор, действие пишется в журнал панели."),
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
