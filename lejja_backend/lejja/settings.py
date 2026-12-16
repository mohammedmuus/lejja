"""
Lejja settings.

One settings file for every environment. Values come from the .env file next
to manage.py. Development values are active there; the production lines are
written out and commented, ready to switch on.
"""
import os
import re
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name, default=""):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value.strip().lower() == "true"


def env_int(name, default=0):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_list(name):
    return [item.strip() for item in env(name).split(",") if item.strip()]


# Core
SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is missing from .env")

DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS") or ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")
SITE_URL = env("SITE_URL", "http://127.0.0.1:8000").rstrip("/")

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "accounts",
    "audit",
    "siteconfig",
    "emails",
    "outbox",
    "shops",
    "stock",
    "sales",
    "expenses",
    "credit",
    "cashbook",
    "reports",
    "billing",
    "support",
    "voice",
    "website",
    "shopapp",
    "dashboard",
    "rest_framework",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "lejja.middleware.FriendlyErrorsMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "audit.middleware.BlockedAddressMiddleware",
    "lejja.middleware.AreaSessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "lejja.middleware.SecurityHeadersMiddleware",
    "lejja.middleware.LanguageMiddleware",
    "lejja.middleware.LinkPreviewMiddleware",
    "api.middleware.AppVersionMiddleware",
    "lejja.middleware.PrivatePathMiddleware",
    "accounts.middleware.StaffAreaMiddleware",
    "shopapp.middleware.ShopAreaMiddleware",
    "lejja.middleware.HtmlMinifyMiddleware",
]

ROOT_URLCONF = "lejja.urls"
WSGI_APPLICATION = "lejja.wsgi.application"
ASGI_APPLICATION = "lejja.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "lejja.context_processors.site",
                "shopapp.context.shop",
                "dashboard.context.nav",
            ],
            "builtins": ["lejja.templatetags.lj"],
        },
    },
]

# Database: SQLite on the development machine and on the demo server.
# PostgreSQL lines are ready for a paid server.
if env("DB_ENGINE", "sqlite") == "postgres":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
            "CONN_HEALTH_CHECKS": True,
        }
    }
else:
    # WAL is quick on a computer's own disk, but it needs shared memory between
    # processes, which network disks such as PythonAnywhere's do not give. There,
    # SQLITE_JOURNAL=DELETE keeps every worker reading the same committed data.
    SQLITE_JOURNAL = "DELETE" if env("SQLITE_JOURNAL", "WAL").upper() == "DELETE" else "WAL"
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "CONN_MAX_AGE": 0,
            "OPTIONS": {
                "transaction_mode": "IMMEDIATE",
                "timeout": 20,
                "init_command": f"PRAGMA journal_mode={SQLITE_JOURNAL};PRAGMA synchronous={'NORMAL' if SQLITE_JOURNAL == 'WAL' else 'FULL'};",
            },
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Cache: memory on the development machine and the demo server.
REDIS_URL = env("REDIS_URL")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
    SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Accounts. Shop owners and staff sign in with a one-time code; platform
# admins use a password plus an emailed code.
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "shopapp:signin"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Language and time. English and Kiswahili come from lejja/words.py.
LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Dar_es_Salaam"
USE_I18N = False
USE_TZ = True

# Static and media
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"


def _static_headers(headers, path, url):
    """Chat apps load share cards and icons from other sites."""
    headers["Cross-Origin-Resource-Policy"] = "cross-origin"


WHITENOISE_ADD_HEADERS_FUNCTION = _static_headers
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# Receipt photos and other shop files. Served only through views that check who is asking.
PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"
BACKUP_ROOT = BASE_DIR / "backups"
BACKUPS_KEPT = env_int("BACKUPS_KEPT", 30)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_PERMISSIONS = 0o644

# Email
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST")
EMAIL_PORT = env_int("EMAIL_PORT", 465)
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Lejja <info@lejja.co.tz>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# Payments and SMS. Both are set from Admin settings in the management
# portal (keys, and off, sandbox or live). Nothing is read from here.

# Secret part of the links a free outside scheduler opens for reminders and
# the nightly backup, for hosting without scheduled tasks. Empty turns them off.
TASK_KEY = env("TASK_KEY")

# Security
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
SESSION_COOKIE_SECURE = env_bool("SECURE_COOKIES", False)
CSRF_COOKIE_SECURE = env_bool("SECURE_COOKIES", False)
SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if env_bool("BEHIND_PROXY", False) else None
SESSION_COOKIE_NAME = "lj_shop"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 30
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# The platform admin portal sits at a path only the team knows. MANAGEMENT_IPS,
# separated by commas, limits it to those addresses; everyone else gets a
# plain not found page.
MANAGEMENT_PATH = re.sub(r"[^a-z0-9-]", "", env("MANAGEMENT_PATH", "management").lower()) or "management"
MANAGEMENT_IPS = [ip.strip() for ip in env("MANAGEMENT_IPS").split(",") if ip.strip()]

# Mobile app API: bearer tokens only, JSON in and out, one error shape.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["api.auth.BearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["api.auth.IsShopMember"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser", "rest_framework.parsers.FormParser", "rest_framework.parsers.MultiPartParser"],
    "EXCEPTION_HANDLER": "api.errors.handle_errors",
    "UNAUTHENTICATED_USER": "django.contrib.auth.models.AnonymousUser",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle", "rest_framework.throttling.UserRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": env("API_ANON_RATE", "120/min"), "user": env("API_USER_RATE", "1200/min")},
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "WARNING")},
}
CSRF_FAILURE_VIEW = "website.views.csrf_failure"

# Key for the scheduled-job links (/cron/<job>/?key=...). Leave empty to turn the links off.
CRON_KEY = env("CRON_KEY")
