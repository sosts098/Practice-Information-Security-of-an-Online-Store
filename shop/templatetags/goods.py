"""Имя снимка канистры, если он лежит рядом со слагом."""

from django import template

register = template.Library()

PHOTO_FILES = {
    "totek-lm-5w30": "totek-lm-5w30.png",
    "totek-lm-5w40": "totek-lm-5w40.png",
    "totek-dg1-10w40": "totek-dg1-10w40.jpg",
    "totek-hr-0w20": "totek-hr-0w20.png",
    "totek-ml-10w40": "totek-ml-10w40.png",
    "totek-astra-promyvka": "totek-astra-promyvka.png",
    "totek-astra-20w30": "totek-astra-20w30.png",
    "totek-guma": "totek-guma.png",
    "totek-puls-b": "totek-puls-b.png",
}


@register.filter
def goods_photo(slug):
    return PHOTO_FILES.get(slug, "")
