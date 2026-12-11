"""Проверяю, что гость не видит панель, а заказ покупателя создаётся."""

from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
import hashlib
import hmac
import json
import os
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.test import Client, TestCase

from shop.models import CartItem, Category, Order, OrderLine, Product, ProductVolume, Profile


class ShopTests(TestCase):
    def setUp(self):
        cat = Category.objects.create(name="Толстовки", slug="tolstovki", description="тест")
        Product.objects.create(
            category=cat, name="Толстовка МУИВ", slug="tolstovka-test", price="1000", description="размер M"
        )
        self.buyer = User.objects.create_user("buyer2", password="Parol-Buyer-26")
        Profile.objects.create(user=self.buyer, role="buyer")
        self.admin = User.objects.create_user("admin2", password="Parol-Admin-26")
        Profile.objects.create(user=self.admin, role="admin")

    def test_policy_dialog_sits_on_the_home(self):
        home = Client().get("/")
        self.assertContains(home, 'id="policy-box"')
        self.assertContains(home, 'class="policy-open"')
        self.assertContains(home, "магазином МУИВ")
        self.assertNotContains(home, "ИП Лукьянов")
        register = Client().get("/registraciya/")
        self.assertContains(register, 'class="policy-open"')

    def test_privacy_names_this_shop(self):
        response = Client().get("/pdn/")
        self.assertContains(response, "магазином МУИВ")
        self.assertContains(response, "форму обратной связи на странице контактов")
        self.assertContains(response, "152-ФЗ")
        self.assertContains(response, "https://0alexlumin0.pythonanywhere.com/pdn/")
        self.assertNotContains(response, "ИП Лукьянов")
        self.assertNotContains(response, "pythonanywhere.com/cart/")

    def test_buyer_texts_skip_catalog_notes(self):
        from shop.goods_text import TEXTS

        self.assertEqual(len(TEXTS), 9)
        blob = " ".join(TEXTS.values())
        self.assertNotIn("Беру его", blob)
        self.assertNotIn("Держу отдельный", blob)
        self.assertIn("Размер", blob)

    def test_home_open(self):
        response = Client().get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Лукьянов Александр Дмитриевич")

    def test_header_search_opens_catalog(self):
        home = Client().get("/")
        self.assertContains(home, 'action="/catalog/"')
        self.assertContains(home, 'name="q"')
        self.assertContains(home, "Корзина")
        self.assertContains(home, "img/logo.svg")
        self.assertContains(home, 'rel="icon"')
        self.assertContains(home, "Магазин МУИВ")
        self.assertContains(home, 'class="catalog-btn"')
        for label in (
            "Главная",
            "Каталог",
            "Мерч",
            "Толстовки",
            "Канцелярия",
            "Курсы",
            "Мероприятия",
            "О кафедре",
            "Доставка",
            "Статьи",
            "Отзывы",
            "Контакты",
        ):
            self.assertContains(home, f">{label}<")
        found = Client().get("/catalog/", {"q": "Толстовка"})
        self.assertContains(found, "Толстовка МУИВ")
        folded = Client().get("/catalog/", {"q": "муив"})
        self.assertContains(folded, "Толстовка МУИВ")
        missed = Client().get("/catalog/", {"q": "скважина"})
        self.assertContains(missed, "Ничего не найдено.")
        self.assertNotContains(missed, "Толстовка МУИВ")

    def test_register_without_consent_creates_nobody(self):
        response = Client().post(
            "/registraciya/",
            {"username": "bez", "password": "parol26", "name": "Иван", "phone": "89162454524"},
            follow=True,
        )
        self.assertContains(response, "Нужно согласие на обработку персональных данных.")
        self.assertFalse(User.objects.filter(username="bez").exists())

    def test_idle_session_sends_to_login(self):
        import time

        from isms.models import AuditEvent

        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        session = client.session
        session["last_seen"] = time.time() - 31 * 60
        session.save()
        response = client.get("/kabinet/")
        self.assertRedirects(response, "/login/?idle=1")
        page = client.get("/login/?idle=1")
        self.assertContains(page, "Сеанс закрыт из-за бездействия.")
        self.assertTrue(AuditEvent.objects.filter(username="buyer2", action="idle").exists())

    def test_wrong_old_password_is_kept(self):
        from isms.models import AuditEvent

        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        page = client.post(
            "/kabinet/parol/",
            {"old": "chuzhoy", "new": "Novyy-26", "again": "Novyy-26"},
            follow=True,
        )
        self.assertContains(page, "Старый пароль не подошёл.")
        self.buyer.refresh_from_db()
        self.assertTrue(self.buyer.check_password("Parol-Buyer-26"))
        event = AuditEvent.objects.filter(username="buyer2", action="password").latest("pk")
        self.assertFalse(event.ok)
        self.assertNotIn("chuzhoy", event.detail)
        self.assertNotIn("Novyy-26", event.detail)

    def test_buyer_sees_only_own_logins(self):
        from isms.models import AuditEvent

        AuditEvent.objects.create(username="admin2", action="login", ok=True, ip="10.9.9.9", path="/login/")
        AuditEvent.objects.create(
            user=self.buyer, username="buyer2", action="login", ok=True, ip="10.2.2.2", path="/login/"
        )
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        page = client.get("/kabinet/vhody/")
        self.assertRedirects(page, "/kabinet/")
        cabinet = client.get("/kabinet/")
        self.assertNotContains(cabinet, "Мои входы")
        self.assertNotContains(cabinet, "10.2.2.2")
        self.assertNotContains(cabinet, "10.9.9.9")
        self.assertContains(cabinet, "Вы вошли как buyer2.")
        self.assertNotContains(cabinet, "buyer,")
        self.assertNotContains(cabinet, "роль:")

    def test_login_shows_previous_entry(self):
        from isms.models import AuditEvent

        AuditEvent.objects.create(
            user=self.buyer, username="buyer2", action="login", ok=True, ip="10.1.1.1", path="/login/"
        )
        client = Client()
        response = client.post("/login/", {"username": "buyer2", "password": "Parol-Buyer-26"}, follow=True)
        self.assertContains(response, "Вход выполнен.")
        self.assertNotContains(response, "Прошлый вход:")
        cabinet = client.get("/kabinet/")
        self.assertNotContains(cabinet, "10.1.1.1")

    def test_first_login_has_no_previous_entry(self):
        person = User.objects.create_user("fresh1", password="Parol-Buyer-26")
        Profile.objects.create(user=person, role="buyer")
        client = Client()
        response = client.post("/login/", {"username": "fresh1", "password": "Parol-Buyer-26"}, follow=True)
        self.assertContains(response, "Вход выполнен.")
        self.assertNotContains(response, "Первый вход.")

    def test_security_page_is_closed_for_the_buyer(self):
        home = Client().get("/")
        self.assertNotContains(home, ">Безопасность<")
        self.assertNotContains(home, 'href="/bezopasnost/"')
        page = Client().get("/bezopasnost/")
        self.assertRedirects(page, "/")
        login = Client().get("/login/")
        self.assertContains(login, "Входы записываются. Десять ошибок закрывают логин на 5 минут.")

    def test_home_banner_keeps_shop_texts(self):
        home = Client().get("/")
        self.assertContains(home, "Мерч, курсы и мероприятия")
        self.assertContains(home, "Толстовка, блокнот и кружка")
        self.assertContains(home, "Мероприятия")
        self.assertContains(home, "2-й Кожуховский проезд, д. 12, стр. 1")
        self.assertContains(home, 'class="hero"')
        self.assertContains(home, 'class="hero-photo"')
        self.assertContains(home, "img/campus/korpus.webp")
        self.assertContains(home, 'class="facts"')

    def test_product_card_shows_price_and_cart(self):
        page = Client().get("/tovar/tolstovka-test/")
        self.assertContains(page, "В корзину")
        self.assertContains(page, "В наличии")
        self.assertContains(page, "О товаре")
        self.assertContains(page, 'class="price"')
        self.assertContains(page, 'class="buy-box"')
        self.assertContains(page, "Самовывоз: 2-й Кожуховский проезд, д. 12, стр. 1")
        self.assertContains(page, "img/goods/tolstovka-test.svg")
        catalog = Client().get("/catalog/")
        self.assertContains(catalog, "В корзину")
        self.assertContains(catalog, "Толстовка МУИВ")
        self.assertContains(catalog, 'class="card-photo"')
        self.assertContains(catalog, "img/goods/tolstovka-test.svg")
        Product.objects.create(
            category=Category.objects.get(slug="tolstovki"),
            name="Толстовка кафедры",
            slug="tolstovka-kafedra",
            price="2500",
            description="размер",
        )
        shown = Client().get("/tovar/tolstovka-kafedra/")
        self.assertContains(shown, "img/goods/tolstovka.svg")
        self.assertNotContains(shown, "img/goods/tolstovka-kafedra.svg")

    def test_pack_choice_sets_cart_price(self):
        cat = Category.objects.get(slug="tolstovki")
        item = Product.objects.create(
            category=cat, name="Толстовка фасовка", slug="tolstovka-pack", price="4900", volume="XL", description="размер"
        )
        ProductVolume.objects.create(product=item, label="XL", price="4900", old_price="5100", in_stock=True, sort=1)
        small = ProductVolume.objects.create(product=item, label="M", price="1200", in_stock=True, sort=2)
        gone = ProductVolume.objects.create(product=item, label="S", price="3000", in_stock=False, sort=3)
        page = Client().get("/tovar/tolstovka-pack/")
        self.assertContains(page, "1200")
        self.assertContains(page, "4900")
        self.assertContains(page, 'name="volume_id"')
        self.assertNotContains(Client().get("/tovar/tolstovka-test/"), 'name="volume_id"')
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        added = client.post(f"/cart/add/{item.slug}/", {"volume_id": str(small.pk)}, follow=True)
        self.assertContains(added, "Товар добавлен в корзину.")
        self.assertContains(added, "M")
        self.assertContains(added, "1200")
        row = CartItem.objects.get(user=self.buyer, product=item)
        self.assertEqual(row.volume_id, small.pk)
        self.assertEqual(row.unit_price(), Decimal("1200"))
        blocked = client.post(f"/cart/add/{item.slug}/", {"volume_id": str(gone.pk)}, follow=True)
        self.assertContains(blocked, "Этого товара нет в наличии.")
        self.assertEqual(CartItem.objects.filter(user=self.buyer, product=item).count(), 1)

    def test_admin_saves_pack(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        item = Product.objects.get(slug="tolstovka-test")
        saved = client.post(
            "/panel/tovary/",
            {"action": "volume_add", "product_id": item.pk, "label": "XL", "price": "2100", "old_price": "2500", "in_stock": "on"},
            follow=True,
        )
        self.assertContains(saved, "Изменения сохранены.")
        item.refresh_from_db()
        self.assertEqual(item.price, Decimal("2100.00"))
        self.assertEqual(item.volume, "XL")
        self.assertEqual(item.volumes.count(), 1)

    def test_shop_texts_without_first_person(self):
        about = Client().get("/o-kompanii/")
        self.assertContains(about, "Магазин МУИВ")
        self.assertContains(about, "2-й Кожуховский проезд, д. 12, стр. 1")
        self.assertNotContains(about, "ИП Лукьянов")
        self.assertNotContains(about, "я собрал")
        delivery = Client().get("/dostavka/")
        self.assertContains(delivery, "Сумма заказа не ограничена")
        self.assertNotContains(delivery, "50 000")
        policy = Client().get("/pdn/")
        self.assertContains(policy, "При входе в журнал записываются логин, результат проверки пароля и IP")

    def test_guest_panel_closed(self):
        response = Client().get("/panel/")
        self.assertEqual(response.status_code, 302)

    def test_buyer_panel_forbidden(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        response = client.get("/panel/")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Недостаточно прав для этой страницы", status_code=403)
        self.assertNotContains(response, f"Версия {settings.PRODUCT_VERSION}", status_code=403)

    def test_admin_sees_version(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        response = client.get("/panel/")
        self.assertContains(response, f"Версия {settings.PRODUCT_VERSION}")
        self.assertContains(response, "На сайт")
        self.assertNotContains(response, "aria-label=\"Меню\"")
        self.assertNotContains(response, 'class="tabbar"')
        self.assertNotContains(response, 'class="finder"')
        self.assertContains(response, "Десять ошибок закрывают логин на 5 минут")
        self.assertContains(response, "Нет в наличии: 0")
        self.assertContains(response, "Новых заказов: 0")
        home = client.get("/")
        self.assertNotContains(home, f"Версия {settings.PRODUCT_VERSION}")
        manager = User.objects.create_user("manager2", password="Parol-Manager-26")
        Profile.objects.create(user=manager, role="manager")
        other = Client()
        other.login(username="manager2", password="Parol-Manager-26")
        orders = other.get("/manager/zakazy/")
        self.assertContains(orders, f"Версия {settings.PRODUCT_VERSION}")
        self.assertContains(orders, "aria-label=\"Меню\"")
        quiet = client.get("/manager/zakazy/")
        self.assertNotContains(quiet, "aria-label=\"Меню\"")
        self.assertContains(quiet, "На сайт")

    def test_roles_open_own_pages(self):
        guard = User.objects.create_user("security2", password="Parol-Manager-26")
        Profile.objects.create(user=guard, role="security")
        security = Client()
        security.login(username="security2", password="Parol-Manager-26")
        incidents = security.get("/panel/incidenty/")
        self.assertContains(incidents, "Инциденты")
        self.assertContains(incidents, "Журнал")
        self.assertContains(incidents, "Риски")
        self.assertNotContains(incidents, "Витрина")
        self.assertNotContains(incidents, "Пользователи")
        self.assertEqual(security.get("/panel/tovary/").status_code, 403)
        self.assertEqual(security.get("/panel/aktivnost/").status_code, 403)
        clerk = User.objects.create_user("manager6", password="Parol-Manager-26")
        Profile.objects.create(user=clerk, role="manager")
        manager = Client()
        manager.login(username="manager6", password="Parol-Manager-26")
        purchases = manager.get("/manager/pokupki/")
        self.assertContains(purchases, "Доля отгруженных")
        self.assertContains(purchases, "Что покупают")
        self.assertEqual(manager.get("/panel/incidenty/").status_code, 403)
        self.assertEqual(manager.get("/panel/").status_code, 403)
        self.assertContains(manager.get("/kabinet/"), "Менеджер")
        self.assertNotContains(manager.get("/kabinet/"), "роль: manager")

    def test_four_errors_do_not_close_login(self):
        client = Client()
        left = ["9 попыток", "8 попыток", "7 попыток", "6 попыток"]
        for phrase in left:
            response = client.post("/login/", {"username": "buyer2", "password": "net"})
            self.assertContains(response, "Неверный пароль")
            self.assertContains(response, phrase)
            self.assertContains(response, "buyer2")
            self.assertNotContains(response, "Превышено количество попыток")
        response = client.post("/login/", {"username": "buyer2", "password": "Parol-Buyer-26"})
        self.assertEqual(response.status_code, 302)

    def test_tenth_error_closes_login(self):
        client = Client()
        response = None
        for _ in range(10):
            response = client.post("/login/", {"username": "buyer2", "password": "net"})
        self.assertContains(response, "Превышено количество попыток")
        self.assertContains(response, "Попробуйте снова через")
        self.assertContains(response, "disabled")
        self.assertNotContains(response, "Неверный пароль")
        response = client.post("/login/", {"username": "buyer2", "password": "Parol-Buyer-26"})
        self.assertContains(response, "Превышено количество попыток")
        self.assertNotIn("_auth_user_id", client.session)

    def test_order_without_address_keeps_cart(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/tolstovka-test/")
        response = client.post("/cart/order/", {"phone": "", "address": "", "comment": ""}, follow=True)
        self.assertContains(response, "Укажите телефон и адрес. Товары в корзине сохранятся.")
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 0)

    def test_order_flow(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/tolstovka-test/")
        response = client.post(
            "/cart/order/",
            {"phone": "89990001122", "address": "2-й Кожуховский проезд, д. 12", "comment": "", "consent": "1"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 1)

    def test_formatted_phone_places_order(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/tolstovka-test/")
        response = client.post(
            "/cart/order/",
            {
                "phone": "+7 (123) 456-78-90",
                "address": "луна",
                "comment": "повседневных задач, завершая многовековой путь",
                "consent": "1",
            },
        )
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get(user=self.buyer)
        self.assertEqual(order.phone, "+7 (123) 456-78-90")
        self.assertEqual(order.address, "луна")
        self.assertEqual(CartItem.objects.filter(user=self.buyer).count(), 0)

    def test_order_error_keeps_typed_address(self):
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        client.post("/cart/add/tolstovka-test/")
        response = client.post(
            "/cart/order/",
            {"phone": "", "address": "луна", "comment": "забрать вечером", "consent": "1"},
            follow=True,
        )
        self.assertContains(response, "Укажите телефон и адрес. Товары в корзине сохранятся.")
        self.assertContains(response, "луна")
        self.assertContains(response, "забрать вечером")
        self.assertContains(response, "novalidate")
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 0)

    def test_panel_saves_price(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        product = Product.objects.get(slug="tolstovka-test")
        response = client.post("/panel/tovary/", {"product_id": product.pk, "price": "777"}, follow=True)
        self.assertContains(response, "Цена сохранена")
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal("777.00"))
        catalog = client.get("/catalog/tolstovki/")
        self.assertContains(catalog, "777")

    def test_panel_saves_stock(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        product = Product.objects.get(slug="tolstovka-test")
        client.post("/panel/tovary/", {"product_id": product.pk, "price": "1000"})
        product.refresh_from_db()
        self.assertFalse(product.in_stock)
        home = client.get("/panel/")
        self.assertContains(home, "Нет в наличии: 1")
        page = client.get("/panel/tovary/")
        self.assertContains(page, "нет")
        client.post("/panel/tovary/", {"product_id": product.pk, "price": "1000", "in_stock": "on"})
        product.refresh_from_db()
        self.assertTrue(product.in_stock)
        page = client.get("/panel/tovary/")
        self.assertContains(page, "в наличии")

    def test_panel_saves_description_and_photo(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        product = Product.objects.get(slug="tolstovka-test")
        client.post(
            "/panel/tovary/",
            {"product_id": product.pk, "price": "1000", "description": "Новый текст карточки"},
        )
        product.refresh_from_db()
        self.assertEqual(product.description, "Новый текст карточки")
        client.post("/panel/tovary/", {"product_id": product.pk, "price": "1100"})
        product.refresh_from_db()
        self.assertEqual(product.description, "Новый текст карточки")
        picture = SimpleUploadedFile("can.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        client.post(
            "/panel/tovary/",
            {"product_id": product.pk, "price": "1100", "description": "Новый текст карточки", "photo": picture},
        )
        self.assertEqual(product.images.count(), 1)
        again = SimpleUploadedFile("can2.png", b"\x89PNG\r\n\x1a\nxx", content_type="image/png")
        client.post(
            "/panel/tovary/",
            {"product_id": product.pk, "price": "1100", "description": "Новый текст карточки", "photo": again},
        )
        self.assertEqual(product.images.count(), 1)
        page = Client().get("/tovar/tolstovka-test/")
        self.assertContains(page, "Новый текст карточки")
        self.assertContains(page, product.images.first().image.url)

    def test_vitrina_changes_home_and_section(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        client.post(
            "/panel/vitrina/",
            {"face": "1", "title": "Новый баннер кафедры", "lead": "Мерч и запись на курсы"},
        )
        home = Client().get("/")
        self.assertContains(home, "Новый баннер кафедры")
        self.assertContains(home, "Мерч и запись на курсы")
        self.assertContains(home, "img/campus/korpus.webp")
        section = Category.objects.get(slug="tolstovki")
        picture = SimpleUploadedFile("razdel.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
        client.post(
            "/panel/vitrina/",
            {
                "category_id": section.pk,
                "name": "Толстовки кафедры",
                "description": "Размеры S, M, L и XL",
                "image": picture,
            },
        )
        page = Client().get("/catalog/tolstovki/")
        self.assertContains(page, "Размеры S, M, L и XL")
        section.refresh_from_db()
        self.assertContains(page, section.image.url)

    def test_new_product_form_below_list(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        text = client.get("/panel/tovary/").content.decode()
        self.assertLess(text.find("Название"), text.find("Новая позиция"))

    def test_panel_order_shows_lines(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        empty = client.get("/panel/zakazy/")
        self.assertContains(empty, "Заказов пока нет")
        product = Product.objects.get(slug="tolstovka-test")
        order = Order.objects.create(
            user=self.buyer, number="AR-LINE1", phone="89990001122", address="2-й Кожуховский проезд, д. 12", total=2000
        )
        OrderLine.objects.create(order=order, product=product, title="Толстовка МУИВ", price=1000, qty=2)
        response = client.get("/panel/zakazy/")
        self.assertContains(response, "AR-LINE1")
        self.assertContains(response, "Толстовка МУИВ")
        self.assertContains(response, "2-й Кожуховский проезд, д. 12")
        home = client.get("/panel/")
        self.assertContains(home, "Новых заказов: 1")

    def test_panel_changes_order_status(self):
        product = Product.objects.get(slug="tolstovka-test")
        order = Order.objects.create(
            user=self.buyer, number="AR-STAT1", phone="89990001122", address="2-й Кожуховский проезд, д. 12", total=1000
        )
        OrderLine.objects.create(order=order, product=product, title="Толстовка МУИВ", price=1000, qty=1)
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        response = client.post("/panel/zakazy/", {"order_id": order.pk, "status": "work"}, follow=True)
        self.assertContains(response, "Статус заказа изменён")
        order.refresh_from_db()
        self.assertEqual(order.status, "work")
        buyer = Client()
        buyer.login(username="buyer2", password="Parol-Buyer-26")
        cabinet = buyer.get(f"/kabinet/zakaz/{order.pk}/")
        self.assertContains(cabinet, "Менеджер собирает заказ")
        home = client.get("/panel/")
        self.assertContains(home, "Новых заказов: 0")

    def test_register_saves_buyer_and_takes_cart(self):
        client = Client()
        client.post("/cart/add/tolstovka-test/")
        response = client.post(
            "/registraciya/",
            {"username": "novyy", "password": "parol26", "name": "Иван", "phone": "89162454524", "consent": "1"},
        )
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="novyy")
        self.assertEqual(user.first_name, "Иван")
        self.assertEqual(user.profile.phone, "89162454524")
        self.assertEqual(user.profile.role, "buyer")
        self.assertTrue(user.check_password("parol26"))
        self.assertEqual(CartItem.objects.filter(user=user, product__slug="tolstovka-test").count(), 1)
        self.assertNotIn("guest_cart", client.session)

    def test_login_takes_guest_cart(self):
        client = Client()
        client.post("/cart/add/tolstovka-test/")
        response = client.post("/login/", {"username": "buyer2", "password": "Parol-Buyer-26"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(CartItem.objects.filter(user=self.buyer, product__slug="tolstovka-test").count(), 1)
        self.assertNotIn("guest_cart", client.session)

    def test_env_file_sets_database_name(self):
        import tempfile
        from pathlib import Path

        from config.settings import apply_env_file

        folder = Path(tempfile.mkdtemp())
        path = folder / ".env"
        path.write_text(
            "POSTGRES_HOST=127.0.0.1\nPOSTGRES_DB=muiv_magazin\nPOSTGRES_USER=muiv_magazin\n",
            encoding="utf-8",
        )
        env = {"POSTGRES_HOST": "already"}
        apply_env_file(path, env)
        self.assertEqual(env["POSTGRES_HOST"], "already")
        self.assertEqual(env["POSTGRES_DB"], "muiv_magazin")
        self.assertEqual(env["POSTGRES_USER"], "muiv_magazin")

    def test_database_reads_host_or_stays_on_file(self):
        from config.settings import database_settings

        plain = database_settings({}, settings.BASE_DIR)
        self.assertEqual(plain["default"]["ENGINE"], "django.db.backends.sqlite3")
        remote = database_settings(
            {
                "POSTGRES_HOST": "127.0.0.1",
                "POSTGRES_PORT": "5432",
                "POSTGRES_DB": "muiv_magazin",
                "POSTGRES_USER": "shop",
                "POSTGRES_PASSWORD": "from-env",
            },
            settings.BASE_DIR,
        )
        self.assertEqual(remote["default"]["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(remote["default"]["HOST"], "127.0.0.1")
        self.assertEqual(remote["default"]["PORT"], "5432")
        self.assertEqual(remote["default"]["NAME"], "muiv_magazin")
        self.assertEqual(remote["default"]["USER"], "shop")
        self.assertEqual(remote["default"]["PASSWORD"], "from-env")
        self.assertIn("muiv_magazin", str(settings.DATABASES["default"]["NAME"]))
        self.assertEqual(settings.DATABASES["default"]["HOST"], "127.0.0.1")
        self.assertEqual(settings.DATABASES["default"]["PORT"], "5432")
        self.assertEqual(settings.DATABASES["default"]["USER"], "muiv_magazin")

    def test_guest_order_keeps_name(self):
        from io import BytesIO

        from docx import Document
        from openpyxl import load_workbook

        from isms.models import AuditEvent
        from shop.exports import order_docx, order_xlsx

        client = Client()
        client.post("/cart/add/tolstovka-test/")
        kept = client.post(
            "/cart/order/",
            {"name": "", "phone": "", "address": "", "comment": ""},
            follow=True,
        )
        self.assertContains(kept, "Укажите имя, телефон и адрес")
        self.assertIn("guest_cart", client.session)
        self.assertEqual(Order.objects.count(), 0)
        response = client.post(
            "/cart/order/",
            {"name": "Пётр", "phone": "89162454524", "address": "2-й Кожуховский проезд, д. 12", "comment": "", "consent": "1"},
        )
        self.assertEqual(response.status_code, 302)
        order = Order.objects.get()
        self.assertIsNone(order.user)
        self.assertEqual(order.buyer_name, "Пётр")
        self.assertEqual(order.lines.count(), 1)
        self.assertNotIn("guest_cart", client.session)
        done = client.get("/cart/gotovo/")
        self.assertContains(done, order.number)
        self.assertContains(done, "Пётр")
        event = AuditEvent.objects.get(action="order")
        self.assertIsNone(event.user)
        self.assertEqual(event.username, "Пётр")
        self.assertFalse(AuditEvent.objects.filter(action="login").exists())
        buyer = Client()
        buyer.login(username="buyer2", password="Parol-Buyer-26")
        cabinet = buyer.get("/kabinet/zakazy/")
        self.assertNotContains(cabinet, order.number)
        staff = Client()
        staff.login(username="admin2", password="Parol-Admin-26")
        self.assertContains(staff.get("/panel/zakazy/"), "Пётр")
        self.assertContains(staff.get("/manager/zakazy/"), "Пётр")
        sheet = load_workbook(BytesIO(order_xlsx(order).content)).active
        self.assertEqual(sheet["B2"].value, "Пётр")
        doc = Document(BytesIO(order_docx(order).content))
        sheet_text = "\n".join(p.text for p in doc.paragraphs)
        self.assertIn("Пётр", sheet_text)
        self.assertIn("Магазин МУИВ.", sheet_text)
        self.assertNotIn("ИП Лукьянов", sheet_text)

    def test_cart_layout_qty_and_order_fields(self):
        guest = Client()
        empty = guest.get("/cart/")
        self.assertContains(empty, "Войдите или зарегистрируйтесь")
        self.assertContains(empty, "Корзина пуста.")
        self.assertNotContains(empty, "Оформить заказ")
        self.assertNotContains(empty, "Промокод")
        guest.post("/cart/add/tolstovka-test/")
        product = Product.objects.get(slug="tolstovka-test")
        page = guest.get("/cart/")
        self.assertContains(page, "Вход или регистрация")
        self.assertContains(page, "/login/")
        self.assertContains(page, "Телефон")
        self.assertContains(page, "Адрес")
        self.assertContains(page, "Согласен")
        self.assertContains(page, "Оформить заказ")
        self.assertContains(page, 'name="qty" value="2"')
        self.assertContains(page, "Удалить")
        self.assertNotContains(page, "Промокод")
        missing = guest.post(
            "/cart/order/",
            {"name": "", "phone": "", "address": "", "comment": ""},
            follow=True,
        )
        self.assertContains(missing, "Укажите имя, телефон и адрес.")
        quiet = guest.post(
            "/cart/order/",
            {"name": "Пётр", "phone": "89990001122", "address": "2-й Кожуховский проезд, д. 12", "comment": ""},
            follow=True,
        )
        self.assertContains(quiet, "Нужно согласие на обработку персональных данных.")
        self.assertEqual(Order.objects.count(), 0)
        guest.post("/cart/qty/", {"line": str(product.pk), "qty": "2"})
        self.assertEqual(guest.session["guest_cart"][str(product.pk)], 2)
        self.assertContains(guest.get("/cart/"), "2 товара")
        product.in_stock = False
        product.save(update_fields=["in_stock"])
        blocked = guest.post("/cart/qty/", {"line": str(product.pk), "qty": "3"}, follow=True)
        self.assertContains(blocked, "Этого товара нет в наличии.")
        self.assertEqual(guest.session["guest_cart"][str(product.pk)], 2)
        guest.post("/cart/qty/", {"line": str(product.pk), "qty": "0"})
        self.assertNotIn("guest_cart", guest.session)
        self.assertContains(guest.get("/cart/"), "Корзина пуста.")

    def test_buyer_cart_names_account_and_changes_qty(self):
        buyer = Client()
        buyer.login(username="buyer2", password="Parol-Buyer-26")
        page = buyer.get("/cart/")
        self.assertNotContains(page, "Войдите или зарегистрируйтесь")
        self.assertContains(page, "buyer2")
        self.assertContains(page, "Статус заказа будет в кабинете.")
        buyer.post("/cart/add/tolstovka-test/")
        item = CartItem.objects.get(user=self.buyer)
        buyer.post("/cart/qty/", {"line": str(item.pk), "qty": "3"})
        item.refresh_from_db()
        self.assertEqual(item.qty, 3)
        self.assertContains(buyer.get("/cart/"), "3 товара")
        buyer.post("/cart/qty/", {"line": str(item.pk), "qty": "0"})
        self.assertFalse(CartItem.objects.filter(pk=item.pk).exists())

    def test_out_of_stock_pack_does_not_grow(self):
        cat = Category.objects.get(slug="tolstovki")
        item = Product.objects.create(
            category=cat, name="Толстовка полка", slug="tolstovka-polka", price="900", volume="M", description="размер"
        )
        small = ProductVolume.objects.create(product=item, label="M", price="900", in_stock=True, sort=1)
        guest = Client()
        guest.post(f"/cart/add/{item.slug}/", {"volume_id": str(small.pk)})
        small.in_stock = False
        small.save(update_fields=["in_stock"])
        key = f"{item.pk}:{small.pk}"
        blocked = guest.post("/cart/qty/", {"line": key, "qty": "2"}, follow=True)
        self.assertContains(blocked, "Этого товара нет в наличии.")
        self.assertEqual(guest.session["guest_cart"][key], 1)
        guest.post("/cart/qty/", {"line": key, "qty": "0"})
        self.assertNotIn("guest_cart", guest.session)

    def test_guest_cart_without_account(self):
        client = Client()
        home = client.get("/")
        self.assertContains(home, "Корзина")
        page = client.get("/tovar/tolstovka-test/")
        self.assertContains(page, "/cart/add/tolstovka-test/")
        self.assertNotContains(page, "Войдите, чтобы положить")
        client.post("/cart/add/tolstovka-test/")
        cart = client.get("/cart/")
        self.assertContains(cart, "Толстовка МУИВ")
        self.assertEqual(CartItem.objects.count(), 0)
        self.assertIn("guest_cart", client.session)

    def test_guest_out_of_stock_stays_out(self):
        product = Product.objects.get(slug="tolstovka-test")
        product.in_stock = False
        product.save(update_fields=["in_stock"])
        client = Client()
        response = client.post("/cart/add/tolstovka-test/", follow=True)
        self.assertContains(response, "нет в наличии")
        self.assertNotIn("guest_cart", client.session)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_out_of_stock_stays_out_of_cart(self):
        product = Product.objects.get(slug="tolstovka-test")
        product.in_stock = False
        product.save(update_fields=["in_stock"])
        client = Client()
        client.login(username="buyer2", password="Parol-Buyer-26")
        response = client.post("/cart/add/tolstovka-test/", follow=True)
        self.assertContains(response, "нет в наличии")
        self.assertEqual(CartItem.objects.filter(user=self.buyer).count(), 0)
        product.in_stock = True
        product.save(update_fields=["in_stock"])
        client.post("/cart/add/tolstovka-test/")
        product.in_stock = False
        product.save(update_fields=["in_stock"])
        response = client.post(
            "/cart/order/",
            {"phone": "89990001122", "address": "2-й Кожуховский проезд, д. 12", "comment": ""},
            follow=True,
        )
        self.assertContains(response, "нет в наличии")
        self.assertEqual(Order.objects.filter(user=self.buyer).count(), 0)
        self.assertEqual(CartItem.objects.filter(user=self.buyer).count(), 1)

    def test_bad_login_written(self):
        Client().post("/login/", {"username": "buyer2", "password": "net"})
        from isms.models import AuditEvent
        self.assertTrue(AuditEvent.objects.filter(action="login", ok=False).exists())

    def test_site_python_skips_uwsgi(self):
        from shop import deploy

        os.environ.pop("DEPLOY_PYTHON", None)
        with patch("shop.deploy.sys.executable", "/usr/local/bin/uwsgi"):
            self.assertEqual(deploy.site_python(), "/home/0AlexLumin0/.virtualenvs/avtorazvitie/bin/python")
        with patch("shop.deploy.sys.executable", "/usr/bin/python3"):
            self.assertEqual(deploy.site_python(), "/usr/bin/python3")

    def test_deploy_hook_rejects_unsigned(self):
        os.environ["DEPLOY_TOKEN"] = "sekret-vycladki"
        try:
            response = Client().post("/hooks/deploy/", data=b"{}", content_type="application/json")
            self.assertEqual(response.status_code, 403)
        finally:
            os.environ.pop("DEPLOY_TOKEN", None)

    def test_deploy_hook_runs_on_signed_push(self):
        token = "sekret-vycladki"
        body = json.dumps({"ref": "refs/heads/master"}).encode()
        sign = "sha256=" + hmac.new(token.encode(), body, hashlib.sha256).hexdigest()
        os.environ["DEPLOY_TOKEN"] = token
        try:
            with patch("shop.deploy.refresh_site") as refresh:
                response = Client().post(
                    "/hooks/deploy/",
                    data=body,
                    content_type="application/json",
                    HTTP_X_HUB_SIGNATURE_256=sign,
                )
                self.assertEqual(response.status_code, 200)
                refresh.assert_called_once()
        finally:
            os.environ.pop("DEPLOY_TOKEN", None)

    def test_upcoming_work_shows_notice(self):
        from datetime import timedelta

        from django.utils import timezone

        from shop.models import MaintenanceWindow

        start = timezone.now() + timedelta(days=1)
        MaintenanceWindow.objects.create(starts=start, ends=start + timedelta(hours=1), note="")
        response = Client().get("/")
        label = timezone.localtime(start)
        self.assertContains(response, "Технические работы будут проводиться")
        self.assertContains(response, "Извините за неудобства.")
        self.assertContains(response, f"{label.day}")

    def test_admin_saves_maintenance_window(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        response = client.post(
            "/panel/",
            {"maintenance": "1", "starts": "2026-12-04T22:00", "ends": "2026-12-04T23:00", "note": "касса"},
            follow=True,
        )
        self.assertContains(response, "Срок технических работ сохранён.")
        from shop.models import MaintenanceWindow
        self.assertEqual(MaintenanceWindow.objects.count(), 1)
        page = client.get("/panel/")
        self.assertContains(page, "Отменить технические работы")
        cancelled = client.post("/panel/", {"maintenance_cancel": "1"}, follow=True)
        self.assertContains(cancelled, "Технические работы отменены.")
        self.assertEqual(MaintenanceWindow.objects.count(), 0)
        self.assertNotContains(Client().get("/"), "Технические работы будут проводиться")

    def test_open_window_hides_shop_from_buyer(self):
        from datetime import timedelta

        from django.utils import timezone

        from shop.models import MaintenanceWindow

        start = timezone.now() - timedelta(minutes=5)
        MaintenanceWindow.objects.create(starts=start, ends=start + timedelta(hours=1), note="")
        guest = Client().get("/")
        self.assertContains(guest, "Извините за неудобства.")
        self.assertContains(Client().get("/robots.txt"), "Disallow: /panel/")
        self.assertNotContains(guest, "Хиты")
        self.assertContains(Client().get("/login/"), "Пароль")
        buyer = Client()
        buyer.login(username="buyer2", password="Parol-Buyer-26")
        self.assertNotContains(buyer.get("/kabinet/"), "Мои заказы")
        admin = Client()
        admin.login(username="admin2", password="Parol-Admin-26")
        self.assertContains(admin.get("/"), "Хиты")

    def test_manager_sees_order_counts(self):
        Order.objects.create(
            user=self.buyer, number="AR-MGR01", phone="89990001122", address="2-й Кожуховский проезд, д. 12", total=1000
        )
        manager = User.objects.create_user("manager3", password="Parol-Manager-26")
        Profile.objects.create(user=manager, role="manager")
        client = Client()
        client.login(username="manager3", password="Parol-Manager-26")
        page = client.get("/manager/zakazy/")
        self.assertContains(page, "AR-MGR01")
        self.assertContains(page, 'class="pill status-new"')
        self.assertContains(page, ">Новый<")
        self.assertContains(page, ">1<")

    def test_manager_requests_table(self):
        from shop.models import ContactRequest

        ContactRequest.objects.create(name="Анна", phone="89162454524", email="anna@example.com", text="Нужен размер M")
        manager = User.objects.create_user("manager4", password="Parol-Manager-26")
        Profile.objects.create(user=manager, role="manager")
        client = Client()
        client.login(username="manager4", password="Parol-Manager-26")
        page = client.get("/manager/obrashcheniya/")
        self.assertContains(page, "Анна")
        self.assertContains(page, "Нужен размер M")
        self.assertContains(page, "Новая")
        self.assertContains(page, "Отметить обработанным")

    def test_subscribe_saves_mail_once(self):
        from shop.models import Subscribe

        first = Client().post("/podpiska/", {"email": "anna@example.com", "next": "/"}, follow=True)
        self.assertContains(first, "Вы подписались на рассылку.")
        self.assertEqual(Subscribe.objects.filter(email="anna@example.com").count(), 1)
        again = Client().post("/podpiska/", {"email": "Anna@example.com", "next": "/"}, follow=True)
        self.assertContains(again, "Этот адрес уже подписан.")
        self.assertEqual(Subscribe.objects.count(), 1)
        empty = Client().post("/podpiska/", {"email": "  ", "next": "/"}, follow=True)
        self.assertContains(empty, "Укажите электронную почту.")
        home = Client().get("/")
        self.assertContains(home, "Подпишитесь и будьте в курсе новинок")
        self.assertContains(home, 'class="tabbar"')
        self.assertContains(home, "Корзина")
        self.assertContains(home, 'class="tab-menu"')
        self.assertContains(Client().get("/pdn/"), "Почту из подписки используем")
        manager = User.objects.create_user("manager5", password="Parol-Manager-26")
        Profile.objects.create(user=manager, role="manager")
        client = Client()
        client.login(username="manager5", password="Parol-Manager-26")
        page = client.get("/manager/obrashcheniya/")
        self.assertContains(page, "Подписка")
        self.assertContains(page, "anna@example.com")

    def test_panel_counts_security(self):
        from isms.models import AuditEvent, Incident

        Incident.objects.create(title="Подбор пароля", level="high", description="десять ошибок", state="open")
        AuditEvent.objects.create(username="buyer2", action="login", ok=False, detail="неверный пароль")
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        home = client.get("/panel/")
        self.assertContains(home, "Открытых: 1")
        self.assertContains(home, "Неуспешных входов: 1")
        self.assertContains(home, "Десять ошибок закрывают логин на 5 минут")
        journal = client.get("/panel/zhurnal/")
        self.assertContains(journal, "pill-bad")
        self.assertContains(journal, "неверный пароль")

    def test_users_page_shows_cards(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        response = client.get("/panel/polzovateli/")
        self.assertContains(response, "Учёток: 2")
        self.assertContains(response, "admin2")
        self.assertContains(response, "Покупатель")
        self.assertContains(response, "Администратор")

    def test_admin_creates_and_locks_users(self):
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        created = client.post(
            "/panel/polzovateli/",
            {
                "action": "create",
                "username": "clerk1",
                "password": "Parol-Buyer-26",
                "first_name": "Кладовщик",
                "email": "clerk1@example.com",
                "role": "manager",
            },
            follow=True,
        )
        self.assertContains(created, "clerk1")
        self.assertContains(created, "Кладовщик")
        self.assertContains(created, "Менеджер")
        guest = Client()
        self.assertTrue(guest.login(username="clerk1", password="Parol-Buyer-26"))
        clerk = User.objects.get(username="clerk1")
        saved = client.post(
            "/panel/polzovateli/",
            {
                "action": "save",
                "user_id": clerk.pk,
                "first_name": "Кладовщик",
                "email": "clerk1@example.com",
                "role": "buyer",
                "password": "",
            },
            follow=True,
        )
        self.assertContains(saved, "Покупатель")
        clerk.profile.refresh_from_db()
        self.assertEqual(clerk.profile.role, "buyer")
        still = Client()
        self.assertTrue(still.login(username="clerk1", password="Parol-Buyer-26"))
        client.post(
            "/panel/polzovateli/",
            {"action": "active", "user_id": clerk.pk},
            follow=True,
        )
        clerk.refresh_from_db()
        self.assertFalse(clerk.is_active)
        locked = Client()
        self.assertFalse(locked.login(username="clerk1", password="Parol-Buyer-26"))
        client.post(
            "/panel/polzovateli/",
            {"action": "active", "user_id": self.admin.pk},
            follow=True,
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        practice = User.objects.create_user("admin", password="Parol-Admin-26")
        Profile.objects.create(user=practice, role="admin")
        refused = client.post(
            "/panel/polzovateli/",
            {"action": "delete", "user_id": practice.pk},
            follow=True,
        )
        self.assertContains(refused, "Эту учётную запись нельзя удалить.")
        self.assertTrue(User.objects.filter(username="admin").exists())
        client.post(
            "/panel/polzovateli/",
            {"action": "delete", "user_id": self.admin.pk},
            follow=True,
        )
        self.assertTrue(User.objects.filter(username="admin2").exists())
        client.post("/panel/polzovateli/", {"action": "delete", "user_id": clerk.pk})
        self.assertFalse(User.objects.filter(username="clerk1").exists())
        buyer = User.objects.create_user("proverka102", password="Parol-Buyer-26", first_name="Владислав")
        Profile.objects.create(user=buyer, role="buyer")
        order = Order.objects.create(
            user=buyer, buyer_name="", number="MV-KEEP01", phone="89990001122", address="луна", total=1000
        )
        removed = client.post(
            "/panel/polzovateli/",
            {"action": "delete", "user_id": buyer.pk},
            follow=True,
        )
        self.assertContains(removed, "Учётная запись удалена.")
        self.assertFalse(User.objects.filter(username="proverka102").exists())
        order.refresh_from_db()
        self.assertIsNone(order.user_id)
        self.assertEqual(order.buyer_name, "Владислав")
        self.assertContains(client.get("/panel/zakazy/"), "MV-KEEP01")
        found = client.get("/panel/polzovateli/?name=Кладов")
        self.assertContains(found, "Никого не нашёл")

    def test_users_page_splits_by_ten(self):
        for number in range(11):
            person = User.objects.create_user(f"list{number:02d}", password="Parol-Buyer-26", first_name=f"Лист {number}")
            Profile.objects.create(user=person, role="buyer")
        client = Client()
        client.login(username="admin2", password="Parol-Admin-26")
        page1 = client.get("/panel/polzovateli/")
        page2 = client.get("/panel/polzovateli/?page=2")
        self.assertContains(page1, "Показывать строк: 10")
        self.assertContains(page1, "page=2")
        self.assertEqual(page1.content.decode().count("user-open"), 10)
        self.assertEqual(page2.content.decode().count("user-open"), 3)
        found = client.get("/panel/polzovateli/?login=admin2")
        self.assertContains(found, "admin2")
        self.assertNotContains(found, "list10")
        self.assertEqual(found.content.decode().count("user-open"), 1)

    def test_buyer_does_not_open_foreign_order(self):
        other = User.objects.create_user("other2", password="Parol-Buyer-26")
        Profile.objects.create(user=other, role="buyer")
        order = Order.objects.create(
            user=other, number="MV-OTHER1", phone="89990001122", address="другой адрес", total=1000
        )
        buyer = Client()
        buyer.login(username="buyer2", password="Parol-Buyer-26")
        page = buyer.get(f"/kabinet/zakaz/{order.pk}/")
        self.assertEqual(page.status_code, 404)
        self.assertEqual(buyer.get(f"/kabinet/zakaz/{order.pk}/xlsx/").status_code, 404)
        self.assertEqual(buyer.get(f"/kabinet/zakaz/{order.pk}/docx/").status_code, 404)

    def test_catalog_escapes_script_in_name(self):
        product = Product.objects.get(slug="tolstovka-test")
        product.name = "Толстовка <script>alert(1)</script>"
        product.save(update_fields=["name"])
        page = Client().get("/catalog/")
        self.assertContains(page, "Толстовка &lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(page, "<script>alert(1)</script>")

    def test_contact_saves_attachment(self):
        from shop.models import ContactRequest

        upload = SimpleUploadedFile("zametka.txt", b"razmer M", content_type="text/plain")
        response = Client().post(
            "/kontakty/",
            {
                "name": "Анна",
                "email": "anna@example.com",
                "phone": "89162454524",
                "text": "Нужен размер M",
                "attachment": upload,
            },
            follow=True,
        )
        self.assertContains(response, "Заявка отправлена.")
        row = ContactRequest.objects.get()
        self.assertIn("zametka", row.attachment.name)
        self.assertIn(b"razmer M", row.attachment.read())

    def test_order_post_without_csrf_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.login(username="buyer2", password="Parol-Buyer-26")
        response = client.post(
            "/cart/order/",
            {"phone": "89990001122", "address": "адрес", "comment": "", "consent": "1"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Order.objects.count(), 0)
