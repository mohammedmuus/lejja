import uuid

from django.conf import settings
from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone

VERSION = RegexValidator(r"^\d+\.\d+\.\d+$", "Use the form 1.4.0")


class Singleton(models.Model):
    CACHE_KEY = ""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    @classmethod
    def load(cls):
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _ = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, 300)
        return obj


class SecretBox:
    """Secrets pasted in management are kept encrypted with a key made from SECRET_KEY."""

    SECRETS = []

    @staticmethod
    def _box():
        import base64
        import hashlib

        from cryptography.fernet import Fernet

        key = hashlib.sha256((settings.SECRET_KEY + ":lejja-keys").encode()).digest()
        return Fernet(base64.urlsafe_b64encode(key))

    def reveal(self, field):
        raw = getattr(self, field, "")
        if not raw:
            return ""
        from cryptography.fernet import InvalidToken

        try:
            return self._box().decrypt(raw.encode()).decode()
        except InvalidToken:
            return ""

    def keep(self, field, value):
        setattr(self, field, self._box().encrypt(value.encode()).decode() if value else "")

    def hint(self, field):
        value = self.reveal(field)
        return f"Saved, ends in {value[-4:]}" if len(value) >= 8 else ("Saved" if value else "Not set")


class SiteSettings(Singleton):
    CACHE_KEY = "siteconfig:site"

    site_name = models.CharField(max_length=60, default="Lejja")
    email = models.EmailField(default="info@lejja.co.tz", verbose_name="Contact email")
    phone = models.CharField(max_length=30, blank=True, verbose_name="Phone and WhatsApp")
    support_whatsapp = models.CharField(max_length=30, blank=True, verbose_name="Support WhatsApp", help_text="International format, for example 255712345678")
    address = models.CharField(max_length=160, default="Dar es Salaam, Tanzania")
    play_link = models.URLField(blank=True, verbose_name="Google Play link")
    appstore_link = models.URLField(blank=True, verbose_name="App Store link")
    apk_link = models.URLField(blank=True, verbose_name="Android APK download link")
    sender_name = models.CharField(max_length=60, default="Lejja", verbose_name="Email sender name")
    reply_to = models.EmailField(default="info@lejja.co.tz")
    email_footer = models.CharField(max_length=160, default="Lejja, Dar es Salaam")
    privacy_text = models.TextField(blank=True)
    terms_text = models.TextField(blank=True)
    signup_open = models.BooleanField(default=True, verbose_name="New shops can sign up")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "site settings"

    @property
    def whatsapp_link(self):
        digits = "".join(ch for ch in self.support_whatsapp or self.phone if ch.isdigit())
        return f"https://wa.me/{digits}" if digits else ""


class PlatformSettings(Singleton):
    """Plan, prices, sign in codes and reminders for the whole platform."""

    CACHE_KEY = "siteconfig:platform"

    monthly_price = models.PositiveIntegerField(default=15000, verbose_name="Bronze price a month (TSh)")
    silver_price = models.PositiveIntegerField(default=30000, verbose_name="Silver price a month (TSh)")
    gold_price = models.PositiveIntegerField(default=50000, verbose_name="Gold price a month (TSh)")
    bronze_shops = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(100)], verbose_name="Shops on Bronze")
    silver_shops = models.PositiveSmallIntegerField(default=7, validators=[MinValueValidator(1), MaxValueValidator(500)], verbose_name="Shops on Silver")
    trial_days = models.PositiveSmallIntegerField(default=14, validators=[MaxValueValidator(90)])
    grace_days = models.PositiveSmallIntegerField(default=7, validators=[MaxValueValidator(30)], verbose_name="Grace after the end date (days)")
    reminder_days = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(14)], verbose_name="Plan reminder, days before the end")
    code_minutes = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(2), MaxValueValidator(15)], verbose_name="Code ends after (minutes)")
    resend_seconds = models.PositiveSmallIntegerField(default=45, validators=[MinValueValidator(30), MaxValueValidator(300)], verbose_name="New code after (seconds)")
    code_tries = models.PositiveSmallIntegerField(default=5, validators=[MinValueValidator(3), MaxValueValidator(10)], verbose_name="Wrong codes before a pause")
    pause_minutes = models.PositiveSmallIntegerField(default=15, validators=[MinValueValidator(5), MaxValueValidator(240)], verbose_name="Pause after wrong codes (minutes)")
    sms_balance_alert = models.PositiveIntegerField(default=5000, verbose_name="SMS balance alert below")
    day_close_hour = models.PositiveSmallIntegerField(default=21, validators=[MaxValueValidator(23)], verbose_name="Close the day reminder hour")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "platform settings"


class SecuritySettings(Singleton):
    CACHE_KEY = "siteconfig:security"

    lock_after = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(3), MaxValueValidator(10)], verbose_name="Wrong passwords before lock")
    lock_minutes = models.PositiveSmallIntegerField(default=15, validators=[MinValueValidator(5), MaxValueValidator(1440)], verbose_name="Lock for (minutes)")
    idle_minutes = models.PositiveSmallIntegerField(default=30, validators=[MinValueValidator(5), MaxValueValidator(480)], verbose_name="Admin session ends after idle (minutes)")
    staff_code = models.BooleanField(default=True, verbose_name="Emailed code at admin sign in")
    new_device_alert = models.BooleanField(default=True, verbose_name="Alert email for a new device")
    auto_block = models.BooleanField(default=True, verbose_name="Block an address after 10 failed sign ins")
    restore_second_admin = models.BooleanField(default=True, verbose_name="A restore needs a second admin to approve")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "security settings"


class AppControl(Singleton):
    """What the apps read when they open. Changes here need no new app release."""

    CACHE_KEY = "siteconfig:app"

    min_android = models.CharField(max_length=12, default="1.0.0", validators=[VERSION], verbose_name="Lowest Android version allowed")
    min_ios = models.CharField(max_length=12, default="1.0.0", validators=[VERSION], verbose_name="Lowest iOS version allowed")
    banner = models.CharField(max_length=160, blank=True, verbose_name="Banner shown at the top of the apps")
    github_repo = models.CharField(max_length=100, blank=True, validators=[RegexValidator(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", "Write it as owner/repository.")],
                                   verbose_name="GitHub repository for app releases", help_text="For example mohammedmuus/lejja. The newest release with an APK is offered to the apps.")
    latest_android = models.CharField(max_length=12, blank=True, validators=[VERSION], verbose_name="Newest Android version",
                                      help_text="Leave empty to read it from the GitHub release.")
    latest_apk_url = models.URLField(blank=True, verbose_name="Newest APK link", help_text="Leave empty to use the APK on the GitHub release.")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "app control"


class EstimateSettings(Singleton):
    """The Estimates page in Reports: whether shops see it, and when its advice speaks up."""

    CACHE_KEY = "siteconfig:estimates"

    enabled = models.BooleanField(default=True, verbose_name="Shops can see Estimates")
    restock_days = models.PositiveSmallIntegerField(default=14, validators=[MinValueValidator(3), MaxValueValidator(60)],
                                                    verbose_name="Advise buying more when stock lasts under (days)")
    slow_days = models.PositiveSmallIntegerField(default=120, validators=[MinValueValidator(30), MaxValueValidator(365)],
                                                 verbose_name="Call stock slow when it lasts over (days)")
    expense_share = models.PositiveSmallIntegerField(default=40, validators=[MinValueValidator(10), MaxValueValidator(100)],
                                                     verbose_name="Warn when expenses take this share of gross profit (%)")
    credit_share = models.PositiveSmallIntegerField(default=15, validators=[MinValueValidator(5), MaxValueValidator(100)],
                                                    verbose_name="Warn when money owed passes this share of a month's sales (%)")
    trend_share = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(50)],
                                                   verbose_name="Mention the sales trend when it moves more than (% a month)")
    advice_count = models.PositiveSmallIntegerField(default=6, validators=[MinValueValidator(3), MaxValueValidator(10)],
                                                    verbose_name="Most advice points shown")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "estimate settings"


PAY_MODES = [("off", "Off"), ("sandbox", "Sandbox, test payments only"), ("live", "Live, real money")]


class PaymentKeys(SecretBox, Singleton):
    """AzamPay keys, pasted by a super admin. Secrets are never shown again; a blank box keeps what is saved."""

    CACHE_KEY = "siteconfig:payments"
    SECRETS = ["azampay_client_secret", "azampay_api_key", "azampay_callback_token"]

    azampay_mode = models.CharField(max_length=8, choices=PAY_MODES, default="off", verbose_name="AzamPay")
    azampay_app_name = models.CharField(max_length=80, blank=True, verbose_name="AzamPay app name")
    azampay_client_id = models.CharField(max_length=120, blank=True, verbose_name="AzamPay client ID")
    azampay_client_secret = models.TextField(blank=True, editable=False)
    azampay_api_key = models.TextField(blank=True, editable=False)
    azampay_callback_token = models.TextField(blank=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "payment keys"


SMS_MODES = [("off", "Off"), ("live", "Live")]


class SmsKeys(SecretBox, Singleton):
    """Twilio keys for SMS, pasted by a super admin."""

    CACHE_KEY = "siteconfig:sms"
    SECRETS = ["auth_token"]

    mode = models.CharField(max_length=4, choices=SMS_MODES, default="off", verbose_name="SMS")
    account_sid = models.CharField(max_length=64, blank=True, verbose_name="Twilio account SID")
    auth_token = models.TextField(blank=True, editable=False)
    sender = models.CharField(max_length=20, blank=True, verbose_name="Sender", help_text="A Twilio number such as +15005550006, or a sender name such as LEJJA where allowed")
    messaging_service_sid = models.CharField(max_length=64, blank=True, verbose_name="Messaging service SID (optional)")
    balance = models.PositiveIntegerField(default=0, verbose_name="SMS balance", help_text="Messages left, typed after topping up")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        verbose_name = "SMS keys"


BACKUP_STATES = [("making", "Being made"), ("ready", "Complete"), ("failed", "Failed")]


class Backup(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    state = models.CharField(max_length=10, choices=BACKUP_STATES, default="making")
    kind = models.CharField(max_length=10, default="manual", help_text="manual or nightly")
    file_name = models.CharField(max_length=120, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    seconds = models.PositiveIntegerField(default=0)
    summary = models.CharField(max_length=300, blank=True)
    error = models.CharField(max_length=300, blank=True)
    made_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Backup {timezone.localtime(self.created_at):%Y-%m-%d %H:%M}"

    @property
    def size_label(self):
        size = float(self.size)
        for unit in ("bytes", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "bytes" else f"{size:.1f} {unit}"
            size /= 1024


RESTORE_STATES = [("waiting", "Waiting for a second admin"), ("approved", "Approved"), ("refused", "Refused")]


class RestoreRequest(models.Model):
    """A restore needs a second admin to approve it. The restore itself runs on the server with restore.py."""

    backup = models.ForeignKey(Backup, on_delete=models.CASCADE, related_name="restores")
    asked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    reason = models.CharField(max_length=200)
    state = models.CharField(max_length=10, choices=RESTORE_STATES, default="waiting")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    shop = models.CharField(max_length=150, blank=True)
    message = models.TextField(max_length=3000)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    handled_at = models.DateTimeField(null=True, blank=True)
    handled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}: {self.message[:40]}"


class Testimonial(models.Model):
    """What a shop owner says about Lejja, sent from the website. Hidden until an admin makes it active."""

    name = models.CharField(max_length=80)
    shop = models.CharField(max_length=120, blank=True)
    area = models.CharField(max_length=80, blank=True)
    message = models.TextField(max_length=400)
    active = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name}: {self.message[:40]}"
