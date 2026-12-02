#!/bin/sh
set -eu

if [ "$(id -u)" -eq 0 ]; then
    echo 'Log in as an unprivileged user on the tablet console.' >&2
    exit 1
fi

console=$(tty || :)
case "$console" in
    /dev/tty[0-9]*) vt=${console#/dev/tty} ;;
    *) echo 'Run this from an active local Linux VT.' >&2; exit 1 ;;
esac

if [ "$(cat /sys/class/tty/tty0/active)" != "tty$vt" ]; then
    echo "Switch the active local console to tty$vt before launching." >&2
    exit 1
fi
kiosk_scripts=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if /usr/bin/python3 "$kiosk_scripts/display-busy.py"; then
    echo 'Display :0 is already in use. Stop the existing graphical session first.' >&2
    exit 1
fi

exec startx "$kiosk_scripts/session.sh" "$@" -- /usr/lib/xorg/Xorg :0 "vt$vt" -keeptty -nolisten tcp
