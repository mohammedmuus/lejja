import uuid

from django.conf import settings
from django.db import models

KINDS = [("kiosk", "Kiosk or shop"), ("hotel", "Hotel"), ("rest", "Restaurant"), ("person", "Person")]
PRICE_LISTS = [("retail", "Retail prices"), ("wholesale", "Wholesale prices")]
METHODS = [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank")]


class Customer(models.Model):
    """A customer who may buy now and pay later."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="customers")
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15, blank=True)
    area = models.CharField(max_length=120, blank=True)
    kind = models.CharField(max_length=6, choices=KINDS, default="kiosk")
    price_list = models.CharField(max_length=9, choices=PRICE_LISTS, default="retail")
    limit = models.PositiveIntegerField(default=0, help_text="Credit limit in TSh. 0 means no limit")
    days = models.PositiveSmallIntegerField(default=14, help_text="Pays back within this many days")
    reminders = models.BooleanField(default=True)
    opening_balance = models.PositiveIntegerField(default=0, help_text="Already owed from before")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["shop", "active"])]

    def __str__(self):
        return self.name

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p][:2]
        return "".join(p[0] for p in parts).upper() or "C"


class Payment(models.Model):
    """Money a credit customer paid back."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="credit_payments")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    amount = models.PositiveIntegerField()
    method = models.CharField(max_length=5, choices=METHODS, default="cash")
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(db_index=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Reminder(models.Model):
    """An SMS reminder sent to a customer, shown in the statement."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="reminders_sent")
    amount = models.PositiveIntegerField()
    sent = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
