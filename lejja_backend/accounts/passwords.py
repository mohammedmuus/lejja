"""
Passwords for shop owners and staff. A phone number or email and a password
sign a person in. Five wrong passwords lock the account for fifteen minutes.
A person with no password yet, or who forgot it, sets one with a code sent to
their phone or email.
"""
from datetime import timedelta

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.utils import timezone

from shops.phones import is_email

from .models import User, looks_like_code

WRONG_LIMIT = 5
LOCK_MINUTES = 15


class LoginError(Exception):
    """kind: missing (no account), wrong, locked or unset (no password yet)."""

    def __init__(self, message, kind, wait=0):
        super().__init__(message)
        self.kind = kind
        self.wait = wait


def account(target):
    """The shop person with this phone or email, or None."""
    if not target:
        return None
    field = "email" if is_email(target) else "phone"
    return User.objects.filter(**{field: target}, is_active=True, is_staff=False).first()


def problem(password, again=None, user=None):
    """An English message when the password cannot be used, else an empty string."""
    password = password or ""
    if again is not None and password != again:
        return "The two passwords are not the same."
    if len(password) < 8:
        return "Use at least 8 characters for the password."
    if password.isdigit():
        return "Use letters as well as numbers in the password."
    try:
        validate_password(password, user)
    except ValidationError:
        return "That password is too easy to guess. Choose another one."
    if user is not None and user.phone and user.phone[-9:] in password:
        return "Do not use your phone number as the password."
    return ""


def check(target, password):
    """The signed in person, or raises LoginError. The answer for a missing account is clear, as shops asked."""
    user = account(target)
    if user is None:
        raise LoginError("No Lejja account uses this number or email. Open your shop first.", "missing")
    if user.is_locked():
        wait = int((user.locked_until - timezone.now()).total_seconds()) + 1
        raise LoginError("Too many wrong passwords. Wait a few minutes or set a new password.", "locked", wait)
    if not user.has_usable_password():
        from . import codes

        if password and looks_like_code(password):
            try:
                codes.peek_set(target, password)
            except codes.CodeError as error:
                raise LoginError(str(error), "wrong") from None
            raise LoginError("Choose your own password now.", "temp")
        raise LoginError("Set your password first. We will send a code to this number or email.", "unset")
    if not user.check_password(password or ""):
        user.failed_logins += 1
        fields = ["failed_logins"]
        if user.failed_logins >= WRONG_LIMIT:
            user.failed_logins = 0
            user.locked_until = timezone.now() + timedelta(minutes=LOCK_MINUTES)
            fields.append("locked_until")
            user.save(update_fields=fields)
            raise LoginError("Too many wrong passwords. Wait a few minutes or set a new password.", "locked", LOCK_MINUTES * 60)
        user.save(update_fields=fields)
        raise LoginError("The password is not right. Try again or set a new one.", "wrong")
    if user.failed_logins or user.locked_until:
        user.failed_logins, user.locked_until = 0, None
        user.save(update_fields=["failed_logins", "locked_until"])
    return user


def set_new(user, password):
    """Saves a new password, clears any lock and ends every other session."""
    from api.tokens import end_all

    user.set_password(password)
    user.failed_logins, user.locked_until = 0, None
    user.save(update_fields=["password", "failed_logins", "locked_until"])
    end_all(user, "password changed")
