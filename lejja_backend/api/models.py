import uuid

from django.conf import settings
from django.db import models

PLATFORMS = [("android", "Android"), ("ios", "iOS"), ("web", "Computer")]


class AppSession(models.Model):
    """
    One signed in phone. The app holds a short access token and a refresh
    token that changes every time it is used. A refresh token used twice means
    it was copied, so the whole session ends.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="app_sessions")
    refresh_hash = models.CharField(max_length=64, unique=True)
    previous_hash = models.CharField(max_length=64, blank=True, db_index=True)
    session_mark = models.CharField(max_length=32, help_text="Changes on sign out everywhere, which ends the session")
    platform = models.CharField(max_length=10, choices=PLATFORMS, blank=True)
    device_name = models.CharField(max_length=80, blank=True)
    app_version = models.CharField(max_length=20, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_reason = models.CharField(max_length=40, blank=True)

    class Meta:
        ordering = ["-last_seen"]
        indexes = [models.Index(fields=["user", "ended_at"])]

    def __str__(self):
        return f"{self.user} on {self.device_name or self.platform or 'a phone'}"


class DownloadTicket(models.Model):
    """A five minute, single use link the app opens in the browser to fetch a branded PDF or Excel file."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="+")
    params = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class SyncOp(models.Model):
    """Every record a phone sent, by its own id, so a record sent twice is saved once."""

    id = models.UUIDField(primary_key=True)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=20)
    ok = models.BooleanField(default=True)
    error = models.CharField(max_length=200, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)
