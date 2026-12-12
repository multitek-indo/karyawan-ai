#!/usr/bin/env bash
# Owner-only Telegram pilot: one controlled TosBot restart; guarded rollback.
set -Eeuo pipefail
umask 077
export LC_ALL=C SYSTEMD_PAGER=cat SYSTEMD_COLORS=0
MODE="${1:?usage: tosbot-live.sh activate SHA --restart-tosbot | rollback BACKUP --restart-tosbot}"
ARG="${2:?missing SHA or backup}"
test "${3:-}" = --restart-tosbot
test "$(id -u)" = 0
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test -z "$(git -C "$ROOT" status --porcelain)"
exec 9>/run/multitek-workforce-pilot.lock
flock -n 9
UNIT=tosbot-ai.service
PKG=/opt/tosbot-ai/src/tosbot_ai
BOT="$PKG/bot.py"
ADAPTER="$PKG/workforce_adapter"
CONF=/etc/multitek-workforce
ENVFILE="$CONF/tosbot.env"
DROP=/etc/systemd/system/tosbot-ai.service.d/95-workforce.conf
BACKROOT=/var/backups/multitek-workforce-tosbot
BASE=08773f7061da64835eebaa2e9ab6abc385bb3a3098b8384c4ef1a1159813b599
PILOT=2d35ce3a3461c2e20712ceb0fa609a8d27efe0c5
services=(tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service multitek-workforce-api.service multitek-workforce-worker.service)
hash() { sha256sum -- "$1" | cut -d' ' -f1; }
absent() { test ! -e "$1" && test ! -L "$1"; }
health_others() { for s in "${services[@]}"; do printf '%s: ' "$s"; systemctl is-active "$s"; done; }
live_check() {
    systemctl is-active "$UNIT"
    local pid
    pid=$(systemctl show "$UNIT" -p MainPID --value)
    [[ "$pid" =~ ^[1-9][0-9]*$ ]]
    sleep 10
    test "$(systemctl show "$UNIT" -p MainPID --value)" = "$pid"
    systemctl is-active "$UNIT"
}
atomic_copy() {
    local source="$1" dest="$2" tmp
    tmp=$(mktemp "$(dirname "$dest")/.wf-replace.XXXXXX")
    cp -a -- "$source" "$tmp"
    mv -T -- "$tmp" "$dest"
}
validate_backup() {
    [[ "$BACK" =~ ^/var/backups/multitek-workforce-tosbot/activation\.[A-Za-z0-9]+$ ]]
    test -d "$BACK" && test ! -L "$BACK"
    test "$(stat -c '%u:%a' "$BACK")" = 0:700
    test "$(hash "$BACK/original.py")" = "$BASE"
    test -f "$BACK/candidate/bot.py" && test ! -L "$BACK/candidate/bot.py"
    test -f "$BACK/dropin.conf" && test -f "$BACK/tosbot.env"
}
rollback() {
    validate_backup
    # Refuse to overwrite unrelated changes, including changes from another release.
    local current expected f
    current=$(hash "$BOT")
    expected=$(hash "$BACK/candidate/bot.py")
    [[ "$current" = "$BASE" || "$current" = "$expected" ]] || { echo "ROLLBACK BLOCKED: bot.py changed"; return 1; }
    if ! absent "$ADAPTER"; then
        test -d "$ADAPTER" && test ! -L "$ADAPTER"
        for f in __init__.py telegram_route.py tosbot_client.py; do
            test -f "$ADAPTER/$f" && test ! -L "$ADAPTER/$f"
            cmp -s "$ADAPTER/$f" "$BACK/candidate/workforce_adapter/$f" || { echo "ROLLBACK BLOCKED: adapter changed"; return 1; }
        done
        absent "$BACK/retired-adapter"
    fi
    if ! absent "$DROP"; then
        test -f "$DROP" && test ! -L "$DROP"
        cmp -s "$DROP" "$BACK/dropin.conf" || { echo "ROLLBACK BLOCKED: drop-in changed"; return 1; }
        absent "$BACK/retired-dropin.conf"
    fi
    if ! absent "$ENVFILE"; then
        test -f "$ENVFILE" && test ! -L "$ENVFILE"
        cmp -s "$ENVFILE" "$BACK/tosbot.env" || { echo "ROLLBACK BLOCKED: environment changed"; return 1; }
        absent "$BACK/retired-tosbot.env"
    fi
    systemctl stop "$UNIT"
    atomic_copy "$BACK/original.py" "$BOT"
    if ! absent "$ADAPTER"; then mv -- "$ADAPTER" "$BACK/retired-adapter"; fi
    if ! absent "$DROP"; then mv -- "$DROP" "$BACK/retired-dropin.conf"; fi
    if ! absent "$ENVFILE"; then mv -- "$ENVFILE" "$BACK/retired-tosbot.env"; fi
    systemctl daemon-reload
    systemctl start "$UNIT"
    live_check
    test "$(hash "$BOT")" = "$BASE"
    health_others
    echo "TOSBOT ROLLBACK: PASS (Workforce services/data preserved)"
}
test "$(realpath "$PKG")" = "$PKG"
test -f "$BOT" && test ! -L "$BOT"
if [[ "$MODE" = rollback ]]; then
    BACK="$ARG"
    rollback
    exit
fi
test "$MODE" = activate
REV="$ARG"
[[ "$REV" =~ ^[a-f0-9]{40}$ ]]
test "$(git -C "$ROOT" rev-parse HEAD)" = "$REV"
echo "=== ACTIVATION PREFLIGHT ==="
health_others
systemctl is-active "$UNIT"
test "$(systemctl show "$UNIT" -p User --value)" = tosbot-ai
test "$(systemctl show "$UNIT" -p WorkingDirectory --value)" = /opt/tosbot-ai
test "$(hash "$BOT")" = "$BASE"
test "$(cat /opt/multitek-workforce/RELEASE_SHA)" = "$PILOT"
for f in __init__.py telegram_route.py tosbot_client.py; do
    cmp -s "$ROOT/integrations/$f" "/opt/multitek-workforce/integrations/$f"
done
for p in "$ADAPTER" "$ENVFILE" "$DROP"; do absent "$p"; done
test -d "$(dirname "$DROP")" && test ! -L "$(dirname "$DROP")"
test "$(stat -c '%u:%a' "$CONF")" = 0:700
test "$(stat -c '%u:%a' "$CONF/workforce.env")" = 0:600
PID=$(systemctl show "$UNIT" -p MainPID --value)
python3 -I - "$PID" <<'PY'
import sys
from pathlib import Path
p=Path("/proc")/sys.argv[1]
env=p.joinpath("environ").read_bytes().split(b"\0")
assert not any(x.startswith(b"WF_") for x in env),"Existing Workforce environment"
assert b"/opt/tosbot-ai/src" in next(x for x in env if x.startswith(b"PYTHONPATH=")).split(b"=",1)[1].split(b":")
assert p.joinpath("cmdline").read_bytes().split(b"\0")[0]==b"/opt/tosbot-ai/venv/bin/python"
print("TOSBOT RUNTIME: PASS")
PY
# Backup is root-only and stores only the affected source/config, not the business DB.
install -d -m 0700 "$BACKROOT"
test ! -L "$BACKROOT"
test "$(stat -c '%u:%a' "$BACKROOT")" = 0:700
BACK=$(mktemp -d "$BACKROOT/activation.XXXXXX")
echo "BACKUP DIRECTORY: $BACK"
cp -a "$BOT" "$BACK/original.py"
test "$(hash "$BACK/original.py")" = "$BASE"
printf '%s\n' "$REV" > "$BACK/workforce-revision"
systemctl show "$UNIT" -p FragmentPath -p DropInPaths -p User -p Group -p WorkingDirectory > "$BACK/unit-metadata.txt"
# Generate again from exact bytes using reviewed generator. Do not trust a writable staging candidate.
python3 -I "$ROOT/integrations/prepare_tosbot_patch.py" "$BACK/original.py" "$BACK/candidate"
for f in __init__.py telegram_route.py tosbot_client.py; do
    cmp -s "$ROOT/integrations/$f" "$BACK/candidate/workforce_adapter/$f"
done
python3 -I - "$CONF/workforce.env" "$BACK/tosbot.env" <<'PY'
import re,sys
from pathlib import Path
source,dest=map(Path,sys.argv[1:])
env=dict(line.split("=",1) for line in source.read_text().splitlines() if line)
token=env["WF_TOSBOT_TOKEN"]
assert re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token)
assert token!=env["WF_OWNER_TOKEN"]
with dest.open("x") as f:
    f.write("WF_TOSBOT_ENABLED=1\nWF_PORT=8876\nWF_TOSBOT_TOKEN="+token+"\n")
PY
chmod 600 "$BACK/tosbot.env"
cat > "$BACK/dropin.conf" <<'EOF'
[Service]
EnvironmentFile=/etc/multitek-workforce/tosbot.env
EOF
# Test real loopback manager access from the TosBot identity, not root.
systemd-run --wait --pipe --collect -p User=tosbot-ai \
    -p "EnvironmentFile=$BACK/tosbot.env" -p NoNewPrivileges=yes \
    -p ProtectSystem=strict -p ProtectHome=yes -p PrivateTmp=yes \
    -p MemoryMax=128M -p CPUQuota=50% /usr/bin/python3 -I -c '
import os,json,urllib.request,urllib.error
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None
assert "WF_OWNER_TOKEN" not in os.environ
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
headers={"Authorization":"Bearer "+os.environ["WF_TOSBOT_TOKEN"]}
def req(path,body=None):
    r=urllib.request.Request("http://127.0.0.1:8876"+path,data=body,headers={**headers,"Content-Type":"application/json"})
    with opener.open(r,timeout=10) as result: return json.loads(result.read(4194304))
assert req("/healthz")=={"ok":True,"publication_enabled":False}
assert isinstance(req("/jobs"),list)
try:
    req("/jobs/"+"0"*32+"/review",json.dumps({"decision":"approved","digest":"0"*64}).encode())
    raise AssertionError("manager allowed approval")
except urllib.error.HTTPError as e:
    assert e.code==403
print("TOSBOT IDENTITY / LOOPBACK / OWNER SEPARATION: PASS")
'
echo "=== CONTROLLED TOSBOT RESTART ==="
test "$(hash "$BOT")" = "$BASE"
test "$(systemctl show "$UNIT" -p MainPID --value)" = "$PID"
for p in "$ADAPTER" "$ENVFILE" "$DROP"; do absent "$p"; done
# Keep a rollback path for any failure after beginning the mutation.
on_error() {
    local rc=$?
    trap - EXIT
    if (( rc != 0 )); then
        echo "ACTIVATION FAILED; attempting guarded rollback. Backup: $BACK"
        # Keep errexit active in rollback; never ignore a failed integrity check.
        (set -Eeuo pipefail; rollback)
    fi
    exit "$rc"
}
trap on_error EXIT
systemctl stop "$UNIT"
# Atomic adapter directory placement; keep originals in root-only backup.
NEW=$(mktemp -d "$PKG/.workforce-adapter.XXXXXX")
for f in __init__.py telegram_route.py tosbot_client.py; do
    install -o root -g root -m 0644 "$BACK/candidate/workforce_adapter/$f" "$NEW/$f"
done
chmod 0755 "$NEW"
mv -T "$NEW" "$ADAPTER"
TMPBOT=$(mktemp "$PKG/.workforce-bot.XXXXXX")
cp -a "$BACK/original.py" "$TMPBOT"
cat "$BACK/candidate/bot.py" > "$TMPBOT"
mv -T "$TMPBOT" "$BOT"
install -o root -g root -m 0600 "$BACK/tosbot.env" "$ENVFILE"
install -o root -g root -m 0644 "$BACK/dropin.conf" "$DROP"
systemctl daemon-reload
systemctl start "$UNIT"
live_check
test "$(hash "$BOT")" = "$(hash "$BACK/candidate/bot.py")"
for f in __init__.py telegram_route.py tosbot_client.py; do cmp -s "$ADAPTER/$f" "$BACK/candidate/workforce_adapter/$f"; done
NEWPID=$(systemctl show "$UNIT" -p MainPID --value)
python3 -I - "$NEWPID" "$ENVFILE" <<'PY'
import sys
from pathlib import Path
env=dict(x.split(b"=",1) for x in Path("/proc",sys.argv[1],"environ").read_bytes().split(b"\0") if b"=" in x)
expected=dict(x.split(b"=",1) for x in Path(sys.argv[2]).read_bytes().splitlines())
assert all(env.get(k)==v for k,v in expected.items())
assert b"WF_OWNER_TOKEN" not in env
print("LIVE PROCESS MANAGER ENVIRONMENT: PASS")
PY
health_others
echo "TOSBOT ADAPTER ACTIVATION: PASS (systemd/HTTP only; live Telegram smoke pending)"
echo "BACKUP DIRECTORY: $BACK"
echo "Rollback: bash deployment/tosbot-live.sh rollback $BACK --restart-tosbot"
trap - EXIT
