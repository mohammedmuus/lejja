import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone

SELLS = [("retail", "Retail"), ("wholesale", "Wholesale"), ("both", "Both")]
PAPER = [("58", "58 mm"), ("80", "80 mm"), ("a4", "A4")]
SHOP_STATES = [("active", "Active"), ("paused", "Paused"), ("closing", "Closing")]


class Shop(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    number = models.CharField(max_length=12, unique=True, editable=False, help_text="Shop number, for example LJ-00184")
    name = models.CharField(max_length=120)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_shops")
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    area = models.CharField(max_length=120, blank=True)
    sells = models.CharField(max_length=9, choices=SELLS, default="both")
    tin = models.CharField(max_length=20, blank=True, verbose_name="TIN number")
    opening_cash = models.PositiveIntegerField(default=0, verbose_name="Day starts with cash of")
    low_alerts = models.BooleanField(default=True, verbose_name="Low stock alerts")
    day_end_reminder = models.BooleanField(default=True, verbose_name="Remind me to close the day")
    receipt_paper = models.CharField(max_length=3, choices=PAPER, default="58")
    receipt_footer = models.CharField(max_length=120, default="Asante kwa kununua. Karibu tena.")
    print_after_sale = models.BooleanField(default=True)
    receipt_name = models.BooleanField(default=True, verbose_name="Shop name at the top")
    sms_receipt = models.BooleanField(default=False)
    lang = models.CharField(max_length=2, default="sw")
    state = models.CharField(max_length=8, choices=SHOP_STATES, default="active")
    sale_counter = models.PositiveIntegerField(default=0, editable=False)
    delivery_counter = models.PositiveIntegerField(default=0, editable=False)
    count_counter = models.PositiveIntegerField(default=0, editable=False)
    quote_counter = models.PositiveIntegerField(default=0, editable=False)
    setup_done = models.BooleanField(default=False)
    last_sync_at = models.DateTimeField(null=True, blank=True, help_text="Last time a phone or computer of the shop sent its records")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.number:
            last = Shop.objects.order_by("-created_at").values_list("number", flat=True).first()
            n = int(last.split("-")[1]) + 1 if last else 1
            self.number = f"LJ-{n:05d}"
        super().save(*args, **kwargs)

    def next_number(self, field):
        """The next sale, delivery or count number for this shop, safe when two tills save at once."""
        with transaction.atomic():
            Shop.objects.filter(pk=self.pk).update(**{field: F(field) + 1})
            value = Shop.objects.filter(pk=self.pk).values_list(field, flat=True).get()
        setattr(self, field, value)
        return value

    @property
    def sells_retail(self):
        return self.sells in ("retail", "both")

    @property
    def sells_wholesale(self):
        return self.sells in ("wholesale", "both")

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p][:2]
        return "".join(p[0] for p in parts).upper() or "L"


ROLES = [("owner", "Owner"), ("cashier", "Cashier"), ("clerk", "Wholesale clerk"), ("helper", "Helper")]
# What the owner can switch on or off for each staff member. Menus first: a
# menu that is off is hidden and its pages and app calls are refused on the server.
MENUS = [
    ("sell", "Sell"),
    ("stock", "Stock"),
    ("expenses", "Expenses"),
    ("customers", "Customers and credit"),
    ("invoices", "Invoices"),
    ("profit", "Reports"),
    ("estimates", "Estimates"),
    ("close", "Close the day"),
]
ACTIONS = [
    ("credit", "Sell on credit"),
    ("adjust", "Adjust stock"),
    ("prices", "Change prices"),
]
RIGHTS = MENUS + ACTIONS
ROLE_DEFAULTS = {
    "owner": [r for r, _ in RIGHTS],
    "cashier": ["sell", "invoices", "close"],
    "clerk": ["sell", "stock", "customers", "invoices", "close", "credit", "adjust"],
    "helper": ["sell", "stock"],
}


class Member(models.Model):
    """A person who works in a shop. Voiding is always for the owner only."""

    shop = models.ForeignKey(Shop, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=8, choices=ROLES, default="cashier")
    rights = models.JSONField(default=list, blank=True)
    active = models.BooleanField(default=True)
    added_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["added_at"]
        constraints = [models.UniqueConstraint(fields=["shop", "user"], name="one_membership_per_shop")]

    def __str__(self):
        return f"{self.user} at {self.shop}"

    @property
    def is_owner(self):
        return self.role == "owner"

    def may(self, right):
        """What this person may do. The owner may do everything; voiding is owner only."""
        if self.is_owner:
            return True
        if right == "void":
            return False
        return right in (self.rights or [])

    @property
    def allowed(self):
        """Every right this person has, as the apps receive it."""
        if self.is_owner:
            return [r for r, _ in RIGHTS] + ["void"]
        return [r for r, _ in RIGHTS if r in (self.rights or [])]

    def remove(self):
        self.active = False
        self.removed_at = timezone.now()
        self.save(update_fields=["active", "removed_at"])
