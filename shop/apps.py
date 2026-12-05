import sys

from django.apps import AppConfig


class ShopConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "shop"

    def ready(self):
        """Если мероприятия ещё нет в базе, кладу мерч, курсы и мероприятия. Пароли не меняю."""
        if any(cmd in sys.argv for cmd in ("test", "migrate", "makemigrations", "collectstatic")):
            return
        from django.core.management import call_command
        from django.db.utils import OperationalError, ProgrammingError

        from shop.models import Product

        try:
            missing = not Product.objects.filter(slug="den-otkrytyh").exists()
        except (OperationalError, ProgrammingError):
            return
        if missing:
            call_command("zapolnit", katalog=True)
