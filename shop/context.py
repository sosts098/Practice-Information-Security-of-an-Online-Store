"""Общие куски для всех страниц: меню, крошки, корзина."""

from django.conf import settings

from . import basket
from .maintenance import current_window, window_is_open, window_label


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
    ("Безопасность", "security"),
]


def magazin(request):
    count = basket.count(request)
    crumbs = getattr(request, "crumbs", [("Главная", "/")])
    role = ""
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        role = profile.role if profile else ""
    # версия на страницах панели и кабинета менеджера
    staff_page = request.path.startswith("/panel/") or request.path.startswith("/manager/")
    show_version = role in ("admin", "manager") and staff_page
    if request.path.startswith("/panel/") or (request.path.startswith("/manager/") and role == "admin"):
        page_layout = "desk.html"
    else:
        page_layout = "base.html"
    row = current_window()
    soon = ""
    if row and not window_is_open(row):
        soon = window_label(row)
    return {
        "menu": MENU,
        "cart_count": count,
        "crumbs": crumbs,
        "author_fio": "Лукьянов Александр Дмитриевич",
        "show_version": show_version,
        "product_version": settings.PRODUCT_VERSION,
        "maintenance_soon": soon,
        "page_layout": page_layout,
    }
