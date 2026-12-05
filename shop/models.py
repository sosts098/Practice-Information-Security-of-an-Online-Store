"""Таблицы магазина."""

from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Роль пользователя: администратор, менеджер, специалист ИБ или покупатель."""

    ROLE_ADMIN = "admin"
    ROLE_MANAGER = "manager"
    ROLE_SECURITY = "security"
    ROLE_BUYER = "buyer"
    ROLES = [
        (ROLE_ADMIN, "Администратор"),
        (ROLE_MANAGER, "Менеджер"),
        (ROLE_SECURITY, "Специалист ИБ"),
        (ROLE_BUYER, "Покупатель"),
    ]

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField("роль", max_length=20, choices=ROLES, default=ROLE_BUYER)
    phone = models.CharField("телефон", max_length=30, blank=True)
    city = models.CharField("город", max_length=80, blank=True)
    changed = models.DateTimeField("изменён", auto_now=True)

    def __str__(self):
        return f"{self.user.username} / {self.get_role_display()}"


class Category(models.Model):
    name = models.CharField("название", max_length=120)
    slug = models.SlugField(unique=True)
    description = models.TextField("описание", blank=True)
    image = models.FileField("фото", upload_to="razdely/", blank=True, null=True)
    sort = models.PositiveIntegerField("порядок", default=0)

    class Meta:
        ordering = ["sort", "name"]
        verbose_name = "категория"

    def __str__(self):
        return self.name


class Storefront(models.Model):
    """Заголовок, абзац и баннер главной. В базе одна запись."""

    title = models.CharField("заголовок", max_length=200, blank=True)
    lead = models.TextField("абзац", blank=True)
    banner = models.FileField("баннер", upload_to="vitrina/", blank=True, null=True)

    def __str__(self):
        return self.title or "Витрина"


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField("название", max_length=200)
    slug = models.SlugField(unique=True)
    brand = models.CharField("бренд", max_length=80, default="Кафедра")
    volume = models.CharField("объём", max_length=40, blank=True)
    price = models.DecimalField("цена", max_digits=10, decimal_places=2)
    old_price = models.DecimalField("старая цена", max_digits=10, decimal_places=2, null=True, blank=True)
    description = models.TextField("описание")
    in_stock = models.BooleanField("в наличии", default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    """Фото товара. Файл хранится в media."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.FileField("файл", upload_to="tovary/", blank=True, null=True)
    caption = models.CharField("подпись", max_length=120, blank=True)

    def __str__(self):
        return self.caption or f"фото {self.product_id}"


class ProductVolume(models.Model):
    """Фасовка товара: объём, своя цена и наличие."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="volumes")
    label = models.CharField("объём", max_length=40)
    price = models.DecimalField("цена", max_digits=10, decimal_places=2)
    old_price = models.DecimalField("старая цена", max_digits=10, decimal_places=2, null=True, blank=True)
    in_stock = models.BooleanField("в наличии", default=True)
    sort = models.PositiveSmallIntegerField("порядок", default=1)

    class Meta:
        ordering = ["sort", "pk"]

    def __str__(self):
        return f"{self.product_id} {self.label}"


def sync_default_pack(product):
    """Цена и объём товара равны первой фасовке, которая есть в наличии."""
    rows = list(product.volumes.order_by("sort", "pk"))
    chosen = None
    for row in rows:
        if row.in_stock:
            chosen = row
            break
    if chosen is None and rows:
        chosen = rows[0]
    if chosen is None:
        return
    product.volume = chosen.label
    product.price = chosen.price
    product.old_price = chosen.old_price
    product.in_stock = any(row.in_stock for row in rows)
    product.save(update_fields=["volume", "price", "old_price", "in_stock"])


class CartItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart_items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    volume = models.ForeignKey(
        ProductVolume, on_delete=models.SET_NULL, null=True, blank=True, related_name="cart_rows"
    )
    qty = models.PositiveIntegerField("количество", default=1)

    class Meta:
        unique_together = ("user", "product", "volume")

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


class Order(models.Model):
    STATUS = [
        ("new", "Новый"),
        ("work", "В работе"),
        ("done", "Отгружен"),
        ("cancel", "Отменён"),
    ]
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders", null=True, blank=True
    )
    buyer_name = models.CharField("имя", max_length=80, blank=True)
    number = models.CharField("номер", max_length=20, unique=True)
    status = models.CharField("статус", max_length=20, choices=STATUS, default="new")
    phone = models.CharField("телефон", max_length=30)
    address = models.CharField("адрес", max_length=250)
    comment = models.TextField("комментарий", blank=True)
    total = models.DecimalField("сумма", max_digits=12, decimal_places=2, default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return self.number

    def buyer_label(self):
        """Имя для панели: логин учётки или имя с формы гостя."""
        if self.user_id:
            return self.user.username
        return self.buyer_name


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    title = models.CharField(max_length=200)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    qty = models.PositiveIntegerField(default=1)

    def line_sum(self):
        return self.price * self.qty


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews", null=True, blank=True)
    author_name = models.CharField("имя", max_length=80)
    text = models.TextField("текст")
    rating = models.PositiveSmallIntegerField("оценка", default=5)
    created = models.DateTimeField(auto_now_add=True)
    published = models.BooleanField("на сайте", default=True)

    class Meta:
        ordering = ["-created"]


class Article(models.Model):
    title = models.CharField("заголовок", max_length=200)
    slug = models.SlugField(unique=True)
    tag = models.CharField("рубрика", max_length=40, default="О товарах")
    body = models.TextField("текст")
    published = models.DateField("дата")

    class Meta:
        ordering = ["-published"]

    def __str__(self):
        return self.title


class ContactRequest(models.Model):
    """Заявка с формы обратной связи."""

    name = models.CharField("имя", max_length=80)
    email = models.EmailField("почта", blank=True)
    phone = models.CharField("телефон", max_length=30, blank=True)
    text = models.TextField("сообщение")
    attachment = models.FileField("вложение", upload_to="obrashcheniya/", blank=True, null=True)
    created = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField("обработано", default=False)

    class Meta:
        ordering = ["-created"]


class BuyerAddress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="addresses")
    title = models.CharField("название", max_length=40, default="Дом")
    line = models.CharField("адрес", max_length=250)

    def __str__(self):
        return self.line


class Subscribe(models.Model):
    """Почта из формы подписки в подвале."""

    email = models.EmailField("почта", unique=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return self.email


class MaintenanceWindow(models.Model):
    """Срок технических работ, который задаёт администратор."""

    starts = models.DateTimeField("начало")
    ends = models.DateTimeField("конец")
    note = models.CharField("строка", max_length=200, blank=True)

    class Meta:
        ordering = ["-starts"]

    def __str__(self):
        return f"{self.starts} — {self.ends}"
