"""Журнал и инциденты. Это мой модуль СМИБ, не чужой плагин."""

from django.conf import settings
from django.db import models


class AuditEvent(models.Model):
    """Записываю вход, заказ и отказ в доступе, чтобы потом смотреть аномалии."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    username = models.CharField(max_length=150, blank=True)
    action = models.CharField("действие", max_length=80)
    path = models.CharField("адрес", max_length=200, blank=True)
    ip = models.CharField("ip", max_length=64, blank=True)
    ok = models.BooleanField("успех", default=True)
    detail = models.TextField("подробности", blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


class Incident(models.Model):
    LEVELS = [
        ("low", "Низкий"),
        ("mid", "Средний"),
        ("high", "Высокий"),
    ]
    STATES = [
        ("open", "Открыт"),
        ("work", "В работе"),
        ("closed", "Закрыт"),
    ]
    title = models.CharField("название", max_length=200)
    level = models.CharField("уровень", max_length=10, choices=LEVELS, default="mid")
    state = models.CharField("состояние", max_length=10, choices=STATES, default="open")
    description = models.TextField("что случилось")
    source = models.CharField("откуда", max_length=80, default="журнал")
    created = models.DateTimeField(auto_now_add=True)
    closed_note = models.TextField("как закрыли", blank=True)

    class Meta:
        ordering = ["-created"]


class InfoAsset(models.Model):
    """Актив, который защищаю: заказы, телефоны, учётки."""

    name = models.CharField("актив", max_length=160)
    owner = models.CharField("кто отвечает", max_length=120)
    value = models.CharField("ценность", max_length=40, default="высокая")
    note = models.TextField("зачем нужен", blank=True)

    def __str__(self):
        return self.name


class RiskItem(models.Model):
    asset = models.ForeignKey(InfoAsset, on_delete=models.CASCADE, related_name="risks")
    threat = models.CharField("угроза", max_length=200)
    likelihood = models.PositiveSmallIntegerField("вероятность 1-5", default=3)
    impact = models.PositiveSmallIntegerField("ущерб 1-5", default=3)
    treatment = models.CharField(
        "обработка",
        max_length=20,
        default="reduce",
        choices=[
            ("reduce", "Снижаю"),
            ("accept", "Принимаю"),
            ("avoid", "Избегаю"),
            ("share", "Делю"),
        ],
    )
    control = models.TextField("чем закрываю", blank=True)

    def score(self):
        return self.likelihood * self.impact
