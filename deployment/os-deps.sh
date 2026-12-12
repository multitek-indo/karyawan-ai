#!/usr/bin/env bash
set -Eeuo pipefail
export LC_ALL=C
packages=(ffmpeg fonts-dejavu-core python3-venv git)
case "${1:-plan}" in
plan) apt-get -s install --no-install-recommends "${packages[@]}" ;;
install)
    test "$(id -u)" = 0
    plan=$(apt-get -s install --no-install-recommends "${packages[@]}")
    printf '%s\n' "$plan"
    grep -Eq '^0 upgraded, [0-9]+ newly installed, 0 to remove' <<<"$plan"
    apt-get install --no-install-recommends --no-remove "${packages[@]}"
    ;;
*) echo "usage: $0 plan|install" >&2; exit 2 ;;
esac
