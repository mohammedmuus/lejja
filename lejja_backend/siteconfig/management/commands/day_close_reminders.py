from django.core.management.base import BaseCommand
from django.utils import timezone

from cashbook.models import DayClose
from outbox.models import MessageLog
from outbox.send import note
from shops.models import Shop


class Command(BaseCommand):
    help = "Notes a close the day reminder for shops that sold today and have not closed. The apps show it."

    def handle(self, *args, **options):
        today = timezone.localdate()
        closed = set(DayClose.objects.filter(day=today).values_list("shop_id", flat=True))
        done = set(MessageLog.objects.filter(kind="day_close", created_at__date=today).values_list("shop_id", flat=True))
        count = 0
        for shop in Shop.objects.filter(state="active", day_end_reminder=True).exclude(pk__in=closed | done).select_related("owner"):
            if not shop.sales.filter(created_at__date=today).exists():
                continue
            note("day_close", shop.owner.contact or shop.name, shop=shop)
            count += 1
        self.stdout.write(f"Close the day reminders: {count}")
