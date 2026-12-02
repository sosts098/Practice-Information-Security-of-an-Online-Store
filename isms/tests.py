"""Проверяю, что десять ошибок входа поднимают инцидент, а обычный заказ — нет."""

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from isms.anomaly import check_big_order, check_failed_logins
from isms.models import AuditEvent, Incident, RiskItem
from shop.models import Category, Order, Product, Profile


class AnomalyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("pokup", password="Parol-Buyer-26")
        Profile.objects.create(user=self.user, role="buyer")
        cat = Category.objects.create(name="Масла", slug="masla-test")
        self.product = Product.objects.create(
            category=cat, name="Канистра", slug="kanistra", price="1000", description="масло"
        )

    def test_nine_fails_no_incident(self):
        for _ in range(9):
            AuditEvent.objects.create(username="pokup", action="login", ok=False, ip="127.0.0.1")
        self.assertIsNone(check_failed_logins("pokup", "127.0.0.1"))
        self.assertEqual(Incident.objects.count(), 0)

    def test_ten_fails_open_incident(self):
        for _ in range(10):
            AuditEvent.objects.create(username="pokup", action="login", ok=False, ip="10.0.0.8")
        incident = check_failed_logins("pokup", "10.0.0.8")
        self.assertIsNotNone(incident)
        self.assertEqual(incident.level, "high")
        again = check_failed_logins("pokup", "10.0.0.8")
        self.assertIsNone(again)

    def test_password_risk_names_pause(self):
        call_command("zapolnit")
        item = RiskItem.objects.get(threat="Подбор пароля")
        self.assertEqual(item.control, "Десять ошибок закрывают вход на 5 минут.")

    def test_small_order_quiet(self):
        order = Order.objects.create(
            user=self.user, number="AR-SMALL1", phone="8999", address="Москва", total=4900
        )
        self.assertIsNone(check_big_order(order))

    def test_big_order_incident(self):
        order = Order.objects.create(
            user=self.user, number="AR-BIG001", phone="8999", address="Москва", total=51000
        )
        incident = check_big_order(order)
        self.assertEqual(incident.source, "анализ заказов")
