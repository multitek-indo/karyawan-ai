#!/usr/bin/env bash
# Prepare and test a copy of the installed handler. Never edit/restart TosBot.
set -Eeuo pipefail
umask 077
export LC_ALL=C SYSTEMD_PAGER=cat SYSTEMD_COLORS=0 SYSTEMD_URLIFY=0
REV="${1:?usage: tosbot-candidate-qa.sh WORKFORCE_SHA INSTALLED_BOT_SHA256}"
EXPECTED="${2:?expected installed bot SHA256}"
[[ "$REV" =~ ^[0-9a-f]{40}$ && "$EXPECTED" =~ ^[0-9a-f]{64}$ ]]
test "$(id -u)" = 0
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test "$(git -C "$ROOT" rev-parse HEAD)" = "$REV"
test -z "$(git -C "$ROOT" status --porcelain)"
U=multitek-workforce-stage
STAGE=/var/lib/multitek-workforce-staging
BOT=/opt/tosbot-ai/src/tosbot_ai/bot.py
UNIT=tosbot-ai.service
services=(tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service)
for svc in "${services[@]}"; do systemctl --no-pager is-active "$svc"; done
test "$(systemctl --no-pager show "$UNIT" -p WorkingDirectory --value)" = /opt/tosbot-ai
test "$(systemctl --no-pager show "$UNIT" -p User --value)" = tosbot-ai
PID=$(systemctl --no-pager show "$UNIT" -p MainPID --value)
[[ "$PID" =~ ^[1-9][0-9]*$ ]]
test "$(getent passwd "$U" | cut -d: -f6)" = "$STAGE"
test -d "$STAGE" && test ! -L "$STAGE"
test "$(stat -c %U "$STAGE")" = "$U"
test -f "$BOT" && test ! -L "$BOT"
test "$(sha256sum "$BOT" | cut -d' ' -f1)" = "$EXPECTED"
echo "INSTALLED SOURCE SHA256: PASS"
echo "=== RUNTIME MAPPING (NO ENV VALUES) ==="
python3 -I - "$PID" <<'PY'
import os,sys
from pathlib import Path
pid=sys.argv[1]
args=Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
exe=Path(os.fsdecode(args[0]))
if exe.is_absolute() and exe.name.startswith("python"):
    print("PYTHON_LAUNCHER="+str(exe))
else:
    print("PYTHON_LAUNCHER=manual mapping required")
env=Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
source="/opt/tosbot-ai/src"
paths=next((v.split(b"=",1)[1] for v in env if v.startswith(b"PYTHONPATH=")),b"")
print("PYTHONPATH_HAS_SOURCE="+str(source in os.fsdecode(paths).split(os.pathsep)))
print("WORKFORCE_ENV_PRESENT="+str(any(v.startswith(b"WF_") for v in env)))
PY
if git --no-pager -C /opt/tosbot-ai rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "=== INSTALLED GIT METADATA ==="
    git -C /opt/tosbot-ai rev-parse HEAD
    if git -C /opt/tosbot-ai diff --quiet HEAD -- src/tosbot_ai/bot.py; then
        echo "BOT_TRACKED_DIFF=clean"
    else
        echo "BOT_TRACKED_DIFF=modified"
    fi
else
    echo "INSTALLED_GIT_METADATA=unavailable"
fi
WORK=$(mktemp -d "$STAGE/tosbot-candidate.XXXXXX")
install -m 600 "$BOT" "$WORK/original.py"
test "$(sha256sum "$WORK/original.py" | cut -d' ' -f1)" = "$EXPECTED"
mkdir "$WORK/generator"
for f in prepare_tosbot_patch.py __init__.py telegram_route.py tosbot_client.py; do
    install -m 600 "$ROOT/integrations/$f" "$WORK/generator/$f"
done
install -m 600 "$ROOT/deployment/check_tosbot_candidate.py" "$WORK/check.py"
install -m 600 "$ROOT/deployment/describe_tosbot_handler.py" "$WORK/describe.py"
chown -R "$U:$U" "$WORK"
echo "=== HANDLER STRUCTURE (NO SOURCE LITERALS) ==="
runuser -u "$U" -- /usr/bin/python3 -I "$WORK/describe.py" "$WORK/original.py"
echo "=== ISOLATED CANDIDATE QA ==="
systemd-run --wait --pipe --collect \
    -p "User=$U" -p "WorkingDirectory=$WORK" \
    -p MemoryMax=512M -p CPUQuota=100% -p Nice=10 \
    -p PrivateNetwork=yes -p PrivateTmp=yes -p NoNewPrivileges=yes \
    -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$WORK" \
    /usr/bin/python3 -I "$WORK/generator/prepare_tosbot_patch.py" "$WORK/original.py" "$WORK/candidate"
systemd-run --wait --pipe --collect \
    -p "User=$U" -p "WorkingDirectory=$WORK" \
    -p MemoryMax=512M -p CPUQuota=100% -p Nice=10 \
    -p PrivateNetwork=yes -p PrivateTmp=yes -p NoNewPrivileges=yes \
    -p ProtectSystem=strict -p ProtectHome=yes -p "ReadWritePaths=$WORK" \
    /usr/bin/python3 -I "$WORK/check.py" "$WORK/original.py" "$WORK/candidate"
echo "=== LIVE SOURCE / SERVICE RECHECK ==="
test "$(sha256sum "$BOT" | cut -d' ' -f1)" = "$EXPECTED"
test "$(systemctl --no-pager show "$UNIT" -p MainPID --value)" = "$PID"
for svc in "${services[@]}"; do systemctl --no-pager is-active "$svc"; done
if [[ -z "$(ss -H -ltn 'sport = :8876')" ]]; then echo PORT_8876=FREE; else echo PORT_8876=IN_USE; fi
echo "CANDIDATE DIRECTORY: $WORK/candidate"
echo "TOSBOT CANDIDATE QA: PASS (no live modifications)"
