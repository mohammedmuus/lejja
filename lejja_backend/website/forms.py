import time

from django import forms
from django.core import signing

FORM_SALT = "lejja.contact"
MIN_SECONDS = 3
MAX_SECONDS = 60 * 60 * 3


def contact_stamp():
    return signing.dumps(int(time.time()), salt=FORM_SALT)


def human(raw, data):
    """False when the hidden trap field was filled, or the form came back too fast or too late."""
    try:
        elapsed = time.time() - int(signing.loads(raw.get("stamp", ""), salt=FORM_SALT))
        bad = elapsed < MIN_SECONDS or elapsed > MAX_SECONDS
    except (signing.BadSignature, TypeError, ValueError):
        bad = True
    return not (bad or data.get("nickname"))


class ContactForm(forms.Form):
    """The contact form on the landing page. A hidden trap field and a signed time stamp keep robots out."""

    name = forms.CharField(max_length=120)
    phone = forms.CharField(max_length=20)
    shop = forms.CharField(max_length=150, required=False)
    message = forms.CharField(max_length=3000, min_length=5)
    nickname = forms.CharField(required=False, max_length=50)
    stamp = forms.CharField(required=False)

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_shop(self):
        return " ".join(self.cleaned_data.get("shop", "").split())

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()
        if not all(c.isdigit() or c in " +-()" for c in phone) or sum(c.isdigit() for c in phone) < 9:
            raise forms.ValidationError("Type a phone number using digits only.")
        return phone

    def clean_message(self):
        return self.cleaned_data["message"].strip()

    def clean(self):
        data = super().clean()
        try:
            elapsed = time.time() - int(signing.loads(self.data.get("stamp", ""), salt=FORM_SALT))
            bad = elapsed < MIN_SECONDS or elapsed > MAX_SECONDS
        except (signing.BadSignature, TypeError, ValueError):
            bad = True
        if bad or data.get("nickname"):
            raise forms.ValidationError("Please try that again.")
        return data


class TestimonialForm(forms.Form):
    """A shop owner's few words for the website. The same trap field and time stamp as the contact form."""

    name = forms.CharField(max_length=80)
    shop = forms.CharField(max_length=120, required=False)
    area = forms.CharField(max_length=80, required=False)
    message = forms.CharField(max_length=400, min_length=15)
    nickname = forms.CharField(required=False, max_length=50)
    stamp = forms.CharField(required=False)

    def clean_name(self):
        return " ".join(self.cleaned_data["name"].split())

    def clean_shop(self):
        return " ".join(self.cleaned_data.get("shop", "").split())

    def clean_area(self):
        return " ".join(self.cleaned_data.get("area", "").split())

    def clean_message(self):
        text = " ".join(self.cleaned_data["message"].split())
        if "http://" in text.lower() or "https://" in text.lower() or "www." in text.lower():
            raise forms.ValidationError("Please leave links out.")
        return text

    def clean(self):
        data = super().clean()
        if not human(self.data, data):
            raise forms.ValidationError("Please try that again.")
        return data
