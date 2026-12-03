"""На время техработ покупатель видит экран вместо страниц магазина."""

from django.shortcuts import render

from .maintenance import current_window, window_is_open, window_label


OPEN_PREFIXES = ("/login/", "/logout/", "/static/", "/media/", "/hooks/", "/robots.txt")


def staff_on_duty(user):
    """Администратор и менеджер заходят в магазин и во время работ."""
    if not user.is_authenticated:
        return False
    profile = getattr(user, "profile", None)
    return bool(profile and profile.role in ("admin", "manager"))


class MaintenanceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        row = current_window()
        path = request.path
        closed = row and window_is_open(row)
        skipped = path.startswith(OPEN_PREFIXES) or staff_on_duty(request.user)
        if closed and not skipped:
            return render(
                request,
                "shop/maintenance.html",
                {"maintenance_when": window_label(row)},
            )
        return self.get_response(request)
