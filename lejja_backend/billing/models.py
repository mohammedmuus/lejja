import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


TIERS = [("bronze", "Bronze"), ("silver", "Silver"), ("gold", "Gold")]


class Subscription(models.Model):
    """
    One plan per owner account, covering the owner's shops up to the tier's limit: a trial
    first, then the tier's monthly price. Staff work under their owner's plan.
    """

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    trial = models.BooleanField(default=True)
    tier = models.CharField(max_length=6, choices=TIERS, default="bronze")
    ends_on = models.DateField()
    reminders = models.BooleanField(default=True)
    last_reminder_on = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.owner} until {self.ends_on}"

    @property
    def status(self):
        """trial, paid, overdue (inside the grace days) or readonly (after them)."""
        from siteconfig.models import PlatformSettings

        today = timezone.localdate()
        if today <= self.ends_on:
            return "trial" if self.trial else "paid"
        grace = PlatformSettings.load().grace_days
        return "overdue" if today <= self.ends_on + timedelta(days=grace) else "readonly"

    @property
    def status_label(self):
        return {"trial": "Trial", "paid": "Paid", "overdue": "Overdue", "readonly": "Overdue"}[self.status]

    @property
    def read_only(self):
        return self.status == "readonly"

    @property
    def days_left(self):
        return (self.ends_on - timezone.localdate()).days


METHODS = [("mpesa", "M-Pesa"), ("tigo", "Tigo Pesa"), ("airtel", "Airtel Money"), ("halopesa", "HaloPesa"), ("bank", "Bank"), ("cash", "Cash at the office")]
PROVIDERS = {"mpesa": "Mpesa", "tigo": "Tigo", "airtel": "Airtel", "halopesa": "Halopesa"}
STATES = [("pending", "Waiting for the phone"), ("paid", "Matched"), ("failed", "Failed"), ("unmatched", "Not matched"), ("refunded", "Refunded")]


class PlanPayment(models.Model):
    """A payment for a Lejja plan. Mobile money payments are only marked paid after AzamPay confirms them."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="plan_payments",
                              help_text="The account whose plan this pays for")
    shop = models.ForeignKey("shops.Shop", null=True, blank=True, on_delete=models.SET_NULL, related_name="plan_payments",
                             help_text="The shop the payment was made from")
    months = models.PositiveSmallIntegerField(default=1)
    tier = models.CharField(max_length=6, choices=TIERS, default="bronze")
    amount = models.PositiveIntegerField()
    method = models.CharField(max_length=9, choices=METHODS, default="mpesa")
    phone = models.CharField(max_length=15, blank=True)
    reference = models.CharField(max_length=60, blank=True, help_text="The mobile money or bank reference")
    external_id = models.CharField(max_length=40, unique=True)
    transaction_id = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=10, choices=STATES, default="pending")
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    matched_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_method_display()} {self.amount:,}"
