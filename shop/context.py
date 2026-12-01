"""Общие куски для всех страниц: меню, крошки, корзина."""

from .models import CartItem


MENU = [
    ("Главная", "home"),
    ("Каталог", "catalog"),
    ("Тотек", "brand_totek"),
    ("Гринол", "brand_grin"),
    ("Масла", "cat_masla"),
    ("Присадки", "cat_prisadki"),
    ("О компании", "about"),
    ("Доставка", "delivery"),
    ("Статьи", "articles"),
    ("Отзывы", "reviews"),
    ("Контакты", "contacts"),
]


def magazin(request):
    count = 0
    if request.user.is_authenticated:
        count = CartItem.objects.filter(user=request.user).count()
    crumbs = getattr(request, "crumbs", [("Главная", "/")])
    return {
        "menu": MENU,
        "cart_count": count,
        "crumbs": crumbs,
        "author_fio": "Лукьянов Александр Дмитриевич",
    }
