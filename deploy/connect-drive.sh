#!/usr/bin/env bash
# Connects the nightly backup to Google Drive. Run it once, as root, through a tunnel,
# so that Google's answer reaches rclone from the browser on your own computer:
#   ssh -t -L 53682:127.0.0.1:53682 <server> /opt/stanimo-na-16/connect-drive.sh
set -euo pipefail
umask 077

export RCLONE_CONFIG=/etc/stanimo-na-16/rclone.conf
env_file=/etc/stanimo-na-16/backup.env

read -rp "Client ID: " client_id
read -rsp "Client secret (stays hidden while you paste it): " client_secret
echo

# drive.file: rclone sees only the files that it made, not the rest of the Drive.
# use_trash: old copies are deleted at once, and do not wait in the trash for 30 days.
cat > "$RCLONE_CONFIG" <<CONF
[drive]
type = drive
client_id = $client_id
client_secret = $client_secret
scope = drive.file
use_trash = false
CONF
rclone config reconnect --auto-confirm drive:
rclone mkdir --retries 1 --low-level-retries 1 drive:stanimo-na-16

if [ ! -e "$env_file" ]; then
    printf 'RESTIC_REPOSITORY=rclone:drive:stanimo-na-16\nRESTIC_PASSWORD=%s\n' "$(openssl rand -hex 24)" > "$env_file"
fi
set -a && . "$env_file" && set +a
restic cat config > /dev/null 2>&1 || restic init

echo
echo "Connected. Keep this password in a password manager. Without it nobody can open the copies:"
echo "$RESTIC_PASSWORD"
