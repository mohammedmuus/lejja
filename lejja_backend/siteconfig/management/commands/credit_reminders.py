from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from credit import services as credit
from credit.models import Reminder
from shops.models import Shop


class Command(BaseCommand):
    help = "Texts credit customers who have reminders on: 2 days before payment is due, and on the day. Run once a day."

    def handle(self, *args, **options):
        today = timezone.localdate()
        sent = 0
        for shop in Shop.objects.filter(state="active"):
            for customer, info in credit.balances(shop):
                if not customer.reminders or not customer.phone or info["owed"] <= 0 or not customer.days:
                    continue
                oldest = credit.oldest_unpaid(customer)
                if oldest is None:
                    continue
                due = oldest + timedelta(days=customer.days)
                if (due - today).days not in (2, 0):
                    continue
                if Reminder.objects.filter(customer=customer, created_at__date=today).exists():
                    continue
                try:
                    if credit.remind(customer):
                        sent += 1
                except credit.CreditError:
                    continue
        self.stdout.write(f"Credit reminders sent: {sent}")
