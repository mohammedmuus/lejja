"""
Six digit codes for shop people. A phone number gets an SMS and an email
address gets an email. A code works for a few minutes, a new one can be asked
for after a short wait, and too many wrong codes pause that phone or email.
"""
from datetime import timedelta

from django.utils import timezone

from shops.phones import is_email, normalise

from .models import CodePause, LoginCode, looks_like_code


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


def _sms(purpose, code, minutes, lang, extra):
    sw = lang == "sw"
    if purpose == "invite":
        hours = extra.get("hours", 48)
        return (f"{extra.get('owner', '')} amekuongeza kwenye {extra.get('shops', 'duka')} katika Lejja. Nenosiri lako la muda ni {code}. "
                f"Ingia {extra.get('link', '')} kwa namba hii ya simu na nenosiri hilo, kisha uchague nenosiri lako. Linafanya kazi kwa saa {hours}." if sw else
                f"{extra.get('owner', '')} added you to {extra.get('shops', 'a shop')} on Lejja. Your temporary password is {code}. "
                f"Sign in at {extra.get('link', '')} with this number and that password, then choose your own. It works for {hours} hours.")
    link = extra.get("link", "")
    if purpose == "reset":
        return (f"Nenosiri lako la muda la Lejja ni {code}. Liandike {link} kisha uchague nenosiri jipya. Linaisha baada ya dakika {minutes}. Usimpe mtu yeyote." if sw else
                f"Your temporary Lejja password is {code}. Type it at {link} and choose a new password. It ends in {minutes} minutes. Do not share it with anyone.")
    if purpose == "signup":
        return (f"Nenosiri lako la muda la kufungua duka Lejja ni {code}. Liandike {link} kisha uchague nenosiri lako. Linaisha baada ya dakika {minutes}. Usimpe mtu yeyote." if sw else
                f"Your temporary password to open your shop on Lejja is {code}. Type it at {link} and choose your own password. It ends in {minutes} minutes. Do not share it with anyone.")
    return (f"{code} ni namba yako ya kuingia Lejja. Inaisha baada ya dakika {minutes}. Usimpe mtu yeyote." if sw else
            f"{code} is your Lejja code. It ends in {minutes} minutes. Do not share it with anyone.")


def _subject(purpose, code, lang):
    sw = lang == "sw"
    if purpose in ("invite", "signup", "reset"):
        return "Nenosiri lako la muda la Lejja" if sw else "Your temporary Lejja password"
    return f"{code} ni namba yako ya Lejja" if sw else f"{code} is your Lejja code"


def send(target, purpose, user=None, payload=None, lang="sw", extra=None):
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
    extra = dict(extra or {})
    if purpose in ("signup", "reset") and "link" not in extra:
        from django.conf import settings as dj
        from django.urls import reverse

        extra["link"] = dj.SITE_URL.rstrip("/") + reverse("shopapp:code")
    if channel == "sms":
        text(target, _sms(purpose, code, minutes, lang, extra), kind="code")
    else:
        email(target, _subject(purpose, code, lang), "shop_code", {"code": code, "minutes": minutes, "lang": lang, "purpose": purpose, **extra}, kind="code")
    return record


def check(target, purpose, code):
    """The code record when the code is right, else raises CodeError. Wrong codes count toward a pause."""
    config = settings_()
    wait = paused_for(target)
    if wait:
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", wait)
    record = LoginCode.objects.filter(target=target, purpose=purpose, used_at__isnull=True).order_by("-created_at").first()
    code = (code or "").strip()
    return _verify(target, record, code, config)


def pending_invite(target):
    """An invitation that still works for this phone or email, if any."""
    record = LoginCode.objects.filter(target=target, purpose="invite", used_at__isnull=True).order_by("-created_at").first()
    return record if record is not None and record.is_valid() else None


def check_set(target, code):
    """
    The code that lets a person set their password: the newest one that still
    works, from an invitation or from asking for a code. Raises CodeError.
    """
    config = settings_()
    wait = paused_for(target)
    if wait:
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", wait)
    records = [r for r in LoginCode.objects.filter(target=target, purpose__in=("reset", "invite"), used_at__isnull=True).order_by("-created_at")[:3]
               if r.is_valid()]
    return _verify(target, records[0] if records else None, code, config)


def peek(target, purposes, code):
    """
    The record when a temporary password is right, without spending it, so the
    person can then choose their own password. Wrong guesses count toward the
    same pause as wrong codes.
    """
    config = settings_()
    wait = paused_for(target)
    if wait:
        raise CodeError("Too many wrong codes. Wait a little, then ask for a new code.", wait)
    records = [r for r in LoginCode.objects.filter(target=target, purpose__in=purposes, used_at__isnull=True).order_by("-created_at")[:3]
               if r.is_valid()]
    return _verify(target, records[0] if records else None, code, config, use=False)


def peek_set(target, code):
    """A temporary password from an invitation or a forgotten password, checked without spending it."""
    return peek(target, ("reset", "invite"), code)


def _verify(target, record, code, config, use=True):
    code = (code or "").strip()
    if record is not None and looks_like_code(code) and record.verify(code, use=use):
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
