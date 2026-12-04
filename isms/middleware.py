"""Записывает в журнал запросы к кабинету и панели и закрывает долгий простой."""

from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import timezone

from .models import AuditEvent

IDLE_SECONDS = 30 * 60


class AuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        interesting = path.startswith("/panel") or path.startswith("/kabinet") or path.startswith("/manager")
        if interesting and request.method in ("POST", "GET") and response.status_code in (200, 302, 403):
            user = request.user if request.user.is_authenticated else None
            AuditEvent.objects.create(
                user=user,
                username=user.username if user else "",
                action=f"{request.method.lower()} {path.split('/')[1]}",
                path=path[:200],
                ip=request.META.get("REMOTE_ADDR", ""),
                ok=response.status_code != 403,
                detail=f"ответ {response.status_code}",
            )
        return response


class IdleSessionMiddleware:
    """Закрывает сеанс, если запросов не было тридцать минут."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            now = timezone.now().timestamp()
            last = request.session.get("last_seen")
            if last is not None and now - float(last) > IDLE_SECONDS:
                user = request.user
                AuditEvent.objects.create(
                    user=user,
                    username=user.username,
                    action="idle",
                    path=request.path[:200],
                    ip=request.META.get("REMOTE_ADDR", ""),
                    ok=True,
                    detail="сеанс закрыт из-за бездействия",
                )
                logout(request)
                return redirect("/login/?idle=1")
            request.session["last_seen"] = now
        return self.get_response(request)
