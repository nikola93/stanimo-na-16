#!/usr/bin/env bash
# Encrypted copy of the database and the photos on another server, run every night by stanimo-na-16-backup.timer.
# Restic reads RESTIC_REPOSITORY, RESTIC_PASSWORD and the storage keys from backup.env.
set -euo pipefail

restic backup --quiet --tag database --stdin-filename database.dump --stdin-from-command -- pg_dump --format=custom stanimo
restic backup --quiet --tag photos /var/lib/stanimo-na-16/media

# Deleted reports and photos disappear from the copies too, after two weeks.
restic forget --quiet --group-by tags --keep-daily 14 --prune
restic check --quiet
