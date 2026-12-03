"""Срок техработ и фраза для плашки."""

from django.utils import timezone

from .models import MaintenanceWindow

MONTHS = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def current_window():
    """Ближайшее или идущее окно. Прошедшее не возвращаю."""
    row = MaintenanceWindow.objects.order_by("-id").first()
    if row is None:
        return None
    now = timezone.now()
    if now >= row.ends:
        return None
    return row


def window_is_open(row):
    """Окно уже началось и ещё не кончилось."""
    now = timezone.now()
    return row.starts <= now < row.ends


def window_label(row):
    """Дата и время окна так, как их читают на плашке."""
    start = timezone.localtime(row.starts)
    end = timezone.localtime(row.ends)
    left = f"{start.day} {MONTHS[start.month]}, {start:%H:%M}"
    if start.date() == end.date():
        right = f"{end:%H:%M}"
    else:
        right = f"{end.day} {MONTHS[end.month]}, {end:%H:%M}"
    return f"{left}–{right}"
