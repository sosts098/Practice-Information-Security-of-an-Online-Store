"""Страницы магазина: каталог, заказ, кабинет."""

from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models import Sum
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import get_random_string
from django.views.decorators.cache import never_cache

from isms.anomaly import (
    LOGIN_FAIL_LIMIT,
    check_failed_logins,
    login_paused,
    pause_clock,
    pause_ends_at,
    recent_failed_logins,
)
from isms.models import AuditEvent, Incident
from isms.views import account_activity

from .access import need_roles, role_name
from . import basket
from .catalog_help import cart_total, goods_query, order_public_status, pieces_phrase, shop_categories, shop_products
from .exports import order_docx, order_xlsx
from .forms import AddressForm, ContactForm, OrderForm, ProductForm, ReviewForm
from .models import sync_default_pack
from .models import (
    Article,
    BuyerAddress,
    CartItem,
    Category,
    ContactRequest,
    Subscribe,
    MaintenanceWindow,
    Order,
    OrderLine,
    Product,
    ProductImage,
    ProductVolume,
    Profile,
    Storefront,
    Review,
)


def _crumbs(request, items):
    request.crumbs = [("Главная", "/")] + items


def robots(request):
    """Закрывает от поисковых роботов кабинеты и адрес выкладки."""
    lines = (
        "User-agent: *",
        "Disallow: /panel/",
        "Disallow: /manager/",
        "Disallow: /kabinet/",
        "Disallow: /hooks/",
    )
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def home(request):
    _crumbs(request, [])
    request.crumbs = [("Главная", "/")]
    goods = shop_products().filter(in_stock=True)[:8]
    face = Storefront.objects.filter(pk=1).first()
    return render(request, "shop/home.html", {"goods": goods, "face": face})


def catalog(request):
    _crumbs(request, [("Каталог", "/catalog/")])
    q = request.GET.get("q", "").strip()
    brand = request.GET.get("brand", "").strip()
    qs = goods_query(q, brand)
    return render(
        request,
        "shop/catalog.html",
        {"goods": qs, "q": q, "brand": brand, "categories": shop_categories()},
    )


EMPTY_SECTIONS = {
    "tolstovki": "Толстовки",
    "kantselyariya": "Канцелярия",
    "kursy": "Курсы",
    "meropriyatiya": "Мероприятия",
}


def category(request, slug):
    cat = Category.objects.filter(slug=slug).first()
    if cat is None and slug not in EMPTY_SECTIONS:
        raise Http404("Раздел не найден.")
    title = cat.name if cat else EMPTY_SECTIONS[slug]
    _crumbs(request, [("Каталог", "/catalog/"), (title, request.path)])
    goods = shop_products().filter(category=cat).prefetch_related("images") if cat else Product.objects.none()
    return render(request, "shop/category.html", {"cat": cat, "goods": goods, "title": title})


def merch_page(request):
    """Мерч кафедры: толстовки и канцелярия, без курсов."""
    _crumbs(request, [("Мерч", request.path)])
    goods = shop_products().filter(category__slug__in=["tolstovki", "kantselyariya"])
    return render(
        request,
        "shop/catalog.html",
        {"goods": goods, "q": "", "brand": "", "title": "Мерч", "categories": shop_categories()},
    )


def brand_page(request, brand, title):
    _crumbs(request, [(title, request.path)])
    q = request.GET.get("q", "").strip()
    goods = goods_query(q, brand)
    return render(request, "shop/catalog.html", {"goods": goods, "q": q, "brand": brand, "title": title, "categories": shop_categories()})


def product(request, slug):
    item = get_object_or_404(Product, slug=slug)
    _crumbs(request, [("Каталог", "/catalog/"), (item.category.name, f"/catalog/{item.category.slug}/"), (item.name, request.path)])
    reviews = item.reviews.filter(published=True)
    return render(request, "shop/product.html", {"item": item, "reviews": reviews, "form": ReviewForm()})


def page_about(request):
    _crumbs(request, [("О кафедре", request.path)])
    return render(request, "shop/about.html")


def page_delivery(request):
    _crumbs(request, [("Доставка", request.path)])
    return render(request, "shop/delivery.html")


def _return_path(request):
    """Куда вернуть человека после подписки: только адрес этого сайта."""
    target = request.POST.get("next", "")
    if target.startswith("/") and not target.startswith("//"):
        return target
    return "/"


def subscribe(request):
    if request.method != "POST":
        return redirect("home")
    email = request.POST.get("email", "").strip()
    back = _return_path(request)
    if not email:
        messages.error(request, "Укажите электронную почту.")
        return redirect(back)
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "Укажите электронную почту.")
        return redirect(back)
    if Subscribe.objects.filter(email__iexact=email).exists():
        messages.error(request, "Этот адрес уже подписан.")
        return redirect(back)
    Subscribe.objects.create(email=email)
    messages.success(request, "Вы подписались на рассылку.")
    return redirect(back)


def page_contacts(request):
    _crumbs(request, [("Контакты", request.path)])
    form = ContactForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Заявка отправлена. Мы перезвоним.")
        return redirect("contacts")
    return render(request, "shop/contacts.html", {"form": form})


def page_articles(request):
    _crumbs(request, [("Статьи", request.path)])
    return render(request, "shop/articles.html", {"articles": Article.objects.all()})


def page_article(request, slug):
    art = get_object_or_404(Article, slug=slug)
    _crumbs(request, [("Статьи", "/articles/"), (art.title, request.path)])
    return render(request, "shop/article.html", {"art": art})


def page_reviews(request):
    _crumbs(request, [("Отзывы", request.path)])
    form = ReviewForm(request.POST or None)
    if request.method == "POST" and form.is_valid() and request.user.is_authenticated:
        rev = form.save(commit=False)
        rev.user = request.user
        rev.save()
        messages.success(request, "Спасибо, отзыв добавлен.")
        return redirect("reviews")
    return render(request, "shop/reviews.html", {"reviews": Review.objects.filter(published=True), "form": form})


def page_privacy(request):
    _crumbs(request, [("Политика ПДн", request.path)])
    return render(request, "shop/privacy.html")


def page_security(request):
    """Страница для покупателя закрыта: меры видит сотрудник в панели."""
    return redirect("home")


def page_partners(request):
    _crumbs(request, [("Партнёрам", request.path)])
    return render(request, "shop/partners.html")


def attempts_left_phrase(left):
    """Склоняет «осталось N попыток» для сообщения на форме входа."""
    n = abs(left) % 100
    n1 = n % 10
    if n1 == 1 and n != 11:
        return f"Осталась {left} попытка."
    if 2 <= n1 <= 4 and not 12 <= n <= 14:
        return f"Осталось {left} попытки."
    return f"Осталось {left} попыток."


def render_login(request, username="", notice="", left="", ends=None):
    """Карточка входа: ошибка пароля или пауза живут в форме, не во всплывающем списке."""
    return render(
        request,
        "shop/login.html",
        {
            "login_name": username,
            "login_notice": notice,
            "login_left": left,
            "lock_until": ends.isoformat() if ends else "",
            "lock_clock": pause_clock(ends) if ends else "",
        },
    )


def user_login(request):
    _crumbs(request, [("Вход", request.path)])
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if login_paused(username):
            return render_login(request, username, "Превышено количество попыток", ends=pause_ends_at(username))
        user = authenticate(request, username=username, password=password)
        ip = request.META.get("REMOTE_ADDR", "")
        if user is None:
            AuditEvent.objects.create(username=username, action="login", ip=ip, ok=False, detail="неверный пароль", path="/login/")
            check_failed_logins(username, ip)
            if login_paused(username):
                return render_login(request, username, "Превышено количество попыток", ends=pause_ends_at(username))
            left = LOGIN_FAIL_LIMIT - recent_failed_logins(username)
            return render_login(request, username, "Неверный пароль", attempts_left_phrase(left))
        else:
            login(request, user)
            basket.take_over(request)
            AuditEvent.objects.create(user=user, username=user.username, action="login", ip=ip, ok=True, path="/login/")
            messages.success(request, "Вход выполнен.")
            role = role_name(user)
            if role == "admin":
                return redirect("panel_home")
            if role == "manager":
                return redirect("manager_orders")
            if role == "security":
                return redirect("incidents")
            return redirect("cabinet")
    notice = "Сеанс закрыт из-за бездействия." if request.GET.get("idle") else ""
    return render_login(request, notice=notice)


def user_logout(request):
    if request.user.is_authenticated:
        AuditEvent.objects.create(user=request.user, username=request.user.username, action="logout", ok=True, path="/logout/")
    logout(request)
    return redirect("home")


def user_register(request):
    _crumbs(request, [("Регистрация", request.path)])
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        if request.POST.get("consent") != "1":
            messages.error(request, "Нужно согласие на обработку персональных данных.")
        elif User.objects.filter(username=username).exists() or len(password) < 6:
            messages.error(request, "Этот логин занят или пароль короче 6 знаков.")
        else:
            user = User.objects.create_user(username=username, password=password, first_name=name)
            from .models import Profile
            Profile.objects.create(user=user, role="buyer", phone=phone)
            AuditEvent.objects.create(
                user=user,
                username=user.username,
                action="consent",
                path="/registraciya/",
                ip=request.META.get("REMOTE_ADDR", ""),
                ok=True,
                detail="регистрация",
            )
            login(request, user)
            basket.take_over(request)
            messages.success(request, "Кабинет создан.")
            return redirect("cabinet")
    return render(request, "shop/register.html")


def _chosen_pack(item, raw):
    """Фасовка из формы. Пустой выбор — первая, которая есть в наличии."""
    text = (raw or "").strip()
    if text:
        return item.volumes.filter(pk=text).first()
    return item.volumes.filter(in_stock=True).order_by("sort", "pk").first()


def cart_add(request, slug):
    item = get_object_or_404(Product, slug=slug)
    if request.method != "POST":
        return redirect("product", slug=slug)
    if not item.in_stock:
        messages.error(request, "Этого товара нет в наличии.")
        return redirect("product", slug=slug)
    volume = None
    if item.volumes.exists():
        volume = _chosen_pack(item, request.POST.get("volume_id"))
        if volume is None or not volume.in_stock:
            messages.error(request, "Этого товара нет в наличии.")
            return redirect("product", slug=slug)
    if not basket.add(request, item, volume):
        messages.error(request, "Этого товара нет в наличии.")
        return redirect("product", slug=slug)
    messages.success(request, "Товар добавлен в корзину.")
    return redirect("cart")


def _order_retry(request):
    """Забирает прошлую неудачную отправку, чтобы поля и текст ошибки не пропадали."""
    data = request.session.pop("order_retry", None)
    error = request.session.pop("order_error", "")
    return data, error


def _keep_order(request, text):
    """Возвращает на корзину с тем, что человек уже ввёл."""
    request.session["order_retry"] = request.POST.dict()
    request.session["order_error"] = text
    messages.error(request, text)
    return redirect("cart")


@never_cache
def cart_view(request):
    _crumbs(request, [("Корзина", request.path)])
    rows = basket.lines(request)
    total = cart_total(rows)
    guest = not request.user.is_authenticated
    phone = ""
    person = ""
    if not guest:
        phone = getattr(getattr(request.user, "profile", None), "phone", "")
        person = request.user.get_full_name().strip() or request.user.username
    posted, order_error = _order_retry(request)
    consent_on = bool(posted and posted.get("consent") == "1")
    if posted:
        form = OrderForm(posted, guest=guest)
    else:
        form = OrderForm(guest=guest, initial={"phone": phone})
    pieces = pieces_phrase(sum(row.qty for row in rows))
    return render(
        request,
        "shop/cart.html",
        {
            "rows": rows,
            "total": total,
            "form": form,
            "person": person,
            "pieces": pieces,
            "order_error": order_error,
            "consent_on": consent_on,
        },
    )


def cart_qty(request):
    """Меняет количество строки или убирает её, если пришёл ноль."""
    if request.method != "POST":
        return redirect("cart")
    try:
        qty = int(request.POST.get("qty", ""))
    except (TypeError, ValueError):
        messages.error(request, "Укажите количество.")
        return redirect("cart")
    if qty < 0 or qty > 999:
        messages.error(request, "Укажите количество.")
        return redirect("cart")
    if not basket.set_qty(request, request.POST.get("line", ""), qty):
        messages.error(request, "Этого товара нет в наличии.")
    return redirect("cart")


@never_cache
def cart_order(request):
    if request.method != "POST":
        return redirect("cart")
    rows = basket.lines(request)
    guest = not request.user.is_authenticated
    form = OrderForm(request.POST, guest=guest)
    if not rows:
        return _keep_order(request, "Корзина пуста.")
    if not form.is_valid():
        if guest and not (request.POST.get("name") or "").strip():
            return _keep_order(request, "Укажите имя, телефон и адрес. Товары в корзине сохранятся.")
        return _keep_order(request, "Укажите телефон и адрес. Товары в корзине сохранятся.")
    if any(not row.product.in_stock for row in rows):
        return _keep_order(request, "В корзине есть товар, которого нет в наличии.")
    if request.POST.get("consent") != "1":
        return _keep_order(request, "Нужно согласие на обработку персональных данных.")
    total = cart_total(rows)
    user = request.user if request.user.is_authenticated else None
    if user:
        buyer_name = (user.get_full_name() or user.username)[:80]
        journal_name = user.username
    else:
        buyer_name = form.cleaned_data["name"].strip()[:80]
        journal_name = buyer_name
    try:
        with transaction.atomic():
            order = Order.objects.create(
                user=user,
                buyer_name=buyer_name,
                number="MV-" + get_random_string(6).upper(),
                phone=form.cleaned_data["phone"],
                address=form.cleaned_data["address"],
                comment=form.cleaned_data["comment"],
                total=total,
            )
            for row in rows:
                title = row.product.name
                if row.unit_label():
                    title = f"{title}, {row.unit_label()}"
                OrderLine.objects.create(
                    order=order,
                    product=row.product,
                    title=title[:200],
                    price=row.unit_price(),
                    qty=row.qty,
                )
            if user:
                CartItem.objects.filter(user=user).delete()
            else:
                basket.clear(request)
    except DatabaseError:
        return _keep_order(request, "Не удалось сохранить заказ. Товары в корзине сохранятся.")
    request.session.pop("order_retry", None)
    request.session.pop("order_error", None)
    AuditEvent.objects.create(
        user=user, username=journal_name, action="order", ok=True, detail=order.number, path="/cart/order/"
    )
    AuditEvent.objects.create(
        user=user, username=journal_name, action="consent", ok=True, detail="заказ", path="/cart/order/"
    )
    messages.success(request, f"Заказ {order.number} оформлен.")
    if user:
        return redirect("cabinet_order", pk=order.pk)
    request.session["last_order"] = order.pk
    return redirect("cart_done")


def cart_done(request):
    """Номер заказа для гостя, который оформил покупку без кабинета."""
    pk = request.session.get("last_order")
    order = Order.objects.filter(pk=pk).first() if pk else None
    if order is None:
        return redirect("cart")
    _crumbs(request, [("Корзина", "/cart/"), ("Заказ оформлен", request.path)])
    return render(request, "shop/order_done.html", {"order": order})


@login_required
def cabinet(request):
    _crumbs(request, [("Кабинет", request.path)])
    role = role_name(request.user)
    label = ""
    profile = getattr(request.user, "profile", None)
    if profile is not None and role != "buyer":
        label = profile.get_role_display()
    return render(request, "shop/cabinet/home.html", {"staff_role": label})


OWN_ENTRY_ACTIONS = {
    "login": "Вход",
    "logout": "Выход",
    "password": "Смена пароля",
    "idle": "Закрытие сеанса",
}


@login_required
def cabinet_logins(request):
    """Свои входы и выходы. Покупателю этот список не показываем."""
    if role_name(request.user) == "buyer":
        return redirect("cabinet")
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Мои входы", request.path)])
    rows = AuditEvent.objects.filter(
        username=request.user.username, action__in=OWN_ENTRY_ACTIONS
    )[:50]
    events = [
        {
            "when": row.created,
            "title": OWN_ENTRY_ACTIONS[row.action],
            "ip": row.ip or "не записан",
            "ok": row.ok,
        }
        for row in rows
    ]
    return render(request, "shop/cabinet/logins.html", {"events": events})


@login_required
def cabinet_password(request):
    """Смена пароля. В журнал попадает факт, не сам пароль."""
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Смена пароля", request.path)])
    if request.method == "POST":
        old = request.POST.get("old") or ""
        new = request.POST.get("new") or ""
        again = request.POST.get("again") or ""
        person = request.user
        if not person.check_password(old):
            AuditEvent.objects.create(
                user=person,
                username=person.username,
                action="password",
                path="/kabinet/parol/",
                ip=request.META.get("REMOTE_ADDR", ""),
                ok=False,
                detail="старый пароль не подошёл",
            )
            messages.error(request, "Старый пароль не подошёл.")
        elif len(new) < 6:
            messages.error(request, "Новый пароль должен быть не короче 6 знаков.")
        elif new != again:
            messages.error(request, "Пароли не совпадают.")
        else:
            person.set_password(new)
            person.save(update_fields=["password"])
            update_session_auth_hash(request, person)
            AuditEvent.objects.create(
                user=person,
                username=person.username,
                action="password",
                path="/kabinet/parol/",
                ip=request.META.get("REMOTE_ADDR", ""),
                ok=True,
                detail="пароль сменён",
            )
            messages.success(request, "Пароль изменён.")
            return redirect("cabinet")
    return render(request, "shop/cabinet/password.html")


@login_required
def cabinet_orders(request):
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Мои заказы", request.path)])
    orders = Order.objects.filter(user=request.user)
    return render(request, "shop/cabinet/orders.html", {"orders": orders})


@login_required
def cabinet_order(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Мои заказы", "/kabinet/zakazy/"), (order.number, request.path)])
    return render(request, "shop/cabinet/order.html", {"order": order, "public_status": order_public_status(order.status)})


@login_required
def cabinet_order_xlsx(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return order_xlsx(order)


@login_required
def cabinet_order_docx(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return order_docx(order)


@login_required
def cabinet_reviews(request):
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Мои отзывы", request.path)])
    return render(request, "shop/cabinet/reviews.html", {"reviews": Review.objects.filter(user=request.user)})


@login_required
def cabinet_messages(request):
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Сообщения", request.path)])
    notes = []
    if role_name(request.user) == "buyer":
        notes.append("Статус заказа менеджер меняет в панели. Здесь видны служебные пометки по заказам этой учётной записи.")
    return render(request, "shop/cabinet/messages.html", {"orders": Order.objects.filter(user=request.user), "notes": notes})


@login_required
def cabinet_addresses(request):
    _crumbs(request, [("Кабинет", "/kabinet/"), ("Адреса", request.path)])
    form = AddressForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        row = form.save(commit=False)
        row.user = request.user
        row.save()
        return redirect("cabinet_addresses")
    return render(request, "shop/cabinet/addresses.html", {"form": form, "rows": request.user.addresses.all()})


@need_roles("manager", "admin")
def manager_orders(request):
    _crumbs(request, [("Заказы менеджера", request.path)])
    if request.method == "POST":
        order = get_object_or_404(Order, pk=request.POST.get("order_id"))
        status = request.POST.get("status", order.status)
        allowed = {code for code, _title in Order.STATUS}
        if status in allowed:
            order.status = status
            order.save(update_fields=["status"])
            messages.success(request, "Статус заказа изменён.")
        return redirect("manager_orders")
    orders = Order.objects.select_related("user")
    counts = [(code, title, orders.filter(status=code).count()) for code, title in Order.STATUS]
    return render(request, "shop/manager/orders.html", {"orders": orders, "counts": counts})


@need_roles("manager", "admin")
def manager_purchases(request):
    """Покупки за 30 дней: сумма, отгрузка и какие товары берут чаще."""
    _crumbs(request, [("Покупки", request.path)])
    since = timezone.now() - timedelta(days=30)
    orders = Order.objects.filter(created__gte=since)
    total = orders.count()
    money = orders.aggregate(all_sum=Sum("total"))["all_sum"] or 0
    shipped = orders.filter(status="done").count()
    cancelled = orders.filter(status="cancel").count()
    share = 0 if total == 0 else round(shipped * 100 / total)
    goods = (
        OrderLine.objects.filter(order__created__gte=since)
        .values("title")
        .annotate(qty=Sum("qty"))
        .order_by("-qty", "title")[:8]
    )
    return render(
        request,
        "shop/manager/purchases.html",
        {
            "total": total,
            "money": money,
            "shipped": shipped,
            "cancelled": cancelled,
            "share": share,
            "goods": goods,
        },
    )


@need_roles("manager", "admin")
def manager_requests(request):
    _crumbs(request, [("Обращения", request.path)])
    if request.method == "POST":
        row = get_object_or_404(ContactRequest, pk=request.POST.get("id"))
        row.handled = True
        row.save(update_fields=["handled"])
        return redirect("manager_requests")
    rows = ContactRequest.objects.all()
    return render(
        request,
        "shop/manager/requests.html",
        {
            "rows": rows,
            "fresh": rows.filter(handled=False).count(),
            "done": rows.filter(handled=True).count(),
            "subs": Subscribe.objects.all(),
        },
    )


@need_roles("admin")
def panel_home(request):
    _crumbs(request, [("Панель", request.path)])
    if request.method == "POST" and request.POST.get("maintenance_cancel"):
        MaintenanceWindow.objects.all().delete()
        messages.success(request, "Технические работы отменены.")
        return redirect("panel_home")
    if request.method == "POST" and request.POST.get("maintenance"):
        try:
            starts = timezone.make_aware(datetime.strptime(request.POST.get("starts", ""), "%Y-%m-%dT%H:%M"))
            ends = timezone.make_aware(datetime.strptime(request.POST.get("ends", ""), "%Y-%m-%dT%H:%M"))
        except ValueError:
            messages.error(request, "Укажите начало и конец работ.")
        else:
            if ends <= starts:
                messages.error(request, "Конец работ должен быть позже начала.")
            else:
                MaintenanceWindow.objects.all().delete()
                MaintenanceWindow.objects.create(
                    starts=starts,
                    ends=ends,
                    note=request.POST.get("note", "").strip()[:200],
                )
                messages.success(request, "Срок технических работ сохранён.")
        return redirect("panel_home")
    window = MaintenanceWindow.objects.order_by("-id").first()
    return render(
        request,
        "shop/panel/home.html",
        {
            "out_of_stock": Product.objects.filter(in_stock=False).count(),
            "new_orders": Order.objects.filter(status="new").count(),
            "users_total": User.objects.count(),
            "failed_logins": AuditEvent.objects.filter(action="login", ok=False).count(),
            "entered_week": account_activity()["entered_week"],
            "open_incidents": Incident.objects.filter(state="open").count(),
            "fresh_requests": ContactRequest.objects.filter(handled=False).count(),
            "window": window,
        },
    )


def _pack_money(raw):
    text = (raw or "").replace(",", ".").replace(" ", "").strip()
    if not text:
        return None
    return Decimal(text)


def _save_pack(request):
    """Сохраняет или добавляет фасовку и подтягивает цену товара к ней."""
    label = (request.POST.get("label") or "").strip()
    try:
        price = _pack_money(request.POST.get("price"))
        old_price = _pack_money(request.POST.get("old_price"))
    except InvalidOperation:
        messages.error(request, "Укажите цену числом.")
        return
    if not label or price is None:
        messages.error(request, "Укажите объём и цену.")
        return
    action = request.POST.get("action")
    if action == "volume_add":
        product = get_object_or_404(Product, pk=request.POST.get("product_id"))
        last = product.volumes.order_by("-sort").first()
        pack = ProductVolume(product=product, sort=(last.sort + 1) if last else 1)
    else:
        pack = get_object_or_404(ProductVolume, pk=request.POST.get("volume_id"))
        product = pack.product
    pack.label = label[:40]
    pack.price = price
    pack.old_price = old_price
    pack.in_stock = request.POST.get("in_stock") == "on"
    pack.save()
    sync_default_pack(product)
    messages.success(request, "Изменения сохранены.")


@need_roles("admin")
def panel_products(request):
    _crumbs(request, [("Панель", "/panel/"), ("Товары", request.path)])
    if request.method == "POST" and request.POST.get("action") == "volume_drop":
        pack = get_object_or_404(ProductVolume, pk=request.POST.get("volume_id"))
        product = pack.product
        pack.delete()
        sync_default_pack(product)
        messages.success(request, "Изменения сохранены.")
        return redirect("panel_products")
    if request.method == "POST" and request.POST.get("action") in ("volume", "volume_add"):
        _save_pack(request)
        return redirect("panel_products")
    if request.method == "POST" and request.POST.get("product_id"):
        product = get_object_or_404(Product, pk=request.POST.get("product_id"))
        raw = request.POST.get("price", "").replace(",", ".").strip()
        try:
            product.price = Decimal(raw)
        except InvalidOperation:
            messages.error(request, "Укажите цену числом.")
            return redirect("panel_products")
        product.in_stock = request.POST.get("in_stock") == "on"
        fields = ["price", "in_stock"]
        if "description" in request.POST:
            product.description = request.POST.get("description", "").strip()
            fields.append("description")
        product.save(update_fields=fields)
        chosen = product.volumes.filter(in_stock=True).order_by("sort", "pk").first()
        if chosen is None:
            chosen = product.volumes.order_by("sort", "pk").first()
        if chosen is not None:
            chosen.price = product.price
            chosen.save(update_fields=["price"])
        upload = request.FILES.get("photo")
        if upload:
            shot = product.images.order_by("pk").first()
            if shot is None:
                ProductImage.objects.create(product=product, image=upload, caption=product.name)
            else:
                shot.image = upload
                shot.caption = product.name
                shot.save(update_fields=["image", "caption"])
        messages.success(request, "Цена сохранена.")
        return redirect("panel_products")
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        upload = request.FILES.get("photo")
        if upload:
            ProductImage.objects.create(product=product, image=upload, caption=product.name)
        messages.success(request, "Товар сохранён.")
        return redirect("panel_products")
    goods = shop_products().prefetch_related("volumes")
    return render(request, "shop/panel/products.html", {"form": form, "goods": goods})


@need_roles("admin")
def panel_orders(request):
    _crumbs(request, [("Панель", "/panel/"), ("Заказы", request.path)])
    if request.method == "POST":
        order = get_object_or_404(Order, pk=request.POST.get("order_id"))
        status = request.POST.get("status", order.status)
        allowed = {code for code, _title in Order.STATUS}
        if status in allowed:
            order.status = status
            order.save(update_fields=["status"])
            messages.success(request, "Статус заказа изменён.")
        return redirect("panel_orders")
    orders = Order.objects.select_related("user").prefetch_related("lines")
    return render(request, "shop/panel/orders.html", {"orders": orders})


def _users_back(request):
    """Возврат на ту же страницу списка после правки."""
    params = {}
    for key in ("login", "name", "page"):
        value = (request.POST.get(key) or "").strip()
        if value:
            params[key] = value
    url = reverse("panel_users")
    if params:
        return redirect(f"{url}?{urlencode(params)}")
    return redirect(url)


def _role_value(raw):
    allowed = {code for code, _label in Profile.ROLES}
    if raw in allowed:
        return raw
    return Profile.ROLE_BUYER


KEPT_LOGINS = {"admin", "manager", "buyer"}


def _can_drop(actor, person):
    return person.pk != actor.pk and person.username not in KEPT_LOGINS


def _drop_user(person):
    """Удаляет учётку. Заказы остаются, но уже без ссылки на удалённый логин."""
    label = (person.get_full_name() or person.username)[:80]
    person.orders.filter(buyer_name="").update(buyer_name=label)
    person.orders.update(user=None)
    person.delete()


@need_roles("admin")
def panel_users(request):
    """Список учёток: поиск, активность, правка и удаление."""
    _crumbs(request, [("Панель", "/panel/"), ("Пользователи", request.path)])
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "create":
            username = (request.POST.get("username") or "").strip()
            password = request.POST.get("password") or ""
            if not username or not password:
                messages.error(request, "Укажите логин и пароль.")
            elif User.objects.filter(username=username).exists():
                messages.error(request, "Логин уже занят.")
            else:
                person = User.objects.create_user(
                    username=username,
                    password=password,
                    first_name=(request.POST.get("first_name") or "").strip()[:150],
                    email=(request.POST.get("email") or "").strip()[:254],
                )
                Profile.objects.create(user=person, role=_role_value(request.POST.get("role")))
                messages.success(request, "Учётная запись создана.")
        elif action == "save":
            person = get_object_or_404(User, pk=request.POST.get("user_id"))
            person.first_name = (request.POST.get("first_name") or "").strip()[:150]
            person.email = (request.POST.get("email") or "").strip()[:254]
            password = request.POST.get("password") or ""
            if password:
                person.set_password(password)
            person.save()
            profile = person.profile
            profile.role = _role_value(request.POST.get("role"))
            profile.save()
            messages.success(request, "Изменения сохранены.")
        elif action == "active":
            person = get_object_or_404(User, pk=request.POST.get("user_id"))
            if person.pk == request.user.pk:
                messages.error(request, "Нельзя отключить свою учётную запись.")
            else:
                person.is_active = request.POST.get("active") == "1"
                person.save(update_fields=["is_active"])
                person.profile.save()
                messages.success(request, "Активность сохранена.")
        elif action == "delete":
            person = get_object_or_404(User, pk=request.POST.get("user_id"))
            if not _can_drop(request.user, person):
                messages.error(request, "Эту учётную запись нельзя удалить.")
            else:
                try:
                    _drop_user(person)
                except ProtectedError:
                    messages.error(request, "Эту учётную запись нельзя удалить.")
                else:
                    messages.success(request, "Учётная запись удалена.")
        return _users_back(request)
    login_q = (request.GET.get("login") or "").strip()
    name_q = (request.GET.get("name") or "").strip()
    people = User.objects.select_related("profile").order_by("-profile__changed", "username")
    if login_q:
        people = people.filter(username__icontains=login_q)
    if name_q:
        people = people.filter(first_name__icontains=name_q)
    page = Paginator(people, 10).get_page(request.GET.get("page") or 1)
    return render(
        request,
        "shop/panel/users.html",
        {
            "page": page,
            "total": User.objects.count(),
            "login_q": login_q,
            "name_q": name_q,
            "roles": Profile.ROLES,
            "kept_logins": KEPT_LOGINS,
        },
    )


@need_roles("admin")
def panel_vitrina(request):
    """Баннер главной и тексты с фото разделов."""
    _crumbs(request, [("Панель", "/panel/"), ("Витрина", request.path)])
    face, _created = Storefront.objects.get_or_create(pk=1)
    if request.method == "POST" and request.POST.get("face"):
        face.title = request.POST.get("title", "").strip()[:200]
        face.lead = request.POST.get("lead", "").strip()
        upload = request.FILES.get("banner")
        if upload:
            face.banner = upload
        face.save()
        messages.success(request, "Витрина сохранена.")
        return redirect("panel_vitrina")
    if request.method == "POST" and request.POST.get("category_id"):
        section = get_object_or_404(Category, pk=request.POST.get("category_id"))
        name = request.POST.get("name", "").strip()[:120]
        if name:
            section.name = name
        section.description = request.POST.get("description", "").strip()
        upload = request.FILES.get("image")
        if upload:
            section.image = upload
        section.save()
        messages.success(request, "Раздел сохранён.")
        return redirect("panel_vitrina")
    return render(
        request,
        "shop/panel/vitrina.html",
        {"face": face, "sections": shop_categories()},
    )
