import uuid

from django.conf import settings
from django.db import models

CHANNELS = [("retail", "Retail"), ("wholesale", "Wholesale")]
METHODS = [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank"), ("credit", "On credit")]


class Sale(models.Model):
    """One sale. The id comes from the phone or computer that made it, so sending it twice does nothing."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="sales")
    number = models.PositiveIntegerField()
    channel = models.CharField(max_length=9, choices=CHANNELS, default="retail")
    method = models.CharField(max_length=6, choices=METHODS, default="cash")
    customer = models.ForeignKey("credit.Customer", null=True, blank=True, on_delete=models.PROTECT, related_name="sales")
    subtotal = models.PositiveIntegerField(default=0)
    discount = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=0)
    cost = models.PositiveIntegerField(default=0)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(db_index=True)
    received_at = models.DateTimeField(auto_now_add=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["shop", "created_at"]), models.Index(fields=["shop", "customer"])]

    def __str__(self):
        return f"Sale {self.number}"

    @property
    def profit(self):
        return self.total - self.cost

    @property
    def item_count(self):
        return sum(1 for _ in self.lines.all())


class SaleLine(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey("stock.Product", on_delete=models.PROTECT, related_name="sale_lines")
    name = models.CharField(max_length=120)
    mode = models.CharField(max_length=4, default="unit", help_text="unit or pack")
    qty = models.DecimalField(max_digits=12, decimal_places=3)
    price = models.PositiveIntegerField()
    amount = models.PositiveIntegerField()
    cost = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["pk"]
