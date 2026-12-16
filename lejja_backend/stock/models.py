import uuid
from decimal import Decimal

from django.conf import settings
from django.db import models

from lejja.storage import private_storage

KINDS = [
    ("piece", "Counted one by one"),
    ("pack", "Packs with a set number inside"),
    ("weight", "By weight or volume"),
]
ZERO = Decimal("0")


def fmt_qty(value):
    text = f"{Decimal(value):f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class Product(models.Model):
    """
    A product the shop sells. Stock is held as sealed packs plus loose units:
    a carton of 24 bottles opened for retail moves 24 bottles to loose. A
    product counted one by one keeps everything as loose units.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="products")
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=60, blank=True)
    kind = models.CharField(max_length=6, choices=KINDS, default="piece")
    unit_name = models.CharField(max_length=20, default="piece", help_text="bottle, piece, kg, litre")
    pack_name = models.CharField(max_length=20, blank=True, help_text="carton, crate, bag, tray")
    pack_size = models.DecimalField(max_digits=10, decimal_places=3, default=1)
    buy_price = models.PositiveIntegerField(default=0, help_text="Per pack, or per piece for products counted one by one")
    retail_price = models.PositiveIntegerField(default=0, help_text="Per unit: a bottle, a piece or a kilo")
    wholesale_price = models.PositiveIntegerField(default=0, help_text="Per pack, or per piece for products counted one by one")
    sells_retail = models.BooleanField(default=True)
    sells_wholesale = models.BooleanField(default=True)
    barcode = models.CharField(max_length=40, blank=True, db_index=True)
    alert_level = models.DecimalField(max_digits=10, decimal_places=3, default=0, help_text="In packs, or pieces for products counted one by one")
    sealed = models.IntegerField(default=0)
    loose = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    avg_cost = models.DecimalField(max_digits=14, decimal_places=4, default=0, help_text="Average buying cost of one unit")
    sold_count = models.PositiveIntegerField(default=0, help_text="Sales so far, to put best sellers first")
    photo = models.ImageField(upload_to="products/%Y/%m/", storage=private_storage, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        ordering = ["-sold_count", "name"]
        indexes = [models.Index(fields=["shop", "active"])]

    def __str__(self):
        return self.name

    @property
    def packed(self):
        """Only products bought in packs have sealed packs. Pieces and weights are counted in their unit."""
        return self.kind == "pack"

    @property
    def units_total(self):
        size = self.pack_size if self.packed else Decimal(1)
        return Decimal(self.sealed) * size + self.loose

    @property
    def stock_label(self):
        if not self.packed:
            return f"{fmt_qty(self.loose)} {self.unit_name}"
        if self.units_total < 0:
            return f"{fmt_qty(self.units_total)} {self.unit_name}"
        pack = f"{self.sealed} {self.pack_name or 'pack'}"
        loose = f"{fmt_qty(self.loose)} {self.unit_name}"
        if not self.loose:
            return pack
        if not self.sealed:
            return loose
        return f"{pack} + {loose}"

    @property
    def in_main_unit(self):
        """Packs for packed products, pieces otherwise. Used for the low stock alert."""
        if not self.packed:
            return self.loose
        size = self.pack_size or Decimal(1)
        return Decimal(self.sealed) + (self.loose / size)

    @property
    def low(self):
        return self.alert_level > 0 and self.in_main_unit < self.alert_level

    @property
    def stock_value(self):
        return int(self.units_total * self.avg_cost) if self.units_total > 0 else 0

    @property
    def unit_cost_pack(self):
        size = self.pack_size if self.packed else Decimal(1)
        return int(self.avg_cost * size)


MOVE_KINDS = [
    ("in", "Stock in"),
    ("sale", "Sold"),
    ("return", "Sale voided"),
    ("open", "Pack opened"),
    ("adjust", "Adjustment"),
    ("count", "Stock count"),
    ("void", "Void"),
]


class StockMove(models.Model):
    """One change to a product's stock, with the balance after it. Moves are never edited or deleted."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="stock_moves")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="moves")
    kind = models.CharField(max_length=6, choices=MOVE_KINDS)
    packs = models.IntegerField(default=0)
    units = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    sealed_after = models.IntegerField(default=0)
    loose_after = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    cost = models.IntegerField(default=0)
    channel = models.CharField(max_length=9, blank=True, help_text="retail or wholesale, for sales")
    reason = models.CharField(max_length=200, blank=True)
    ref = models.CharField(max_length=40, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    voided = models.BooleanField(default=False)
    created_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["product", "created_at"])]

    def change_label(self, product=None):
        p = product or self.product
        parts = []
        if self.packs:
            parts.append(f"{self.packs:+d} {p.pack_name or 'pack'}")
        if self.units:
            parts.append(f"{'+' if self.units > 0 else ''}{fmt_qty(self.units)} {p.unit_name}")
        return ", ".join(parts) or "0"

    def balance_label(self, product=None):
        p = product or self.product
        if not p.packed:
            return f"{fmt_qty(self.loose_after)} {p.unit_name}"
        return f"{self.sealed_after} {p.pack_name or 'pack'} + {fmt_qty(self.loose_after)} {p.unit_name}"


PAID_BY = [("cash", "Cash"), ("mpesa", "M-Pesa"), ("bank", "Bank"), ("owe", "Owe supplier")]


class Delivery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="deliveries")
    number = models.PositiveIntegerField()
    supplier = models.CharField(max_length=120, blank=True)
    paid_by = models.CharField(max_length=5, choices=PAID_BY, default="cash")
    note = models.CharField(max_length=200, blank=True)
    total = models.PositiveIntegerField(default=0)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "deliveries"

    @property
    def label(self):
        return f"DN-{self.number:04d}"


class DeliveryLine(models.Model):
    delivery = models.ForeignKey(Delivery, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="+")
    packs = models.IntegerField(default=0)
    units = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    cost_pack = models.PositiveIntegerField(default=0)
    amount = models.PositiveIntegerField(default=0)
