"""Страницы журнала и инцидентов. Журнал открывают администратор и специалист ИБ."""

from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Count, Max
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from shop.access import need_roles
from shop.exports import incident_docx
from shop.models import Order

from .models import AuditEvent, Incident, InfoAsset, RiskItem


def _days_ago(days):
    """Сколько дней назад был вход: сегодня, день, дня или дней."""
    if days == 0:
        return "сегодня"
    if days % 10 == 1 and days % 100 != 11:
        word = "день"
    elif days % 10 in (2, 3, 4) and days % 100 not in (12, 13, 14):
        word = "дня"
    else:
        word = "дней"
    return f"{days} {word} назад"


def account_activity():
    """Сводка успешных входов и заказов по учёткам."""
    now = timezone.now()
    today = timezone.localdate()
    week = now - timedelta(days=7)
    month = now - timedelta(days=30)
    ok_logins = AuditEvent.objects.filter(action="login", ok=True)
    last_by_name = {
        row["username"]: row["last"]
        for row in ok_logins.values("username").annotate(last=Max("created"))
    }
    count_month = {
        row["username"]: row["total"]
        for row in ok_logins.filter(created__gte=month).values("username").annotate(total=Count("id"))
    }
    orders_by_user = {
        row["user_id"]: row["total"]
        for row in Order.objects.exclude(status="cancel").values("user_id").annotate(total=Count("id"))
        if row["user_id"]
    }
    rows = []
    entered_week = 0
    entered_month = 0
    quiet = 0
    buyers_with = 0
    buyers_without = 0
    for user in User.objects.select_related("profile").order_by("username"):
        profile = getattr(user, "profile", None)
        role = profile.get_role_display() if profile else ""
        last = last_by_name.get(user.username)
        if last is None:
            ago = "не входил"
            sort_days = 100000
            quiet += 1
        else:
            sort_days = (today - timezone.localdate(last)).days
            ago = _days_ago(sort_days)
            if last >= week:
                entered_week += 1
            if last >= month:
                entered_month += 1
            if sort_days >= 30:
                quiet += 1
        order_count = orders_by_user.get(user.id, 0)
        if profile and profile.role == "buyer":
            if order_count:
                buyers_with += 1
            else:
                buyers_without += 1
        rows.append(
            {
                "username": user.username,
                "role": role,
                "last": last,
                "ago": ago,
                "sort_days": sort_days,
                "logins_month": count_month.get(user.username, 0),
                "orders": order_count,
            }
        )
    rows.sort(key=lambda row: (-row["sort_days"], row["username"]))
    return {
        "rows": rows,
        "users_total": len(rows),
        "entered_week": entered_week,
        "entered_month": entered_month,
        "quiet": quiet,
        "buyers_with": buyers_with,
        "buyers_without": buyers_without,
    }


def _crumbs(request, items):
    request.crumbs = [("Главная", "/"), ("Панель", "/panel/")] + items


@need_roles("admin")
def activity(request):
    _crumbs(request, [("Активность", request.path)])
    return render(request, "isms/activity.html", account_activity())


ACTION_LABELS = {
    "login": "Вход",
    "logout": "Выход",
    "idle": "Закрытие сеанса",
    "password": "Смена пароля",
    "consent": "Согласие",
    "order": "Заказ",
    "access_denied": "Отказ в доступе",
    "get panel": "Запрос панели",
    "get kabinet": "Запрос кабинета",
    "get manager": "Запрос раздела менеджера",
}


def journal_rows(events):
    """Подставляет имя и роль учётки на момент просмотра и русское название действия."""
    names = [row.username for row in events if row.username]
    accounts = {
        user.username: user
        for user in User.objects.filter(username__in=names).select_related("profile")
    }
    rows = []
    for event in events:
        account = accounts.get(event.username)
        person = ""
        role = ""
        if account is not None:
            person = account.get_full_name().strip()
            profile = getattr(account, "profile", None)
            if profile is not None:
                role = profile.get_role_display()
        rows.append(
            {
                "created": event.created,
                "account": event.username,
                "person": person,
                "role": role,
                "action": ACTION_LABELS.get(event.action, event.action),
                "ip": event.ip,
                "ok": event.ok,
                "detail": event.detail,
            }
        )
    return rows


@need_roles("admin", "security")
def journal(request):
    _crumbs(request, [("Журнал ИБ", request.path)])
    events = AuditEvent.objects.all()[:200]
    return render(request, "isms/journal.html", {"events": journal_rows(events)})


@need_roles("admin", "security")
def incidents(request):
    _crumbs(request, [("Инциденты", request.path)])
    if request.method == "POST":
        row = Incident.objects.create(
            title=request.POST.get("title", "Без названия"),
            level=request.POST.get("level", "mid"),
            description=request.POST.get("description", ""),
            source="вручную",
        )
        messages.success(request, f"Инцидент {row.id} создан.")
        return redirect("incidents")
    return render(request, "isms/incidents.html", {"rows": Incident.objects.all()})


@need_roles("admin", "security")
def incident_file(request, pk):
    row = get_object_or_404(Incident, pk=pk)
    return incident_docx(row)


@need_roles("admin", "security")
def risks(request):
    _crumbs(request, [("Риски", request.path)])
    return render(
        request,
        "isms/risks.html",
        {"assets": InfoAsset.objects.prefetch_related("risks"), "risks": RiskItem.objects.select_related("asset")},
    )
