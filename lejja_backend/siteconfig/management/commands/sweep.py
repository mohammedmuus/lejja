from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.closing import erase_due
from accounts.models import CodePause, LoginCode
from api.models import AppSession, DownloadTicket


class Command(BaseCommand):
    help = "Removes used sign in codes, old download links and long-ended phone sessions."

    def handle(self, *args, **options):
        now = timezone.now()
        a = LoginCode.objects.filter(created_at__lt=now - timedelta(days=2)).delete()[0]
        b = DownloadTicket.objects.filter(created_at__lt=now - timedelta(days=1)).delete()[0]
        c = AppSession.objects.filter(ended_at__lt=now - timedelta(days=90)).delete()[0]
        d = CodePause.objects.filter(updated_at__lt=now - timedelta(days=2)).delete()[0]
        e = erase_due(now)
        self.stdout.write(f"Removed {a} codes, {b} links, {c} sessions and {d} pauses. Erased {e} deleted accounts.")
