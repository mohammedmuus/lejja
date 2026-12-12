"""Phone numbers are kept as digits with the country code, for example 255712345678."""
import re

TZ = "255"


def normalise(value):
    """255712345678 from 0712 345 678, +255 712 345 678 or 712345678. An international number keeps its own code."""
    raw = str(value or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if raw.startswith("+") or raw.startswith("00"):
        digits = digits[2:] if raw.startswith("00") else digits
        return digits if 9 <= len(digits) <= 15 else ""
    if digits.startswith("0") and len(digits) == 10:
        return TZ + digits[1:]
    if len(digits) == 9 and digits[0] in "67":
        return TZ + digits
    if digits.startswith(TZ) and len(digits) == 12:
        return digits
    return digits if 10 <= len(digits) <= 15 and not digits.startswith("0") else ""


def display(value):
    """0712 345 678 for Tanzanian numbers, +44 7700 900123 style for others."""
    digits = re.sub(r"\D", "", str(value or ""))
    if digits.startswith(TZ) and len(digits) == 12:
        local = "0" + digits[3:]
        return f"{local[:4]} {local[4:7]} {local[7:]}"
    return f"+{digits}" if digits else ""


def masked(value):
    """0754 *** 908 for showing where a code went."""
    shown = display(value)
    if len(shown) >= 10:
        return f"{shown[:4]} *** {shown[-3:]}"
    return shown


def is_email(value):
    return "@" in str(value or "")


def mask_email(value):
    name, _, domain = str(value).partition("@")
    return f"{name[:2]}***@{domain}" if domain else value
