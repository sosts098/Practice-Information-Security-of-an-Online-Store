"""Имя рисунка товара, если файл лежит рядом со слагом."""

from django import template

register = template.Library()

PHOTO_FILES = {
    "tolstovka-kafedra": "tolstovka.svg",
    "bloknot-kafedra": "bloknot.svg",
    "kruzhka-kafedra": "kruzhka.svg",
    "kurs-bazy": "kurs.svg",
    "kurs-bezopasnost": "kurs.svg",
    "kurs-veb": "kurs.svg",
    "den-otkrytyh": "campus.webp",
    "vstrecha-kafedry": "campus.webp",
    "konferenciya-is": "campus.webp",
}


@register.filter
def goods_photo(slug):
    return PHOTO_FILES.get(slug, "")
