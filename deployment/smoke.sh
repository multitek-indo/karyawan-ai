#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
U=multitek-workforce-stage
STAGE=/var/lib/multitek-workforce-staging
SRC="$STAGE/source"
REV="${1:?usage: smoke.sh EXPECTED_COMMIT}"
[[ "$REV" =~ ^[a-f0-9]{40}$ ]]
test "$(id -u)" = 0
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test "$(git -C "$ROOT" rev-parse HEAD)" = "$REV"
test -z "$(git -C "$ROOT" status --porcelain)"
PY="$STAGE/venv-$REV/bin/python"
test -x "$PY"
test "$(runuser -u "$U" -- git -C "$SRC" rev-parse HEAD)" = "$REV"
test -z "$(runuser -u "$U" -- git -C "$SRC" status --porcelain)"
PORT="${2:-8876}"
[[ "$PORT" = 8876 || "$PORT" = 8877 ]]
test -z "$(ss -H -ltn "sport = :$PORT")"
services=(tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service)
if [[ "$PORT" = 8877 ]]; then
    services+=(multitek-workforce-api.service multitek-workforce-worker.service)
fi
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
DATA=$(mktemp -d "$STAGE/smoke.XXXXXX")
chown "$U:$U" "$DATA"
echo "=== REAL STAGING STORAGE ==="
df -h "$DATA"
runuser -u "$U" -- python3 -I - "$DATA" <<'PY'
import shutil,sys
free=shutil.disk_usage(sys.argv[1]).free
print(f"WF_DATA free: {free/1024**3:.2f} GiB")
if free < 5*1024**3:
    raise SystemExit("ABORT: actual WF_DATA has less than 5 GiB free")
PY
PRIVATE=$(mktemp -d /run/workforce-smoke.XXXXXX)
ENVFILE="$PRIVATE/workforce.env"
API="multitek-workforce-api-smoke-$$"
WORKER="multitek-workforce-worker-smoke-$$"
api_started=0
worker_started=0
cleanup() {
    if (( worker_started )); then systemctl stop "$WORKER" 2>/dev/null || true; fi
    if (( api_started )); then systemctl stop "$API" 2>/dev/null || true; fi
    rm -f -- "$ENVFILE"
    rmdir "$PRIVATE" 2>/dev/null || true
}
trap cleanup EXIT
python3 -I - "$DATA" "$ENVFILE" <<'PY'
import secrets,sys
from pathlib import Path
data,path=sys.argv[1:]
Path(path).write_text(f"WF_DATA={data}\nWF_OWNER_TOKEN={secrets.token_urlsafe(48)}\nWF_TOSBOT_TOKEN={secrets.token_urlsafe(48)}\nWF_LLM_ENABLED=0\nPYTHONDONTWRITEBYTECODE=1\n")
PY
chmod 600 "$ENVFILE"
common=(-p "User=$U" -p "WorkingDirectory=$SRC" -p "EnvironmentFile=$ENVFILE" -p UMask=0077 -p NoNewPrivileges=yes -p PrivateTmp=yes -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$DATA")
systemd-run --unit="$API" --collect "${common[@]}" -p MemoryMax=512M -p CPUQuota=50% "$PY" -m uvicorn workforce.api:app --host 127.0.0.1 --port "$PORT" --limit-concurrency 4
api_started=1
systemd-run --unit="$WORKER" --collect "${common[@]}" -p MemoryMax=2G -p CPUQuota=200% -p Nice=10 -p IOWeight=25 -p PrivateNetwork=yes "$PY" -m workforce.worker
worker_started=1
runuser -u "$U" -- "$PY" -c 'from PIL import Image,ImageDraw; import sys; im=Image.new("RGB",(1280,720),"#14243b"); ImageDraw.Draw(im).text((140,150),"MULTITEK SMOKE TEST",fill="white"); im.save(sys.argv[1])' "$DATA/sample.png"
# Run only the reviewed root-owned client, never root-execute staging-user source.
python3 -I "$ROOT/deployment/smoke_client.py" "$ENVFILE" "$DATA" "$U" "$PORT"
for unit in "$API" "$WORKER"; do
    systemctl show "$unit" -p Id -p ActiveState -p MemoryCurrent -p MemoryPeak -p CPUUsageNSec -p TasksCurrent
done
cleanup
trap - EXIT
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
free -h
uptime
systemctl --failed --no-pager
echo "Synthetic outputs: $DATA"
echo "WORKFORCE END-TO-END TEST: PASS ($REV)"
