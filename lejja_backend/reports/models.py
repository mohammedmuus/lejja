import uuid

from django.conf import settings
from django.db import models


class ReportDownload(models.Model):
    """A report someone downloaded, listed on the download page so it can be fetched again with the same choices."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="report_downloads")
    kind = models.CharField(max_length=10)
    start = models.DateField()
    end = models.DateField()
    lang = models.CharField(max_length=2)
    fmt = models.CharField(max_length=4)
    by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
