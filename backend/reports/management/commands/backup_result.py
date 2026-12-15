import os

from django.core.management.base import BaseCommand

from reports.notices import notify


class Command(BaseCommand):
    help = "Records whether the nightly backup worked. Systemd runs it after the backup, see deploy/."

    def handle(self, *args, **options):
        # Systemd sets these for ExecStopPost: https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
        result = os.environ.get("SERVICE_RESULT", "")
        if result == "success":
            notify("Rezervna kopija", "Noćna rezervna kopija je napravljena.", level="info")
        else:
            status = os.environ.get("EXIT_STATUS", "")
            notify(
                "Rezervna kopija",
                f"Noćna rezervna kopija nije uspela ({result or 'nepoznat razlog'}"
                f"{f', izlazni kod {status}' if status else ''}). "
                "Na serveru: journalctl -u stanimo-na-16-backup",
            )
