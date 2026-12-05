"""Подбор товаров по запросу и сумма корзины."""

from decimal import Decimal

from .models import Category, Product


def _blob(item):
    return " ".join([item.name or "", item.brand or "", item.volume or "", item.description or ""]).casefold()


def shop_products():
    """Товары витрины. Старые масла остаются в заказах, в каталог не попадают."""
    return (
        Product.objects.select_related("category")
        .prefetch_related("images", "volumes")
        .exclude(slug__startswith="totek-")
        .exclude(slug__startswith="grin-")
    )


def shop_categories():
    """Разделы мерча и курсов. Старые разделы масел в меню каталога не показываю."""
    old = ["motornye-masla", "prisadki", "promyvka", "avtohimiya"]
    return Category.objects.exclude(slug__in=old)


def goods_query(text="", brand=""):
    """Оставляю товары, где запрос есть в названии, бренде, размере или описании."""
    rows = list(shop_products())
    brand_text = (brand or "").strip().casefold()
    if brand_text:
        rows = [item for item in rows if (item.brand or "").casefold() == brand_text]
    query = (text or "").strip().casefold()
    if not query:
        return rows
    return [item for item in rows if query in _blob(item)]


def cart_total(rows):
    """Считаю сумму как цену на количество. Пустую корзину отдаю нулём."""
    total = Decimal("0")
    for row in rows:
        total += row.unit_price() * row.qty
    return total


def pieces_phrase(qty):
    """«1 товар», «2 товара», «5 товаров»."""
    n = int(qty)
    tail = n % 100
    if 11 <= tail <= 14:
        word = "товаров"
    else:
        last = n % 10
        if last == 1:
            word = "товар"
        elif 2 <= last <= 4:
            word = "товара"
        else:
            word = "товаров"
    return f"{n} {word}"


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
        "Кафедра": "Кафедра",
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
