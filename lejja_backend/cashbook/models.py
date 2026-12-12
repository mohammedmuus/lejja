from django.conf import settings
from django.db import models

NOTES = [10000, 5000, 2000, 1000, 500]


class DayClose(models.Model):
    """The cash count at the end of a day, against what the books expect."""

    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="day_closes")
    day = models.DateField()
    opening = models.IntegerField(default=0)
    cash_sales = models.IntegerField(default=0)
    collected = models.IntegerField(default=0, help_text="Debts paid in cash")
    paid_out = models.IntegerField(default=0, help_text="Cash expenses")
    expected = models.IntegerField(default=0)
    counted = models.IntegerField(default=0)
    notes = models.JSONField(default=dict, blank=True, help_text="How many of each note")
    coins = models.IntegerField(default=0)
    difference = models.IntegerField(default=0)
    mpesa_expected = models.IntegerField(default=0)
    mpesa_statement = models.IntegerField(null=True, blank=True)
    note = models.CharField(max_length=200, blank=True)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    closed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-day"]
        constraints = [models.UniqueConstraint(fields=["shop", "day"], name="one_close_per_day")]
