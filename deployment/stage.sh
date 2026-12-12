#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export LC_ALL=C
U=multitek-workforce-stage
STAGE=/var/lib/multitek-workforce-staging
SRC="$STAGE/source"
URL=https://github.com/multitek-indo/karyawan-ai.git
BRANCH="${2:-feature/workforce-v0.2}"
[[ "$BRANCH" =~ ^[A-Za-z0-9][A-Za-z0-9._/-]*$ ]]
git check-ref-format --branch "$BRANCH" >/dev/null
REV="${1:?usage: stage.sh EXPECTED_COMMIT}"
[[ "$REV" =~ ^[a-f0-9]{40}$ ]]
test "$(id -u)" = 0
# Root executes this from separately reviewed root-controlled source.
ROOT=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
test "$(stat -c %u "$ROOT")" = 0
test "$(git -C "$ROOT" rev-parse HEAD)" = "$REV"
test -z "$(git -C "$ROOT" status --porcelain)"
services=(tosbot-ai.service tosbot-dashboard.service multitek-mechanic-hub.service multitek-mechanic-admin.service)
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
for cmd in git ffmpeg ffprobe python3; do command -v "$cmd"; done
ffmpeg -hide_banner -encoders 2>/dev/null | grep libx264
test -f /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
if getent passwd "$U" >/dev/null; then
    test "$(getent passwd "$U" | cut -d: -f6)" = "$STAGE"
    test -d "$STAGE" && test ! -L "$STAGE"
    test "$(stat -c %U "$STAGE")" = "$U"
else
    test ! -e "$STAGE"
    useradd --system --user-group --create-home --home-dir "$STAGE" --shell /usr/sbin/nologin "$U"
fi
as_stage() { runuser -u "$U" -- "$@"; }
if [[ -e "$SRC" ]]; then
    test -d "$SRC/.git" && test ! -L "$SRC"
    test "$(as_stage git -C "$SRC" remote get-url origin)" = "$URL"
    test -z "$(as_stage git -C "$SRC" status --porcelain)"
    as_stage git -C "$SRC" fetch origin "refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
else
    as_stage git clone --branch "$BRANCH" "$URL" "$SRC"
fi
as_stage git -C "$SRC" merge-base --is-ancestor "$REV" "origin/$BRANCH"
as_stage git -C "$SRC" checkout --detach "$REV"
test "$(as_stage git -C "$SRC" rev-parse HEAD)" = "$REV"
VENV="$STAGE/venv-$REV"
if [[ ! -e "$VENV" ]]; then
    as_stage python3 -m venv "$VENV"
fi
test -x "$VENV/bin/python"
as_stage "$VENV/bin/python" -m pip install --disable-pip-version-check --only-binary=:all: -r "$SRC/requirements-target-20261212.txt"
as_stage "$VENV/bin/python" -m pip check
systemd-run --wait --pipe --collect -p "User=$U" -p "WorkingDirectory=$SRC" -p CPUQuota=200% -p MemoryMax=2G -p Nice=10 -p PrivateTmp=yes -p NoNewPrivileges=yes -p PrivateNetwork=yes "$VENV/bin/python" -c '
import unittest,sys
result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests"))
ok=result.wasSuccessful() and result.testsRun==39 and not result.skipped
print("ACCEPTANCE:", "PASS" if ok else "FAIL")
sys.exit(not ok)
'
for svc in "${services[@]}"; do systemctl is-active "$svc"; done
free -h
systemctl --failed --no-pager
echo "WORKFORCE STAGING: PASS ($REV)"
