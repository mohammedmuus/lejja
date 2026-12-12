"""One place that sends every SMS and email and writes it to the message log."""
from shops.phones import display

from . import sms
from .models import MessageLog


def text(phone_digits, body, kind="other", shop=None, retry=True):
    """Sends an SMS and logs it. A failure is retried once. Returns True when sent."""
    to = display(phone_digits)
    try:
        sms.send(phone_digits, body)
        MessageLog.objects.create(kind=kind, channel="sms", to=to, shop=shop, state="sent")
        return True
    except sms.SmsError as error:
        if str(error) == "off":
            MessageLog.objects.create(kind=kind, channel="sms", to=to, shop=shop, state="off")
            return False
        if retry:
            try:
                sms.send(phone_digits, body)
                MessageLog.objects.create(kind=kind, channel="sms", to=to, shop=shop, state="sent", retried=True)
                return True
            except sms.SmsError as again:
                error = again
        MessageLog.objects.create(kind=kind, channel="sms", to=to, shop=shop, state="failed", detail=str(error)[:300], retried=retry)
        return False


def email(address, subject, template, context=None, kind="other", shop=None, attachments=None):
    from emails.utils import send_branded

    sent = send_branded(address, subject, template, context, attachments=attachments)
    MessageLog.objects.create(kind=kind, channel="email", to=address, shop=shop, state="sent" if sent else "failed")
    return sent


def note(kind, to, shop=None):
    """Records a message shown inside the app, such as the close the day reminder."""
    MessageLog.objects.create(kind=kind, channel="app", to=to, shop=shop, state="sent")
