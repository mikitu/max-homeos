#!/bin/sh
set -eu

case "${1:-}" in
    --plan) mode=plan ;;
    --install) mode=install ;;
    *) echo "Usage: $0 --plan | --install" >&2; exit 2 ;;
esac

set -- xserver-xorg-core xserver-xorg-input-libinput xinit openbox \
    libgl1-mesa-dri mesa-utils x11-xserver-utils x11-utils xauth xinput python3
if [ "$mode" = plan ]; then
    exec apt-get -s --no-install-recommends --no-remove --no-upgrade install "$@"
fi
if [ "$(id -u)" -ne 0 ]; then
    echo "Run --install with root privileges after reviewing --plan." >&2
    exit 1
fi
exec apt-get -y --no-install-recommends --no-remove --no-upgrade install "$@"
