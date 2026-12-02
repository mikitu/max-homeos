#!/bin/sh
set -eu

user=${SUDO_USER:-}
if [ "$(id -u)" -ne 0 ] || [ -z "$user" ] || [ "$(id -u "$user")" -eq 0 ]; then
    echo 'Run via sudo from the unprivileged kiosk account.' >&2
    exit 1
fi
case "$#:${1:-}" in
    0:|1:--diagnostics) ;;
    *) echo 'Usage: sudo start-remote.sh [--diagnostics]' >&2; exit 2 ;;
esac

kiosk_scripts=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec 9>/run/lock/max-homeos-kiosk-vt.lock
if ! flock -n 9; then
    echo 'A managed kiosk launch is already running.' >&2
    exit 1
fi
previous=$(cat /sys/class/tty/tty0/active)
if [ "$previous" = tty8 ] || /usr/bin/python3 "$kiosk_scripts/display-busy.py" ||
    loginctl list-sessions --no-legend | grep -qw tty8; then
    echo 'Stop the current graphical session or free tty8 before launching.' >&2
    exit 1
fi
if systemctl is-active --quiet getty@tty8.service; then
    echo 'tty8 is already in use by getty.' >&2
    exit 1
fi

unit=max-homeos-kiosk-vt.service
runtime_dir=/run/user/$(id -u "$user")
if [ ! -S "$runtime_dir/bus" ]; then
    echo 'Log in as the kiosk user via SSH or at the console before launching.' >&2
    exit 1
fi

restore() {
    if systemctl is-active --quiet "$unit"; then
        runuser -u "$user" -- env "XDG_RUNTIME_DIR=$runtime_dir" \
            "DBUS_SESSION_BUS_ADDRESS=unix:path=$runtime_dir/bus" \
            systemctl --user stop max-homeos-kiosk.service 2>/dev/null || :
    fi
    systemctl stop "$unit" 2>/dev/null || :
    if [ "$(cat /sys/class/tty/tty0/active)" = tty8 ]; then
        chvt "${previous#tty}"
    fi
}
trap restore EXIT
trap 'exit 0' HUP INT TERM
chvt 8
systemd-run --unit="$unit" --wait --collect \
    --property="User=$user" --property=PAMName=login --property=TTYPath=/dev/tty8 \
    --property=StandardInput=tty --property=StandardOutput=journal --property=StandardError=journal \
    --property=TimeoutStopSec=15s \
    --setenv=XDG_SEAT=seat0 --setenv=XDG_VTNR=8 --setenv="XDG_RUNTIME_DIR=$runtime_dir" \
    --setenv="MAX_HOMEOS_BOOT=${MAX_HOMEOS_BOOT:-0}" \
    --setenv="MAX_HOMEOS_DASHBOARD_URL=${MAX_HOMEOS_DASHBOARD_URL:-}" \
    --setenv="MAX_HOMEOS_TOUCH_KEYBOARD=${MAX_HOMEOS_TOUCH_KEYBOARD:-1}" \
    "$kiosk_scripts/start.sh" "$@" &
wait "$!"
