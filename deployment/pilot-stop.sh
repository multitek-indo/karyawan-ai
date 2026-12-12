#!/usr/bin/env bash
# Operational rollback: disable only reviewed Workforce pilot units, preserve data/code.
set -Eeuo pipefail
export SYSTEMD_PAGER=cat LC_ALL=C
test "$(id -u)" = 0
test "${1:-}" = --stop-pilot
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
exec 9>/run/multitek-workforce-pilot.lock
flock -n 9
API=multitek-workforce-api.service
WORKER=multitek-workforce-worker.service
for pair in "workforce-api.service:$API" "workforce-worker.service:$WORKER"; do
    src="${pair%%:*}"; unit="${pair#*:}"
    test "$(systemctl show "$unit" -p FragmentPath --value)" = "/etc/systemd/system/$unit"
    test -z "$(systemctl show "$unit" -p DropInPaths --value)"
    cmp -s "$ROOT/deployment/pilot/$src" "/etc/systemd/system/$unit"
done
systemctl stop "$WORKER" "$API"
systemctl disable "$WORKER" "$API"
for unit in "$WORKER" "$API"; do
    if systemctl is-active --quiet "$unit"; then
        echo "ABORT: $unit still active"; exit 1
    fi
done
echo "WORKFORCE PILOT STOPPED / DISABLED; data and credentials retained."
echo "TosBot not modified. Do not use this alone after a future Telegram integration."
