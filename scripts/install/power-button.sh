#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo 'Install the Power-button files as an administrator.' >&2
    exit 1
fi

project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
target=$(python3 "$project/scripts/install/install-path.py")
install -d -m 0755 "$target/scripts/kiosk"
install -m 0644 "$project/scripts/kiosk/power-button.py" "$target/scripts/kiosk/"
python3 "$project/scripts/install/install-path.py" "$project/config/systemd/max-homeos-power-button@.service"
systemctl daemon-reload
