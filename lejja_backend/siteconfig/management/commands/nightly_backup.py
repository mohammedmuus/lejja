from django.core.management.base import BaseCommand

from siteconfig import backups


class Command(BaseCommand):
    help = "Makes the nightly backup and keeps the newest ones (BACKUPS_KEPT, 30 by default)."

    def handle(self, *args, **options):
        if backups.busy():
            self.stdout.write("A backup is already being made.")
            return
        from siteconfig.models import Backup

        backup = Backup.objects.create(kind="nightly")
        backups.make(backup)
        self.stdout.write(f"Backup {backup.state}: {backup.file_name or backup.error}")
