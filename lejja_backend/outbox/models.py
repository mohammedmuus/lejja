from django.db import models

KINDS = [
    ("code", "Sign in code"),
    ("plan_reminder", "Plan reminder"),
    ("credit_reminder", "Credit reminder"),
    ("receipt", "Receipt"),
    ("day_close", "Close the day reminder"),
    ("statement", "Statement"),
    ("support", "Support reply"),
    ("other", "Message"),
]
CHANNELS = [("sms", "SMS"), ("email", "Email"), ("app", "App")]
STATES = [("sent", "Delivered"), ("failed", "Failed"), ("off", "Not sent, SMS is off")]


class MessageLog(models.Model):
    """Every SMS, email and app message Lejja sent. The text of a sign in code is never kept."""

    kind = models.CharField(max_length=20, choices=KINDS)
    channel = models.CharField(max_length=5, choices=CHANNELS)
    to = models.CharField(max_length=254)
    shop = models.ForeignKey("shops.Shop", null=True, blank=True, on_delete=models.SET_NULL, related_name="messages_sent")
    state = models.CharField(max_length=6, choices=STATES, default="sent")
    detail = models.CharField(max_length=300, blank=True)
    retried = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} to {self.to}"
