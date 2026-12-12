from django.core.management.base import BaseCommand

from billing.services import send_reminders


class Command(BaseCommand):
    help = "Texts shop owners whose plan ends in a few days or today. Safe to run more than once a day."

    def handle(self, *args, **options):
        self.stdout.write(f"Plan reminders sent: {send_reminders()}")
