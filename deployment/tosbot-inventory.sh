#!/usr/bin/env bash
# Read-only inventory. Do not print environment values, command arguments or logs.
set -Eeuo pipefail
export LC_ALL=C
export SYSTEMD_PAGER=cat
export SYSTEMD_COLORS=0
export SYSTEMD_URLIFY=0
UNIT=tosbot-ai.service
echo "=== TOSBOT UNIT / HEALTH ==="
systemctl --no-pager is-active "$UNIT"
systemctl --no-pager --full show "$UNIT" -p User -p Group -p WorkingDirectory -p FragmentPath -p MainPID -p DropInPaths
PID=$(systemctl --no-pager --full show "$UNIT" -p MainPID --value)
[[ "$PID" =~ ^[1-9][0-9]*$ ]]
echo "=== RUNNING EXECUTABLE / CWD ==="
readlink -f "/proc/$PID/exe"
CWD=$(readlink -f "/proc/$PID/cwd")
printf 'CWD=%s\n' "$CWD"
echo "=== SOURCE CANDIDATES ==="
python3 -I - "$PID" "$CWD" <<'PY'
import sys,os,hashlib,ast
from pathlib import Path
pid,cwd=sys.argv[1:]
root=Path(cwd)
# Only inspect bounded known source locations and Python executable prefixes.
args=Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
prefixes=[root,root/"src"]
if args:
    exe=Path(os.fsdecode(args[0]))
    if exe.is_absolute():
        prefixes.extend(exe.parent.parent.glob("lib/python*/site-packages"))
for extra in (root/".venv",root/"venv"):
    prefixes.extend(extra.glob("lib/python*/site-packages"))
seen=set()
for prefix in prefixes:
    p=prefix/"tosbot_ai/bot.py"
    if not p.is_file(): continue
    p=p.resolve()
    if p in seen: continue
    seen.add(p)
    raw=p.read_bytes()
    tree=ast.parse(raw)
    print("BOT_SOURCE="+str(p))
    print("BOT_SHA256="+hashlib.sha256(raw).hexdigest())
    print("PROCESS_UPDATE="+str(any(isinstance(n,ast.FunctionDef) and n.name=="process_update" for n in tree.body)))
    print("ADAPTER_PRESENT="+str(b"workforce_adapter" in raw))
if not seen:
    print("BOT_SOURCE_NOT_FOUND: manual source mapping required")
PY
echo "=== LOCAL PORT 8876 ==="
if [[ -z "$(ss -H -ltn 'sport = :8876')" ]]; then
    echo "PORT_8876=FREE"
else
    echo "PORT_8876=IN_USE"
fi
echo "=== EXISTING SERVICES ==="
for svc in tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service; do
    printf '%s: ' "$svc"
    systemctl --no-pager is-active "$svc"
done
free -h
df -h /
echo "INVENTORY COMPLETE (no credentials, no modifications)"
