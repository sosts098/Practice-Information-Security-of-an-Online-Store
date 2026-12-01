"""Подбор товаров и сумма корзины. Вынес из представлений, чтобы не путать страницу и расчёт."""

from decimal import Decimal

from django.db.models import Q

from .models import Product


def goods_query(text="", brand=""):
    """Беру каталог и оставляю строки, где название или описание содержит запрос."""
    qs = Product.objects.select_related("category")
    text = (text or "").strip()
    brand = (brand or "").strip()
    if text:
        qs = qs.filter(Q(name__icontains=text) | Q(description__icontains=text) | Q(brand__icontains=text))
    if brand:
        qs = qs.filter(brand__iexact=brand)
    return qs


def cart_total(rows):
    """Считаю сумму как цену на количество. Пустую корзину отдаю нулём."""
    total = Decimal("0")
    for row in rows:
        total += row.product.price * row.qty
    return total


def money(value):
    """Показываю цену с двумя знаками, без научной записи."""
    if value is None:
        return "0.00"
    number = Decimal(value).quantize(Decimal("0.01"))
    return f"{number:.2f}"


def stock_label(item):
    if item.in_stock:
        return "В наличии"
    return "Под заказ"


def short_name(item, limit=80):
    name = item.name or ""
    if len(name) <= limit:
        return name
    return name[: limit - 1].rstrip() + "…"


def brand_title(code):
    titles = {
        "ТОТЕК": "Тотек",
        "GREENOL": "Гринол",
    }
    return titles.get(code, code)


def volume_note(item):
    if not item.volume:
        return item.brand
    return item.brand + ", " + item.volume


def order_public_status(code):
    """Статус, который можно показать покупателю без внутренних пометок."""
    labels = {
        "new": "Принят, менеджер ещё не открыл",
        "work": "Менеджер собирает заказ",
        "done": "Отгружен",
        "cancel": "Отменён",
    }
    return labels.get(code, code)
