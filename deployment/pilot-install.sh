#!/usr/bin/env bash
# First-install owner-only pilot. No TosBot changes. Retain data on failure.
set -Eeuo pipefail
umask 077
export LC_ALL=C SYSTEMD_PAGER=cat SYSTEMD_COLORS=0
REV="${1:?usage: pilot-install.sh EXPECTED_SHA --install-pilot}"
test "${2:-}" = --install-pilot
[[ "$REV" =~ ^[a-f0-9]{40}$ ]]
test "$(id -u)" = 0
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test "$(git -C "$ROOT" rev-parse HEAD)" = "$REV"
test -z "$(git -C "$ROOT" status --porcelain)"
exec 9>/run/multitek-workforce-pilot.lock
flock -n 9
U=multitek-workforce
BUILD=multitek-workforce-stage
APP=/opt/multitek-workforce
DATA=/var/lib/multitek-workforce
CONF=/etc/multitek-workforce
API=multitek-workforce-api.service
WORKER=multitek-workforce-worker.service
units=("$API" "$WORKER")
existing=(tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service)
health_existing() {
    for svc in "${existing[@]}"; do printf '%s: ' "$svc"; systemctl is-active "$svc"; done
}
echo "=== PILOT PREFLIGHT ==="
health_existing
PID=$(systemctl show tosbot-ai.service -p MainPID --value)
BOT=/opt/tosbot-ai/src/tosbot_ai/bot.py
BOT_SHA=$(sha256sum "$BOT" | cut -d' ' -f1)
test "$BOT_SHA" = 08773f7061da64835eebaa2e9ab6abc385bb3a3098b8384c4ef1a1159813b599
test -z "$(ss -H -ltn 'sport = :8876')"
# First install only: never overwrite an earlier install or reuse unknown users.
for path in "$APP" "$DATA" "$CONF"; do
    test ! -e "$path" && test ! -L "$path"
done
if getent passwd "$U" >/dev/null || getent group "$U" >/dev/null; then
    echo "ABORT: pilot account/group already exists; inspect existing installation"
    exit 1
fi
getent passwd "$BUILD" >/dev/null
for unit in "${units[@]}"; do
    test "$(systemctl show "$unit" -p LoadState --value)" = not-found
    test ! -e "/etc/systemd/system/$unit"
    test ! -L "/etc/systemd/system/$unit"
    test ! -e "/etc/systemd/system/$unit.d"
    test ! -L "/etc/systemd/system/$unit.d"
done
for cmd in git python3 ffmpeg ffprobe flock tar; do command -v "$cmd"; done
python3 -I - <<'PY'
import shutil
for p in ("/opt","/var/lib","/etc"):
    free=shutil.disk_usage(p).free
    print(f"{p}: {free/1024**3:.2f} GiB available")
    if free<8*1024**3:
        raise SystemExit("ABORT: pilot install needs 8 GiB available")
with open("/proc/meminfo") as f:
    available=next(int(line.split()[1])*1024 for line in f if line.startswith("MemAvailable:"))
if available<3*1024**3:
    raise SystemExit("ABORT: pilot install needs 3 GiB available RAM")
PY
units_created=()
fail_cleanup() {
    rc=$?
    if (( rc != 0 )); then
        for unit in "${units_created[@]}"; do
            systemctl stop "$unit" 2>/dev/null || true
            systemctl disable "$unit" 2>/dev/null || true
        done
        echo "PILOT INSTALL FAILED: new units stopped/disabled where possible; files retained for inspection."
        echo "Do not rerun first-install or delete state blindly."
    fi
}
trap fail_cleanup EXIT
echo "=== ROOT-OWNED RELEASE / DEDICATED ACCOUNT ==="
useradd --system --user-group --no-create-home --home-dir "$DATA" --shell /usr/sbin/nologin "$U"
install -d -m 0755 "$APP"
git -C "$ROOT" archive "$REV" workforce integrations requirements-target-20261212.txt | tar --no-same-owner -x -C "$APP"
printf '%s\n' "$REV" > "$APP/RELEASE_SHA"
chmod 0644 "$APP/RELEASE_SHA"
chmod -R a+rX,go-w "$APP"
# Build with existing unprivileged staging identity; service cannot alter code.
install -d -m 0755 -o "$BUILD" -g "$BUILD" "$APP/.venv"
runuser -u "$BUILD" -- python3 -m venv "$APP/.venv"
runuser -u "$BUILD" -- "$APP/.venv/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r "$APP/requirements-target-20261212.txt"
runuser -u "$BUILD" -- "$APP/.venv/bin/python" -m pip check
chown -hR root:root "$APP"
chmod -R a+rX,go-w "$APP"
test "$(stat -c %u "$APP/.venv")" = 0
# Validate service can import dependencies from the frozen venv without write access.
(cd "$APP"; runuser -u "$U" -- "$APP/.venv/bin/python" -B -c 'import fastapi,uvicorn,PIL; import workforce.api,workforce.worker')
runuser -u "$U" -- test ! -w "$APP"
runuser -u "$U" -- test ! -w "$APP/.venv"
install -d -m 0700 -o "$U" -g "$U" "$DATA"
install -d -m 0700 "$CONF"
python3 -I - "$CONF/workforce.env" <<'PY'
import secrets,sys
from pathlib import Path
with Path(sys.argv[1]).open("x") as f:
    f.write("WF_DATA=/var/lib/multitek-workforce\nWF_OWNER_TOKEN="+secrets.token_urlsafe(48)+"\nWF_TOSBOT_TOKEN="+secrets.token_urlsafe(48)+"\nWF_LLM_ENABLED=0\n")
PY
chmod 0600 "$CONF/workforce.env"
echo "=== INSTALL PILOT UNITS ==="
for pair in "workforce-api.service:$API" "workforce-worker.service:$WORKER"; do
    src="${pair%%:*}"; unit="${pair#*:}"
    install -m 0644 "$ROOT/deployment/pilot/$src" "/etc/systemd/system/$unit"
    units_created+=("$unit")
done
systemd-analyze verify "/etc/systemd/system/$API" "/etc/systemd/system/$WORKER"
systemctl daemon-reload
systemctl start "$API" "$WORKER"
echo "=== REAL PILOT HTTP CAMPAIGN QA ==="
runuser -u "$U" -- "$APP/.venv/bin/python" -B -c 'from PIL import Image,ImageDraw; import sys; im=Image.new("RGB",(1280,720),"#14243b"); ImageDraw.Draw(im).text((140,150),"MULTITEK PILOT QA - SYNTHETIC",fill="white"); im.save(sys.argv[1])' "$DATA/sample.png"
python3 -I "$ROOT/deployment/smoke_client.py" "$CONF/workforce.env" "$DATA" "$U"
echo "=== RECHECK EXISTING SERVICES ==="
health_existing
test "$(systemctl show tosbot-ai.service -p MainPID --value)" = "$PID"
test "$(sha256sum "$BOT" | cut -d' ' -f1)" = "$BOT_SHA"
for unit in "${units[@]}"; do
    systemctl is-active "$unit"
    systemctl show "$unit" -p Id -p ActiveState -p MemoryPeak -p CPUUsageNSec
done
systemctl enable "$API" "$WORKER"
for unit in "${units[@]}"; do systemctl is-enabled "$unit"; done
free -h
df -h "$DATA"
systemctl --failed --no-pager
echo "WORKFORCE PERMANENT PILOT: PASS ($REV)"
echo "TOSBOT PID / SOURCE: unchanged; Telegram adapter not activated."
echo "Three synthetic QA jobs retained. No publication, LLM off."
trap - EXIT
