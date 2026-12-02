"""Инцидент при серии неудачных входов или при крупном заказе."""

from datetime import timedelta

from django.utils import timezone

from .models import AuditEvent, Incident

LOGIN_FAIL_LIMIT = 10
LOGIN_PAUSE_MINUTES = 5


def recent_failed_logins(username):
    """Число неудачных входов этого логина за последние пять минут."""
    since = timezone.now() - timedelta(minutes=LOGIN_PAUSE_MINUTES)
    return AuditEvent.objects.filter(
        action="login",
        ok=False,
        username=username,
        created__gte=since,
    ).count()


def login_paused(username):
    """Десять ошибок за пять минут закрывают логин, пока эти ошибки в окне."""
    return recent_failed_logins(username) >= LOGIN_FAIL_LIMIT


def pause_ends_at(username):
    """Момент, когда самая ранняя из десяти ошибок выходит из окна пяти минут."""
    since = timezone.now() - timedelta(minutes=LOGIN_PAUSE_MINUTES)
    times = list(
        AuditEvent.objects.filter(
            action="login",
            ok=False,
            username=username,
            created__gte=since,
        ).order_by("-created").values_list("created", flat=True)[:LOGIN_FAIL_LIMIT]
    )
    if len(times) < LOGIN_FAIL_LIMIT:
        return None
    return times[-1] + timedelta(minutes=LOGIN_PAUSE_MINUTES)


def pause_clock(ends):
    """Оставшееся время паузы как минуты:секунды."""
    if ends is None:
        return "5:00"
    seconds = max(0, int((ends - timezone.now()).total_seconds()))
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}"


def check_failed_logins(username, ip):
    """Считает неудачные входы за пять минут и при десяти ошибках открывает инцидент."""
    fails = recent_failed_logins(username)
    if fails < LOGIN_FAIL_LIMIT:
        return None
    title = f"Много неудачных входов: {username}"
    if Incident.objects.filter(title=title, state="open").exists():
        return None
    return Incident.objects.create(
        title=title,
        level="high",
        description=(
            f"За 5 минут было {fails} ошибок входа с адреса {ip}. "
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
