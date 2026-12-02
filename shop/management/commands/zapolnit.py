"""Наполняю базу товарами Тотек и тремя учётками для проверки."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from isms.models import InfoAsset, RiskItem
from shop.models import Article, Category, Product, Profile, Review


GOODS = [
    ("motornye-masla", "ТОТЕК", "totek-lm-5w30", "ТОТЕК LM-ROAD RACING SAE-5W30", "5 л", "4900", "5100", "Ресурс 200–300 моточасов. Для гражданских моторов, которым нужно масло с запасом по нагрузке."),
    ("motornye-masla", "ТОТЕК", "totek-lm-5w40", "ТОТЕК LM-ROAD RACING SAE-5W40", "1 л", "1250", "", "Масло 5W40 для ежедневной езды. Беру его в каталог как отдельную фасовку."),
    ("motornye-masla", "ТОТЕК", "totek-dg1-10w40", "ТОТЕК ДГ1 10W40", "5 л", "5000", "5330", "Для дизельных и газовых двигателей. Синтетика, отгрузка со склада в Москве."),
    ("motornye-masla", "ТОТЕК", "totek-hr-0w20", "ТОТЕК HR-Sub Zero SAE 0W20", "4 л", "1900", "", "Зимняя вязкость, когда мотор долго крутит на холодную."),
    ("motornye-masla", "ТОТЕК", "totek-ml-10w40", "ТОТЕК ML 10W40 BMW Service", "5 л", "4800", "5350", "Подбор под регламент BMW. Перед заливкой сверяю допуск по книжке авто."),
    ("promyvka", "ТОТЕК", "totek-astra-promyvka", "ТОТЕК АСТРА-РОБОТ промывочное масло", "5 л", "1900", "2300", "Промывка без растворителей. Ставлю отдельной категорией, чтобы не путать с моторным маслом."),
    ("promyvka", "ТОТЕК", "totek-astra-20w30", "ТОТЕК Астра Робот SAE-20W30", "5 л", "2500", "2990", "Технологическое масло. Не для постоянной заливки в картер."),
    ("prisadki", "ТОТЕК", "totek-guma", "ТОТЕК ГУММА мягчитель резины", "500 мл", "1700", "", "Для уплотнений и патрубков. Объём выбирает покупатель на карточке."),
    ("prisadki", "ТОТЕК", "totek-puls-b", "Присадка ТОТЕК ПУЛЬС-Б", "500 мл", "890", "", "В бензин. На сайте есть отзыв, что после канистры мотор стал ровнее на холостых."),
    ("avtohimiya", "GREENOL", "grin-5w30", "GREENOL моторное масло 5W30", "4 л", "3200", "", "Линейка Гринол рядом с Тотек. Держу отдельный фильтр по бренду."),
    ("avtohimiya", "GREENOL", "grin-antifriz", "GREENOL антифриз", "5 л", "1100", "", "Охлаждайка, не масло. В описании прямо пишу, куда её не заливать."),
    ("prisadki", "ТОТЕК", "totek-raskoks", "Раскоксовка двигателя ТОТЕК", "1 л", "1450", "", "Для залегающих колец. Инструкцию кладу в карточку, чтобы не залили «на глаз»."),
]


class Command(BaseCommand):
    help = "Заполняю категории, товары, статьи и три роли."

    def handle(self, *args, **options):
        cats = {
            "motornye-masla": ("Моторные масла", "Масла Тотек для бензина, дизеля и газа.", 1),
            "prisadki": ("Присадки", "Присадки в бензин, дизель и раскоксовка.", 2),
            "promyvka": ("Промывочные масла", "Промывка перед сменой масла.", 3),
            "avtohimiya": ("Автохимия", "Гринол и сопутствующие жидкости.", 4),
        }
        ready = {}
        for slug, (name, text, sort) in cats.items():
            ready[slug], _ = Category.objects.update_or_create(
                slug=slug, defaults={"name": name, "description": text, "sort": sort}
            )
        for cat, brand, slug, name, volume, price, old, text in GOODS:
            old_price = Decimal(old) if old else None
            Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "category": ready[cat],
                    "brand": brand,
                    "name": name,
                    "volume": volume,
                    "price": Decimal(price),
                    "old_price": old_price,
                    "description": text,
                    "in_stock": True,
                },
            )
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
            Profile.objects.update_or_create(user=user, defaults={"role": role, "phone": "89162454524", "city": "Москва"})

    def _texts(self):
        articles = [
            (
                "puls-b",
                "Присадка в бензин ТОТЕК ПУЛЬС-Б",
                "О товарах",
                "ПУЛЬС-Б добавляют в бак, а не в масло. На канистре написана доза, её и держусь. "
                "Если лить «про запас», моющие свойства не становятся лучше, а фильтр можно забить раньше срока. "
                "В магазине перед отгрузкой спрашиваю, бензин или дизель: для дизеля эта банка не подходит.",
            ),
            (
                "diler",
                "Как принимаем заказ дилера",
                "Новости",
                "Региональный дилер пишет город и сколько канистр нужно в месяц. Менеджер сверяет остаток и только потом меняет статус заказа. "
                "Телефон дилера в открытый каталог не выкладываю. Доступ к списку заказов есть у менеджера и администратора.",
            ),
            (
                "sertifikat",
                "Сертификат представителя Тотек",
                "Сертификаты",
                "На старом сайте сертификат висел картинкой. Здесь оставляю текст: магазин работает как представитель Тотек в Москве, "
                "оригинальность подтверждаем документами в офисе на Малыгина, 20. Скан по запросу отправляет менеджер, не анонимная форма.",
            ),
            (
                "kak-sozdavali",
                "Зачем магазину свой сайт вместо конструктора",
                "О создании компании",
                "Конструктор удобен, пока не нужно разделять роли и хранить журнал входов. "
                "Покупатель должен видеть только свои заказы, менеджер — очередь отгрузки, администратор — кто входил и где ошибся пароль. "
                "Поэтому каталог, заказы и журнал собраны в одной базе, а не в чужой панели.",
            ),
        ]
        for slug, title, tag, body in articles:
            Article.objects.update_or_create(
                slug=slug,
                defaults={"title": title, "tag": tag, "body": body, "published": date(2026, 11, 1)},
            )
        buyer = User.objects.get(username="buyer")
        Review.objects.get_or_create(
            user=buyer,
            author_name="Алексей",
            defaults={"text": "Брал 5W30 на Малыгина, отгрузили в тот же день. Канистра целая.", "rating": 5},
        )

    def _risks(self):
        pairs = [
            ("Заказы покупателей", "Менеджер", "высокая", "Адрес и состав заказа", "Подмена статуса заказа", "Меняет статус только менеджер или администратор."),
            ("Телефоны и почта", "Администратор", "высокая", "Персональные данные из формы", "Утечка через общий доступ", "Покупатель не открывает чужие обращения."),
            ("Учётные записи", "Администратор", "высокая", "Пароли и роли", "Подбор пароля", "Десять ошибок закрывают вход на 5 минут."),
            ("Каталог и цены", "Менеджер", "средняя", "Цены Тотек и Гринол", "Правка цены без следа", "Товар правит администратор, действие пишется в журнал панели."),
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
