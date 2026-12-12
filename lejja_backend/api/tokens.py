import hashlib
import secrets
import uuid
from datetime import timedelta

from django.core import signing
from django.db import transaction
from django.utils import timezone

from .models import AppSession

ACCESS_SECONDS = 10 * 60
REFRESH_DAYS = 90
SALT = "lejja.api.access"
MAX_ACCESS = 400
MAX_REFRESH = 100


def _hash(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def account_mark(user):
    """A short fingerprint that changes on sign out everywhere, which ends every app session."""
    return _hash(f"{user.pk}:{user.session_mark}")[:32]


def access_for(session):
    return signing.dumps({"s": str(session.id)}, salt=SALT, compress=True)


def start_session(user, request, platform="", device_name="", app_version=""):
    from audit.utils import client_ip

    raw = secrets.token_urlsafe(48)
    session = AppSession.objects.create(
        user=user, refresh_hash=_hash(raw), session_mark=account_mark(user), platform=platform if platform in ("android", "ios") else "",
        device_name=device_name[:80], app_version=app_version[:20], ip=client_ip(request), expires_at=timezone.now() + timedelta(days=REFRESH_DAYS))
    return session, raw


def pair(session, refresh):
    return {"access": access_for(session), "refresh": refresh, "expires_in": ACCESS_SECONDS}


def _session_id(data):
    if not isinstance(data, dict) or set(data) != {"s"} or not isinstance(data["s"], str):
        return None
    try:
        return uuid.UUID(data["s"])
    except ValueError:
        return None


def read_access(token):
    """
    The live session behind an access token, or None. The token must be short,
    carry this server's signature, be under 10 minutes old, name a session that
    has not ended or expired and belong to an active account.
    """
    if not isinstance(token, str) or not token or len(token) > MAX_ACCESS or not token.isascii():
        return None
    try:
        data = signing.loads(token, salt=SALT, max_age=ACCESS_SECONDS)
    except signing.BadSignature:
        return None
    sid = _session_id(data)
    if sid is None:
        return None
    session = AppSession.objects.select_related("user").filter(pk=sid, ended_at__isnull=True).first()
    if session is None or session.expires_at < timezone.now() or not session.user.is_active:
        return None
    if session.session_mark != account_mark(session.user):
        end(session, "signed out everywhere")
        return None
    return session


def rotate(raw, request):
    """Swaps a refresh token for a new pair. Reusing an old refresh token ends that session for good."""
    if not raw or not isinstance(raw, str) or len(raw) > MAX_REFRESH or not raw.isascii():
        return None, None
    digest = _hash(raw)
    with transaction.atomic():
        session = AppSession.objects.select_for_update().filter(refresh_hash=digest).first()
        if session is None:
            stolen = AppSession.objects.select_for_update().filter(previous_hash=digest, ended_at__isnull=True).first()
            if stolen:
                end(stolen, "refresh token reused")
            return None, None
        if session.ended_at or session.expires_at < timezone.now() or not session.user.is_active or session.session_mark != account_mark(session.user):
            if not session.ended_at:
                end(session, "expired")
            return None, None
        new_raw = secrets.token_urlsafe(48)
        session.previous_hash, session.refresh_hash = digest, _hash(new_raw)
        session.last_seen = timezone.now()
        session.expires_at = timezone.now() + timedelta(days=REFRESH_DAYS)
        version = request.headers.get("X-App-Version", "")[:20]
        if version:
            session.app_version = version
        session.save(update_fields=["previous_hash", "refresh_hash", "last_seen", "expires_at", "app_version"])
    return session, new_raw


def end(session, reason):
    AppSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(ended_at=timezone.now(), ended_reason=reason[:40])


def end_all(user, reason):
    """Ends every phone session of an account and every computer sign in."""
    from accounts.models import User

    User.objects.filter(pk=user.pk).update(session_mark=secrets.token_hex(8))
    AppSession.objects.filter(user=user, ended_at__isnull=True).update(ended_at=timezone.now(), ended_reason=reason[:40])
