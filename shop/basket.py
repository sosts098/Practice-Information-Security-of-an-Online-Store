"""Корзина: у гостя список в сессии, у вошедшего строки CartItem."""

from .models import CartItem, Product

SESSION_KEY = "guest_cart"


class SessionLine:
    """Строка гостевой корзины: товар и количество, как у CartItem."""

    def __init__(self, product, qty):
        self.product = product
        self.qty = qty


def _raw(request):
    data = request.session.get(SESSION_KEY) or {}
    return {str(key): int(qty) for key, qty in data.items()}


def lines(request):
    """Строки корзины текущего посетителя."""
    if request.user.is_authenticated:
        return list(CartItem.objects.filter(user=request.user).select_related("product"))
    raw = _raw(request)
    if not raw:
        return []
    found = {item.pk: item for item in Product.objects.filter(pk__in=[int(key) for key in raw])}
    rows = []
    for key, qty in raw.items():
        product = found.get(int(key))
        if product is None:
            continue
        rows.append(SessionLine(product, qty))
    return rows


def count(request):
    """Число позиций для шапки."""
    if request.user.is_authenticated:
        return CartItem.objects.filter(user=request.user).count()
    return len(_raw(request))


def add(request, product):
    """Кладёт одну штуку. Товар не в наличии не записывает."""
    if not product.in_stock:
        return False
    if request.user.is_authenticated:
        row, created = CartItem.objects.get_or_create(user=request.user, product=product)
        if not created:
            row.qty += 1
            row.save(update_fields=["qty"])
        return True
    raw = _raw(request)
    key = str(product.pk)
    raw[key] = raw.get(key, 0) + 1
    request.session[SESSION_KEY] = raw
    request.session.modified = True
    return True


def clear(request):
    """Убирает гостевой список из сессии."""
    if SESSION_KEY in request.session:
        del request.session[SESSION_KEY]
        request.session.modified = True


def take_over(request):
    """Переносит гостевой список в корзину вошедшего и очищает сессию."""
    if not request.user.is_authenticated:
        return
    raw = _raw(request)
    if not raw:
        return
    found = {item.pk: item for item in Product.objects.filter(pk__in=[int(key) for key in raw])}
    for key, qty in raw.items():
        product = found.get(int(key))
        if product is None:
            continue
        row, created = CartItem.objects.get_or_create(user=request.user, product=product)
        if created:
            row.qty = qty
        else:
            row.qty += qty
        row.save(update_fields=["qty"])
    clear(request)
