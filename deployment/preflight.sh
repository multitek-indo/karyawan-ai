#!/usr/bin/env bash
set -euo pipefail
echo '=== read-only host preflight ==='
nproc
free -h
df -h / /var/lib
findmnt -o TARGET,SOURCE,FSTYPE
command -v python3
python3 --version
command -v ffmpeg || true
command -v ffprobe || true
ss -ltn '( sport = :8876 )'
systemctl --failed --no-pager
echo 'GPU hardware (if lspci available):'
if command -v lspci >/dev/null; then lspci | grep -Ei 'VGA|3D|Display' || true; fi
echo 'No installation, service restart or configuration change performed.'
