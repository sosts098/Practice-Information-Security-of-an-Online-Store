"""Пишу в журнал запросы к кабинету и панели, чтобы потом было что смотреть."""

from .models import AuditEvent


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
                detail=f"код {response.status_code}",
            )
        return response
