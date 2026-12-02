#!/bin/sh
set -eu
user=${1:-$(id -un)}
if [ "$#" -gt 1 ] || ! printf '%s\n' "$user" | grep -Eq '^[a-z_][a-z0-9_-]*$' ||
    ! uid=$(id -u "$user" 2>/dev/null) || [ "$uid" -eq 0 ]; then
    echo 'Pass the existing unprivileged kiosk username.' >&2
    exit 1
fi
. /etc/os-release
if [ "$ID" != debian ] || [ "${VERSION_ID%%.*}" != 13 ] || [ "$(dpkg --print-architecture)" != amd64 ]; then
    echo 'The candidate targets Debian 13 amd64.' >&2
    exit 1
fi
project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
printf 'Installation directory: '
python3 "$project/scripts/install/install-path.py"
printf 'Systemd: '
systemctl --version | head -1
printf 'Memory: '
awk '/^MemTotal:/ {print $2, $3}' /proc/meminfo
printf 'DRM nodes:'
for node in /dev/dri/card* /dev/dri/renderD*; do
    [ ! -c "$node" ] || printf ' %s' "${node##*/}"
done
printf '\n'
for status in /sys/class/drm/card*-*/status; do
    [ ! -r "$status" ] || printf '%s %s\n' "$(basename "$(dirname "$status")")" "$(cat "$status")"
done
for path in /sys/class/backlight/*; do
    [ ! -r "$path/max_brightness" ] || printf 'Backlight: %s\n' "${path##*/}"
done
printf 'Touch and pointer candidates: verify in Xorg with xinput list.\n'
printf 'Confirm a free tty8, local recovery access, and the hardware renderer before enabling autostart.\n'
