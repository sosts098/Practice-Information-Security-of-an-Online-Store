"""Десять ошибок входа поднимают инцидент. Заказ любой суммы инцидент не открывает."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from isms.anomaly import check_failed_logins
from isms.models import AuditEvent, Incident, RiskItem
from shop.models import Category, Order, Product, Profile


class AnomalyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("pokup", password="Parol-Buyer-26")
        Profile.objects.create(user=self.user, role="buyer")
        cat = Category.objects.create(name="Толстовки", slug="tolstovki")
        self.product = Product.objects.create(
            category=cat, name="Толстовка", slug="tolstovka-test", price="1000", description="размер M"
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

    def test_large_order_does_not_open_incident(self):
        self.product.price = 51000
        self.product.save(update_fields=["price"])
        client = Client()
        client.login(username="pokup", password="Parol-Buyer-26")
        client.post(f"/cart/add/{self.product.slug}/")
        response = client.post(
            "/cart/order/",
            {"phone": "89162454524", "address": "2-й Кожуховский проезд, д. 12", "comment": "", "consent": "1"},
        )
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertEqual(int(order.total), 51000)
        self.assertEqual(Incident.objects.count(), 0)

    def test_articles_without_first_person(self):
        from shop.models import Article

        call_command("zapolnit")
        body = " ".join(Article.objects.values_list("body", flat=True))
        for word in ("держусь", "спрашиваю", "не выкладываю", "оставляю"):
            self.assertNotIn(word, body)


class JournalTests(TestCase):
    def test_journal_shows_person_and_russian_action(self):
        admin = User.objects.create_user("adminj", password="Parol-Admin-26")
        Profile.objects.create(user=admin, role="admin")
        buyer = User.objects.create_user("buyerj", password="Parol-Buyer-26", first_name="Иван", last_name="Петров")
        Profile.objects.create(user=buyer, role="buyer")
        AuditEvent.objects.create(user=buyer, username="buyerj", action="login", ok=True, ip="10.1.1.1")
        AuditEvent.objects.create(user=buyer, username="buyerj", action="get kabinet", ok=True, detail="ответ 200")
        AuditEvent.objects.create(username="netakogo", action="login", ok=False, detail="неверный пароль")
        client = Client()
        client.login(username="adminj", password="Parol-Admin-26")
        page = client.get("/panel/zhurnal/")
        self.assertContains(page, "Вход")
        self.assertContains(page, "Покупатель")
        self.assertContains(page, "Иван Петров")
        self.assertContains(page, "Запрос кабинета")
        self.assertContains(page, "netakogo")
        self.assertNotContains(page, "get kabinet")
        self.assertNotContains(page, "Сюда пишу")
        self.assertContains(page, "ответ 200")


class ActivityTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin2", password="Parol-Admin-26")
        Profile.objects.create(user=self.admin, role="admin")
        self.buyer = User.objects.create_user("buyer9", password="Parol-Buyer-26")
        Profile.objects.create(user=self.buyer, role="buyer")
        self.quiet = User.objects.create_user("quiet1", password="Parol-Buyer-26")
        Profile.objects.create(user=self.quiet, role="buyer")

    def test_activity_counts_successful_logins(self):
        past = timezone.now() - timedelta(days=10)
        event = AuditEvent.objects.create(
            user=self.buyer, username="buyer9", action="login", ok=True, path="/login/"
        )
        AuditEvent.objects.filter(pk=event.pk).update(created=past)
        AuditEvent.objects.create(
            username="buyer9", action="login", ok=False, detail="неверный пароль"
        )
        Order.objects.create(
            user=self.buyer, number="AR-ACT1", phone="8999", address="Москва", total=1000, status="done"
        )
        Order.objects.create(
            user=self.quiet, number="AR-ACT2", phone="8999", address="Москва", total=500, status="cancel"
        )
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        page = client.get("/panel/aktivnost/")
        self.assertContains(page, "10 дней назад")
        self.assertContains(page, "не входил")
        self.assertContains(page, "Входили за 7 дней</h3>\n    <p class=\"meta\">0</p>")
        self.assertContains(page, "Входили за 30 дней</h3>\n    <p class=\"meta\">1</p>")
        self.assertContains(page, "Покупателей с заказом</h3>\n    <p class=\"meta\">1</p>")
        self.assertContains(page, "Покупателей без заказа</h3>\n    <p class=\"meta\">1</p>")
        self.assertContains(page, "10 дней назад</td>\n      <td>1</td>")
        home = client.get("/panel/")
        self.assertContains(home, "Входили за 7 дней: 0.")
        buyer = Client()
        buyer.login(username="buyer9", password="Parol-Buyer-26")
        denied = buyer.get("/panel/aktivnost/")
        self.assertEqual(denied.status_code, 403)
