#!/usr/bin/env bash
# Read-only export of a specific accepted synthetic smoke run. No production services touched.
set -Eeuo pipefail
umask 077
export LC_ALL=C SYSTEMD_PAGER=cat
test "$(id -u)" = 0
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test -z "$(git -C "$ROOT" status --porcelain)"
STAGE=/var/lib/multitek-workforce-staging
U=multitek-workforce-stage
REV=23930a80a37cd36fc0ae05aaa086b78a49967ac4
DATA="$STAGE/smoke.2D1Y6Q"
PY="$STAGE/venv-$REV/bin/python"
test "$(realpath "$DATA")" = "$DATA"
test -d "$DATA" && test "$(stat -c %U "$DATA")" = "$U"
test -x "$PY"
# Only the stopped, accepted synthetic run is eligible for snapshot export.
for unit in multitek-workforce-api-smoke-263738.service multitek-workforce-worker-smoke-263738.service; do
    state=$(systemctl show "$unit" -p ActiveState --value)
    [[ "$state" = inactive ]] || { echo "ABORT: smoke unit state=$state"; exit 1; }
done
test -f "$DATA/workforce.sqlite" && test ! -L "$DATA/workforce.sqlite"
services=(tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service multitek-workforce-api.service multitek-workforce-worker.service)
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
OUT=$(mktemp -d "$STAGE/creative-qc.XXXXXX")
chown "$U:$U" "$OUT"
CODE=$(mktemp -d /run/workforce-creative-qc.XXXXXX)
trap 'rm -f -- "$CODE/export.py"; rmdir -- "$CODE"' EXIT
chmod 0755 "$CODE"
install -m 0644 "$ROOT/deployment/creative-qc-export.py" "$CODE/export.py"
systemd-run --wait --pipe --collect -p "User=$U" -p "WorkingDirectory=$OUT" \
    -p UMask=0077 -p MemoryMax=512M -p CPUQuota=100% -p Nice=10 \
    -p PrivateNetwork=yes -p PrivateTmp=yes -p ProtectSystem=strict -p ProtectHome=yes \
    -p NoNewPrivileges=yes -p "ReadWritePaths=$OUT" \
    -p "InaccessiblePaths=/var/lib/multitek-workforce /etc/multitek-workforce /opt/tosbot-ai" \
    "$PY" -I "$CODE/export.py" "$DATA" "$OUT"
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
echo "QC_OUTPUT=$OUT"
echo "CREATIVE QC EXPORT: PASS (no new jobs; human visual approval pending)"
