#!/bin/sh
set -eu

case "${1:-}" in
    --plan) mode=plan ;;
    --install) mode=install ;;
    *) echo "Usage: $0 --plan | --install" >&2; exit 2 ;;
esac

set -- chromium chromium-sandbox unclutter-xfixes curl
if [ "$mode" = plan ]; then
    exec apt-get -s --no-install-recommends --no-remove --no-upgrade install "$@"
fi
if [ "$(id -u)" -ne 0 ]; then
    echo "Run --install with root privileges after reviewing --plan." >&2
    exit 1
fi
exec apt-get -y --no-install-recommends --no-remove --no-upgrade install "$@"
