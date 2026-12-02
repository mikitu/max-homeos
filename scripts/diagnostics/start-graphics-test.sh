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

# Startx sets up Xauthority. Keeping the VT lets Xorg use the logind session.
exec startx /usr/bin/openbox -- /usr/lib/xorg/Xorg :0 "vt$vt" -keeptty -nolisten tcp
