"""Проверки ролей. Использую их, чтобы покупатель не открыл панель."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import render

from isms.models import AuditEvent


def role_name(user):
    if not user.is_authenticated:
        return ""
    profile = getattr(user, "profile", None)
    if profile is None:
        return ""
    return profile.role


def need_roles(*roles):
    def deco(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            current = role_name(request.user)
            if current not in roles:
                AuditEvent.objects.create(
                    user=request.user,
                    username=request.user.username,
                    action="access_denied",
                    path=request.path[:200],
                    ip=request.META.get("REMOTE_ADDR", ""),
                    ok=False,
                    detail=f"роль {current}, нужно {', '.join(roles)}",
                )
                request.crumbs = [("Главная", "/"), ("Нет доступа", request.path)]
                response = render(request, "shop/forbidden.html")
                response.status_code = 403
                return response
            return view(request, *args, **kwargs)

        return wrapped

    return deco
