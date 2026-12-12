"""
Six digit codes for shop people. A phone number gets an SMS and an email
address gets an email. A code works for a few minutes, a new one can be asked
for after a short wait, and too many wrong codes pause that phone or email.
"""
from datetime import timedelta

from django.utils import timezone

from shops.phones import is_email, normalise

from .models import CodePause, LoginCode


class CodeError(Exception):
    def __init__(self, message, wait=0, recent=False):
        super().__init__(message)
        self.wait = wait
        # True when a code went out a moment ago and still works
        self.recent = recent


def settings_():
    from siteconfig.models import PlatformSettings

    return PlatformSettings.load()


def clean_target(value):
    """An email in lower case, or a phone number as 255 digits. Empty when it is neither."""
    value = (value or "").strip()
    if is_email(value):
        return value.lower()
    return normalise(value) or ""


def paused_for(target):
    pause = CodePause.objects.filter(target=target, paused_until__gt=timezone.now()).first()
    return int((pause.paused_until - timezone.now()).total_seconds()) + 1 if pause else 0


def send(target, purpose, user=None, payload=None, lang="sw"):
    """Sends a new code, unless the target is paused or asked a moment ago."""
    from outbox.send import email, text

    config = settings_()
    wait = paused_for(target)
    if wait:
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", wait)
    last = LoginCode.objects.filter(target=target, purpose=purpose).order_by("-created_at").first()
    if last is not None and last.used_at is None:
        since = (timezone.now() - last.created_at).total_seconds()
        if since < config.resend_seconds:
            wait = int(config.resend_seconds - since) + 1
            raise CodeError("Wait a moment before asking for a new code.", wait, recent=True)
    channel = "email" if is_email(target) else "sms"
    record, code = LoginCode.issue(target, channel, purpose, user=user, payload=payload)
    minutes = config.code_minutes
    if channel == "sms":
        body = (f"{code} ni namba yako ya kuingia Lejja. Inaisha baada ya dakika {minutes}. Usimpe mtu yeyote."
                if lang == "sw" else f"{code} is your Lejja code. It ends in {minutes} minutes. Do not share it with anyone.")
        text(target, body, kind="code")
    else:
        subject = f"{code} ni namba yako ya Lejja" if lang == "sw" else f"{code} is your Lejja code"
        email(target, subject, "shop_code", {"code": code, "minutes": minutes, "lang": lang}, kind="code")
    return record


def check(target, purpose, code):
    """The code record when the code is right, else raises CodeError. Wrong codes count toward a pause."""
    config = settings_()
    wait = paused_for(target)
    if wait:
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", wait)
    record = LoginCode.objects.filter(target=target, purpose=purpose, used_at__isnull=True).order_by("-created_at").first()
    code = (code or "").strip()
    if record is not None and code.isdigit() and len(code) == 6 and record.verify(code):
        CodePause.objects.filter(target=target).delete()
        return record
    pause, _ = CodePause.objects.get_or_create(target=target)
    pause.wrong += 1
    if pause.wrong >= config.code_tries:
        pause.wrong = 0
        pause.paused_until = timezone.now() + timedelta(minutes=config.pause_minutes)
        pause.save(update_fields=["wrong", "paused_until", "updated_at"])
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", config.pause_minutes * 60)
    pause.save(update_fields=["wrong", "updated_at"])
    if record is not None and not record.is_valid():
        raise CodeError("That code has ended. Ask for a new one.")
    raise CodeError("That code is not right. Check it and try again.")
