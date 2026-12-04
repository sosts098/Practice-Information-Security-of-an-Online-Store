"""Корзина: у гостя список в сессии, у вошедшего строки CartItem."""

from .models import CartItem, Product, ProductVolume

SESSION_KEY = "guest_cart"


class SessionLine:
    """Строка гостевой корзины: товар, фасовка и количество."""

    def __init__(self, product, qty, volume=None, key=""):
        self.product = product
        self.qty = qty
        self.volume = volume
        self.volume_id = volume.pk if volume else None
        self.key = key

    def unit_price(self):
        if self.volume_id:
            return self.volume.price
        return self.product.price

    def unit_label(self):
        if self.volume_id:
            return self.volume.label
        return self.product.volume

    def line_sum(self):
        return self.unit_price() * self.qty


def _raw(request):
    data = request.session.get(SESSION_KEY) or {}
    return {str(key): int(qty) for key, qty in data.items()}


def _parts(key):
    """Ключ «товар» или «товар:фасовка». Старый ключ без двоеточия — фасовка по умолчанию."""
    text = str(key)
    if ":" in text:
        left, right = text.split(":", 1)
        return int(left), int(right)
    return int(text), None


def _default_pack(product):
    pack = product.volumes.filter(in_stock=True).order_by("sort", "pk").first()
    if pack is None:
        pack = product.volumes.order_by("sort", "pk").first()
    return pack


def _key(product, volume):
    if volume is None:
        return str(product.pk)
    return f"{product.pk}:{volume.pk}"


def _on_shelf(product, volume):
    """Фасовка в наличии. Без фасовки смотрю сам товар."""
    if volume is not None:
        return bool(volume.in_stock)
    return bool(product.in_stock)


def lines(request):
    """Строки корзины текущего посетителя."""
    if request.user.is_authenticated:
        return list(
            CartItem.objects.filter(user=request.user)
            .select_related("product", "volume")
            .prefetch_related("product__images")
        )
    raw = _raw(request)
    if not raw:
        return []
    parsed = []
    product_ids = []
    volume_ids = []
    for key, qty in raw.items():
        try:
            product_id, volume_id = _parts(key)
        except ValueError:
            continue
        parsed.append((key, product_id, volume_id, qty))
        product_ids.append(product_id)
        if volume_id:
            volume_ids.append(volume_id)
    found = {
        item.pk: item
        for item in Product.objects.filter(pk__in=product_ids).prefetch_related("images")
    }
    packs = {item.pk: item for item in ProductVolume.objects.filter(pk__in=volume_ids)}
    rows = []
    for key, product_id, volume_id, qty in parsed:
        product = found.get(product_id)
        if product is None:
            continue
        volume = packs.get(volume_id) if volume_id else _default_pack(product)
        rows.append(SessionLine(product, qty, volume, key=key))
    return rows


def count(request):
    """Число позиций для шапки."""
    if request.user.is_authenticated:
        return CartItem.objects.filter(user=request.user).count()
    return len(_raw(request))


def add(request, product, volume=None):
    """Кладёт одну штуку выбранной фасовки. Нет в наличии — не записывает."""
    if volume is not None:
        if volume.product_id != product.pk or not volume.in_stock:
            return False
    elif not product.in_stock:
        return False
    if request.user.is_authenticated:
        row, created = CartItem.objects.get_or_create(user=request.user, product=product, volume=volume)
        if not created:
            row.qty += 1
            row.save(update_fields=["qty"])
        return True
    raw = _raw(request)
    key = _key(product, volume)
    raw[key] = raw.get(key, 0) + 1
    request.session[SESSION_KEY] = raw
    request.session.modified = True
    return True


def set_qty(request, key, qty):
    """Ставит количество строки. Ноль удаляет её. Нет в наличии — не увеличивает."""
    text = str(key or "").strip()
    if not text:
        return True
    amount = int(qty)
    if amount < 0:
        amount = 0
    if request.user.is_authenticated:
        return _set_user_qty(request, text, amount)
    return _set_guest_qty(request, text, amount)


def _set_user_qty(request, key, qty):
    try:
        pk = int(key)
    except ValueError:
        return True
    row = CartItem.objects.filter(user=request.user, pk=pk).select_related("product", "volume").first()
    if row is None:
        return True
    if qty > row.qty and not _on_shelf(row.product, row.volume):
        return False
    if qty < 1:
        row.delete()
        return True
    row.qty = qty
    row.save(update_fields=["qty"])
    return True


def _set_guest_qty(request, key, qty):
    raw = _raw(request)
    if key not in raw:
        return True
    if qty > raw[key]:
        try:
            product_id, volume_id = _parts(key)
        except ValueError:
            return True
        product = Product.objects.filter(pk=product_id).first()
        if product is None:
            return True
        volume = ProductVolume.objects.filter(pk=volume_id).first() if volume_id else None
        if not _on_shelf(product, volume):
            return False
    if qty < 1:
        raw.pop(key, None)
    else:
        raw[key] = qty
    if raw:
        request.session[SESSION_KEY] = raw
        request.session.modified = True
    else:
        clear(request)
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
    parsed = []
    product_ids = []
    volume_ids = []
    for key, qty in raw.items():
        try:
            product_id, volume_id = _parts(key)
        except ValueError:
            continue
        parsed.append((product_id, volume_id, qty))
        product_ids.append(product_id)
        if volume_id:
            volume_ids.append(volume_id)
    found = {item.pk: item for item in Product.objects.filter(pk__in=product_ids)}
    packs = {item.pk: item for item in ProductVolume.objects.filter(pk__in=volume_ids)}
    for product_id, volume_id, qty in parsed:
        product = found.get(product_id)
        if product is None:
            continue
        volume = packs.get(volume_id) if volume_id else _default_pack(product)
        row, created = CartItem.objects.get_or_create(user=request.user, product=product, volume=volume)
        if created:
            row.qty = qty
        else:
            row.qty += qty
        row.save(update_fields=["qty"])
    clear(request)
