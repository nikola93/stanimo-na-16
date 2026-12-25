#!/usr/bin/env bash
# Deploys the last commit to the server in one command: step 3 of "Deployment" in README.md, from a computer that
# reaches the server with ssh.
#
#   deploy/deploy.sh             build the frontend, copy everything, migrate, restart and check the site
#   deploy/deploy.sh --dry-run   change nothing on the site, only show what would change
#   deploy/deploy.sh --nginx     also install deploy/nginx.conf, which is otherwise only compared
#
# DEPLOY_HOST is the ssh host of the server (default: orasac), as root or with sudo without a password.
#
# The backend and deploy/ go to the server as they are in the last commit, so uncommitted changes and local files
# such as backend/media never do. Everything is unpacked in a temporary folder on the server and copied from there
# by the server's own rsync, so the rsync of this computer does not matter (macOS has a different one).
set -euo pipefail

host="${DEPLOY_HOST:-orasac}"
site="https://bezbednagradnja.org"
dry_run=false
nginx=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) dry_run=true ;;
    --nginx) nginx=true ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done

cd "$(dirname "$0")/.."
step() { printf '\n== %s\n' "$*"; }

step "Checks"
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  if $dry_run; then
    echo "Uncommitted changes are left out: only the last commit is deployed."
  else
    echo "There are uncommitted changes. Commit them first: only the last commit is deployed." >&2
    exit 1
  fi
fi
git fetch --quiet origin main || echo "Warning: could not reach GitHub."
if [[ "$(git rev-parse HEAD)" != "$(git rev-parse --verify --quiet origin/main || true)" ]]; then
  echo "Warning: this commit is not origin/main. Push it, so that GitHub has what the server runs."
fi
commit=$(git rev-parse HEAD)
echo "Commit: $(git log -1 --format='%h %s')"
sudo=$(ssh "$host" 'if [ "$(id -u)" -eq 0 ]; then echo; else echo "sudo -n"; fi')
echo "Server: $host${sudo:+ (with sudo)}"

step "Frontend"
if [[ ! -f frontend/.env.production.local ]]; then
  echo "Warning: frontend/.env.production.local is missing, so the map will have no satellite view."
fi
(cd frontend && npm ci --no-audit --no-fund --loglevel=error && npm run build)

step "Upload"
stage=$(ssh "$host" 'mktemp -d /tmp/stanimo-deploy.XXXXXX')
# shellcheck disable=SC2029 # The folder is filled in here, on purpose.
trap 'ssh "$host" "rm -rf $stage"' EXIT
# shellcheck disable=SC2029
git archive --format=tar HEAD backend deploy | ssh "$host" "tar -x -C $stage"
# ustar and COPYFILE_DISABLE leave out what macOS adds to files: extended attributes and ._ files.
# shellcheck disable=SC2029
COPYFILE_DISABLE=1 tar --format=ustar -c -f - -C frontend/dist . | ssh "$host" "mkdir $stage/web && tar -x -C $stage/web"
echo "Unpacked in $host:$stage, which is removed at the end."

if $dry_run; then
  step "What would change on the server"
else
  step "On the server"
fi
# shellcheck disable=SC2029 # Filled in here, on purpose.
ssh "$host" "$sudo bash -s -- $stage $commit $dry_run $nginx" <<'REMOTE'
set -euo pipefail
stage="$1" commit="$2" dry_run="$3" install_nginx="$4"
app=/opt/stanimo-na-16
web=/var/www/stanimo-na-16
site_conf=/etc/nginx/sites-available/stanimo-na-16

if [ -f "$app/REVISION" ]; then
  echo "The server runs $(cat "$app/REVISION")."
fi
# By content, not by time, and readable for the user of the site whatever the modes of the files were.
# shellcheck disable=SC2054 # The comma belongs to --chmod.
copy=(rsync --recursive --links --perms --checksum --chmod=u=rwX,go=rX --exclude __pycache__ --itemize-changes)
if $dry_run; then
  copy+=(--dry-run)
fi
echo "backend/:"
"${copy[@]}" --delete --exclude /.env --exclude /media "$stage/backend/" "$app/backend/"
echo "deploy/:"
"${copy[@]}" --delete "$stage/deploy/" "$app/deploy/"
echo "frontend/dist/:"
# Without --delete: a page that is already open still finds its old files.
"${copy[@]}" "$stage/web/" "$web/"

changed_units=()
for unit in "$stage"/deploy/*.service "$stage"/deploy/*.timer; do
  target="/etc/systemd/system/$(basename "$unit")"
  if ! cmp -s "$unit" "$target"; then
    if [ -f "$target" ]; then
      diff -u "$target" "$unit" || true
    else
      echo "New: $target"
    fi
    changed_units+=("$unit")
  fi
done
nginx_changed=false
if ! cmp -s "$stage/deploy/nginx.conf" "$site_conf"; then
  diff -u "$site_conf" "$stage/deploy/nginx.conf" || true
  nginx_changed=true
fi

if $dry_run; then
  echo
  echo "Dry run: nothing was changed. Above, >f is a file that would be copied (+++ when it is new), .f...p only"
  echo "its mode would change, and *deleting would be removed. A diff is a configuration file that would change."
  exit 0
fi

started="$(date '+%Y-%m-%d %H:%M:%S')"
ln -sfn /etc/stanimo-na-16/backend.env "$app/backend/.env"
install -m 755 "$app/deploy/backup.sh" "$app/deploy/connect-drive.sh" "$app/"
"$app/venv/bin/pip" install --quiet --disable-pip-version-check -r "$app/backend/requirements.txt"
cd "$app/backend"
runuser -u stanimo -- ../venv/bin/python manage.py migrate --noinput
# Before the restart: the new code looks for the new names of the static files.
../venv/bin/python manage.py collectstatic --noinput --verbosity 0

if [ ${#changed_units[@]} -gt 0 ]; then
  install -m 644 "${changed_units[@]}" /etc/systemd/system/
  systemctl daemon-reload
fi
systemctl restart stanimo-na-16

answers() {
  "$app/venv/bin/python" - <<'PYTHON'
import sys
import urllib.request

request = urllib.request.Request(
    "http://127.0.0.1:8016/api/report-options/",
    headers={"Host": "bezbednagradnja.org", "X-Forwarded-Proto": "https"},
)
try:
    urllib.request.urlopen(request, timeout=5)
except Exception as error:
    sys.exit(str(error))
PYTHON
}
for _ in $(seq 30); do
  if answers 2>/dev/null; then
    break
  fi
  sleep 1
done
answers
systemctl is-active --quiet stanimo-na-16
# The service writes errors to its log as plain lines, so they are found by their words.
if journalctl -u stanimo-na-16 --since "$started" --no-pager --quiet | grep -E "Traceback|Internal Server Error|\[ERROR\]"; then
  echo "The backend logged errors after the restart, see above." >&2
  exit 1
fi
echo "$commit" >"$app/REVISION"
echo "The backend runs and answers."

if $nginx_changed; then
  if [ "$install_nginx" = true ]; then
    # nginx also serves other sites here, so a configuration that fails its test must not stay behind.
    previous=$(mktemp)
    cp "$site_conf" "$previous"
    install -m 644 "$stage/deploy/nginx.conf" "$site_conf"
    if nginx -t; then
      systemctl reload nginx
      echo "nginx.conf installed."
      rm -f "$previous"
    else
      install -m 644 "$previous" "$site_conf"
      rm -f "$previous"
      echo "The new nginx.conf failed nginx -t, so the previous one is back." >&2
      exit 1
    fi
  else
    echo "deploy/nginx.conf differs from the server's copy (see above), which was left as it is."
    echo "If the change is wanted, run deploy/deploy.sh --nginx."
  fi
fi
REMOTE

if $dry_run; then
  exit 0
fi

step "The live site"
failed=false
for path in / /prijava /api/report-options/ /api/cases/ /admin/login/; do
  if ! curl -fsS -o /dev/null --max-time 20 "$site$path"; then
    echo "Does not open: $site$path" >&2
    failed=true
  fi
done
# The admin must link its CSS with a hash in the name, see STORAGES in backend/config/settings.py.
css=$(curl -fsS --max-time 20 "$site/admin/login/" | grep -oE '/static/theme/admin\.[0-9a-f]{12}\.css' | head -n 1 || true)
if [[ -z "$css" ]] || ! curl -fsS -o /dev/null --max-time 20 "$site$css"; then
  echo "The admin does not load its CSS by a hashed name." >&2
  failed=true
fi
if $failed; then
  exit 1
fi
echo "Deployed $(git log -1 --format='%h') to $site."
