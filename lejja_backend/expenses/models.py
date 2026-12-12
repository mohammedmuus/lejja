import uuid

from django.conf import settings
from django.db import models

from lejja.storage import private_storage

PAID_FROM = [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank")]
DEFAULT_CATEGORIES = ["Rent", "Power and generator", "Transport", "Staff", "Packaging", "Other"]


class Category(models.Model):
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="expense_categories")
    name = models.CharField(max_length=60)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categories"
        constraints = [models.UniqueConstraint(fields=["shop", "name"], name="one_category_name_per_shop")]

    def __str__(self):
        return self.name


class SavedExpense(models.Model):
    """An expense that comes back often, added with one tap."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="saved_expenses")
    name = models.CharField(max_length=60)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="+")
    amount = models.PositiveIntegerField()
    paid_from = models.CharField(max_length=5, choices=PAID_FROM, default="cash")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]


class Expense(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="expenses")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="expenses")
    amount = models.PositiveIntegerField()
    paid_from = models.CharField(max_length=5, choices=PAID_FROM, default="cash")
    note = models.CharField(max_length=160, blank=True)
    receipt = models.ImageField(upload_to="receipts/%Y/%m/", storage=private_storage, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(db_index=True)
    received_at = models.DateTimeField(auto_now_add=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["shop", "created_at"])]
