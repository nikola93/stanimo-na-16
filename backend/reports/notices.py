"""Notices for the admin, under "Podešavanja": what happened on the server, such as backups and errors.

The server writes everything to its log too (journalctl). This is for a person who only opens the admin.
"""

import logging
import threading
from datetime import timedelta

from django.utils import timezone

MAX_TEXT = 4000
# Notices that only say that something worked, such as a backup, are kept this long.
KEEP_INFO = timedelta(days=30)
# Logged at the level of an error, but only noise: bots that ask for another domain.
IGNORED_LOGGERS = ("django.security.DisallowedHost",)

inside = threading.local()


def notify(source, text, level="error"):
    """Records a notice. An error that is already waiting unread only counts up, so a repeated one fills no list."""
    from .models import Notice

    text, now = text[:MAX_TEXT], timezone.now()
    if level == Notice.Level.INFO:
        # Nothing to do about it, so it is not new in the menu.
        Notice.objects.filter(level=level, source=source, last_at__lt=now - KEEP_INFO).delete()
        return Notice.objects.create(level=level, source=source, text=text, last_at=now, opened_at=now)
    same = Notice.objects.filter(level=level, source=source, text=text, opened_at=None).first()
    if same:
        same.count += 1
        same.last_at = now
        same.save(update_fields=["count", "last_at"])
        return same
    return Notice.objects.create(level=level, source=source, text=text, last_at=now)


class NoticeHandler(logging.Handler):
    """Turns errors from the log into notices. See LOGGING in settings.py."""

    def emit(self, record):
        # Saving a notice could log an error itself.
        if getattr(inside, "active", False) or record.name.startswith(IGNORED_LOGGERS):
            return
        inside.active = True
        try:
            text = record.getMessage()
            if record.exc_info and record.exc_info[1] is not None:
                error = record.exc_info[1]
                # Without the whole traceback, which is in the log of the server.
                text += f"\n{type(error).__name__}: {error}"
            notify(record.name, text)
        except Exception:
            # For example without a database, or inside a transaction that has already failed.
            pass
        finally:
            inside.active = False
