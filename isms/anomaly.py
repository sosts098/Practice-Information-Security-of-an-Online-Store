"""Смотрю журнал и поднимаю инцидент, если вход ломают или заказ слишком крупный."""

from datetime import timedelta

from django.utils import timezone

from .models import AuditEvent, Incident


def check_failed_logins(username, ip):
    """Добавил функцию, которая считает неудачные входы за 15 минут."""
    since = timezone.now() - timedelta(minutes=15)
    fails = AuditEvent.objects.filter(
        action="login",
        ok=False,
        username=username,
        created__gte=since,
    ).count()
    if fails < 5:
        return None
    title = f"Много неудачных входов: {username}"
    if Incident.objects.filter(title=title, state="open").exists():
        return None
    return Incident.objects.create(
        title=title,
        level="high",
        description=(
            f"За 15 минут было {fails} ошибок входа с адреса {ip}. "
            "Похоже на подбор пароля, учётку лучше проверить."
        ),
        source="анализ журнала",
    )


def check_big_order(order):
    """Использую порог 50000, чтобы заметить странно крупный заказ."""
    if order.total < 50000:
        return None
    title = f"Крупный заказ {order.number}"
    return Incident.objects.create(
        title=title,
        level="mid",
        description=(
            f"Сумма заказа {order.total} руб. Для розницы автохимии это выше обычного. "
            "Менеджеру стоит сверить телефон и адрес."
        ),
        source="анализ заказов",
    )
