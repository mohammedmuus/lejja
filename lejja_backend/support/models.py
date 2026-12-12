from django.conf import settings
from django.db import models

STATES = [("open", "Open"), ("waiting", "Waiting"), ("solved", "Solved")]
CHANNELS = [("app", "Help button in the app"), ("whatsapp", "WhatsApp"), ("phone", "Phone")]


class Ticket(models.Model):
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="tickets")
    subject = models.CharField(max_length=120)
    state = models.CharField(max_length=7, choices=STATES, default="open")
    channel = models.CharField(max_length=8, choices=CHANNELS, default="app")
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)
    first_reply_at = models.DateTimeField(null=True, blank=True)
    solved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.subject


class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    from_team = models.BooleanField(default=False)
    text = models.TextField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
