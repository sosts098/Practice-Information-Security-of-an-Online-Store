"""Общие куски для всех страниц: меню, крошки, корзина."""

from django.conf import settings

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
    role = ""
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        role = profile.role if profile else ""
    # версию видят только те, кто работает в компании, и только в своём кабинете
    staff_page = request.path.startswith("/panel/") or request.path.startswith("/manager/")
    show_version = role in ("admin", "manager") and staff_page
    return {
        "menu": MENU,
        "cart_count": count,
        "crumbs": crumbs,
        "author_fio": "Лукьянов Александр Дмитриевич",
        "show_version": show_version,
        "product_version": settings.PRODUCT_VERSION,
    }
