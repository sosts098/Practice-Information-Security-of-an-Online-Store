"""Проверяю, что гость не видит панель, а заказ покупателя создаётся."""

from django.contrib.auth.models import User
from django.test import Client, TestCase

from shop.models import Category, Order, Product, Profile


class ShopTests(TestCase):
    def setUp(self):
        cat = Category.objects.create(name="Масла", slug="motornye-masla", description="тест")
        Product.objects.create(
            category=cat, name="Масло тест", slug="maslo-test", price="1000", description="канистра"
        )
        self.buyer = User.objects.create_user("buyer2", password="Parol-Buyer-26")
        Profile.objects.create(user=self.buyer, role="buyer")
        self.admin = User.objects.create_user("admin2", password="Parol-Admin-26")
        Profile.objects.create(user=self.admin, role="admin")

    def test_home_open(self):
        response = Client().get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Лукьянов Александр Дмитриевич")

    def test_guest_panel_closed(self):
        response = Client().get("/panel/")
        self.assertEqual(response.status_code, 302)

    def test_buyer_panel_forbidden(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        response = client.get("/panel/")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "не для вашей роли", status_code=403)
        self.assertNotContains(response, "Версия 1.0.0", status_code=403)

    def test_admin_sees_version(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        response = client.get("/panel/")
        self.assertContains(response, "Версия 1.0.0")
        home = client.get("/")
        self.assertNotContains(home, "Версия 1.0.0")
        manager = User.objects.create_user("manager2", password="Parol-Manager-26")
        Profile.objects.create(user=manager, role="manager")
        other = Client()
        other.login(username="manager2", password="Parol-Manager-26")
        orders = other.get("/manager/zakazy/")
        self.assertContains(orders, "Версия 1.0.0")

    def test_order_without_address_keeps_cart(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/maslo-test/")
        response = client.post("/cart/order/", {"phone": "", "address": "", "comment": ""}, follow=True)
        self.assertContains(response, "Заполните телефон и адрес")
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 0)

    def test_order_flow(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/maslo-test/")
        response = client.post("/cart/order/", {"phone": "89990001122", "address": "Малыгина 20", "comment": ""})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 1)

    def test_bad_login_written(self):
        Client().post("/login/", {"username": "buyer2", "password": "net"})
        from isms.models import AuditEvent
        self.assertTrue(AuditEvent.objects.filter(action="login", ok=False).exists())
