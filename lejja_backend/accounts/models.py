import secrets
import uuid
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone

# Platform admin roles. Super admins can do everything; the others see only
# their own areas of the management portal.
ADMIN_ROLES = [
    ("super", "Super admin"),
    ("finance", "Finance"),
    ("support", "Support"),
]
ROLE_AREAS = {
    "finance": {"dashboard", "shops", "subscriptions", "payments"},
    "support": {"dashboard", "shops", "people", "support", "messages", "testimonials", "voice"},
}
LANG_CHOICES = [("en", "English"), ("sw", "Kiswahili")]
THEME_CHOICES = [("light", "Light"), ("dark", "Dark")]


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        email = self.normalize_email(email).lower() if email else None
        phone = extra.pop("phone", None) or None
        if not email and not phone:
            raise ValueError("A phone number or an email address is required")
        user = self.model(email=email, phone=phone, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email=None, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("admin_role", "super")
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """
    Shop owners, shop staff and the platform team share one table. Shop
    people sign in with a phone number or an email and a password; a code
    sent to that phone or email sets or resets the password. Platform admins
    carry is_staff.
    """

    username = None
    first_name = None
    last_name = None
    name = models.CharField(max_length=120)
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True, help_text="International format, 255712345678")
    admin_role = models.CharField(max_length=10, choices=ADMIN_ROLES, blank=True)
    lang = models.CharField(max_length=2, choices=LANG_CHOICES, blank=True)
    theme = models.CharField(max_length=5, choices=THEME_CHOICES, blank=True)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    failed_logins = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    session_mark = models.CharField(max_length=32, blank=True, help_text="Changes on sign out everywhere, which ends every app session")
    delete_after = models.DateTimeField(null=True, blank=True, help_text="Set when the person asks to delete the account. Signing in before this time keeps it.")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]
    objects = UserManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name or self.email or self.phone or "Account"

    @property
    def initials(self):
        parts = [p for p in self.name.split() if p][:2]
        return "".join(p[0] for p in parts).upper() or "L"

    @property
    def contact(self):
        return self.phone_display or self.email or ""

    @property
    def phone_display(self):
        from shops.phones import display

        return display(self.phone) if self.phone else ""

    def is_locked(self):
        return bool(self.locked_until and self.locked_until > timezone.now())

    def can_admin(self, area):
        """Management areas this admin may open."""
        if not self.is_active or not self.is_staff:
            return False
        if self.is_superuser or self.admin_role == "super":
            return True
        return area in ROLE_AREAS.get(self.admin_role, set())

    @property
    def is_super_admin(self):
        return self.is_active and self.is_staff and (self.is_superuser or self.admin_role == "super")


CODE_PURPOSES = [("signin", "Sign in"), ("signup", "Sign up"), ("reset", "Set or reset password"), ("invite", "Staff invitation"),
                 ("staff_login", "Admin sign in")]
# An invitation waits for the staff member longer than a code they asked for themselves.
INVITE_HOURS = 48
TEMP_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
TEMP_LENGTH = 8
# Opening an account, an invitation and a forgotten password all send a temporary password; the person then chooses their own.
TEMP_PURPOSES = ("signup", "invite", "reset")


def temp_code():
    return "".join(secrets.choice(TEMP_ALPHABET) for _ in range(TEMP_LENGTH))


def clean_code(code):
    """A code or temporary password as typed: spaces and dashes dropped, letters in capitals."""
    return "".join(ch for ch in str(code or "") if ch.isalnum()).upper()[:12]


def looks_like_code(code):
    """Six digits, or a temporary password of eight letters and numbers."""
    code = clean_code(code)
    return (len(code) == 6 and code.isdigit()) or (len(code) == TEMP_LENGTH and all(ch in TEMP_ALPHABET for ch in code))
CHANNELS = [("sms", "SMS"), ("email", "Email")]


class LoginCode(models.Model):
    """
    A six digit code sent by SMS or email. Stored hashed and used once. A
    sign up code carries the shop details until the code is confirmed.
    """

    id = models.UUIDField(default=uuid.uuid4, primary_key=True, editable=False)
    target = models.CharField(max_length=254, db_index=True, help_text="The phone number or email the code went to")
    channel = models.CharField(max_length=5, choices=CHANNELS)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.CASCADE, related_name="login_codes")
    purpose = models.CharField(max_length=12, choices=CODE_PURPOSES)
    payload = models.JSONField(default=dict, blank=True)
    code_hash = models.CharField(max_length=200)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @classmethod
    def issue(cls, target, channel, purpose, user=None, payload=None):
        cls.objects.filter(target=target, purpose=purpose, used_at__isnull=True).update(used_at=timezone.now())
        if purpose in TEMP_PURPOSES:
            # A temporary password: eight letters and numbers that cannot be mistaken for each other.
            code = temp_code()
        else:
            code = f"{secrets.randbelow(1000000):06d}"
        obj = cls.objects.create(target=target, channel=channel, purpose=purpose, user=user, payload=payload or {}, code_hash=make_password(code))
        return obj, code

    def lifetime(self):
        from siteconfig.models import PlatformSettings

        if self.purpose == "invite":
            return timedelta(hours=INVITE_HOURS)
        minutes = 10 if self.purpose == "staff_login" else PlatformSettings.load().code_minutes
        return timedelta(minutes=minutes)

    def is_valid(self):
        from siteconfig.models import PlatformSettings

        tries = PlatformSettings.load().code_tries
        return self.used_at is None and self.attempts < tries and timezone.now() - self.created_at < self.lifetime()

    def verify(self, code, use=True):
        """True when the code is right. use=False checks a temporary password without spending it."""
        if not self.is_valid():
            return False
        self.attempts += 1
        ok = check_password(clean_code(code), self.code_hash)
        if ok and use:
            self.used_at = timezone.now()
        elif ok:
            self.attempts -= 1
        self.save(update_fields=["attempts", "used_at"])
        return ok


class CodePause(models.Model):
    """After too many wrong codes, a phone or email waits before asking again."""

    target = models.CharField(max_length=254, unique=True)
    wrong = models.PositiveSmallIntegerField(default=0)
    paused_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
