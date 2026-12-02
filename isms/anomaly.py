"""Инцидент при серии неудачных входов или при крупном заказе."""

from datetime import timedelta

from django.utils import timezone

from .models import AuditEvent, Incident


def recent_failed_logins(username):
    """Число неудачных входов этого логина за последние 15 минут."""
    since = timezone.now() - timedelta(minutes=15)
    return AuditEvent.objects.filter(
        action="login",
        ok=False,
        username=username,
        created__gte=since,
    ).count()


def login_paused(username):
    """Пять ошибок за 15 минут закрывают логин, пока эти ошибки в окне."""
    return recent_failed_logins(username) >= 5


def pause_ends_at(username):
    """Момент, когда самая ранняя из пяти ошибок выходит из окна 15 минут."""
    since = timezone.now() - timedelta(minutes=15)
    times = list(
        AuditEvent.objects.filter(
            action="login",
            ok=False,
            username=username,
            created__gte=since,
        ).order_by("-created").values_list("created", flat=True)[:5]
    )
    if len(times) < 5:
        return None
    return times[-1] + timedelta(minutes=15)


def pause_clock(ends):
    """Оставшееся время паузы как минуты:секунды."""
    if ends is None:
        return "15:00"
    seconds = max(0, int((ends - timezone.now()).total_seconds()))
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}"


def check_failed_logins(username, ip):
    """Считает неудачные входы за 15 минут и при пяти ошибках открывает инцидент."""
    fails = recent_failed_logins(username)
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
    """Открывает инцидент, если сумма заказа не меньше 50000."""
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
