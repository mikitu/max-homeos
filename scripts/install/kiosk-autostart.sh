#!/bin/sh
set -eu

if [ "$(id -u)" -ne 0 ]; then
    echo 'Install the kiosk autostart files as an administrator.' >&2
    exit 1
fi
project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
target=$(python3 "$project/scripts/install/install-path.py")
install -d -m 0755 "$target/scripts/kiosk" "$target/assets/kiosk-test" "$target/assets/touch-keyboard" "$target/assets/branding"
for script in boot.sh start-remote.sh start.sh session.sh browser-start.sh wait-dashboard.sh; do
    install -m 0755 "$project/scripts/kiosk/$script" "$target/scripts/kiosk/"
done
install -m 0644 "$project/scripts/kiosk/prepare-keyboard.py" "$project/scripts/kiosk/display-busy.py" "$target/scripts/kiosk/"
install -m 0644 "$project/assets/kiosk-test/index.html" "$target/assets/kiosk-test/"
install -m 0644 "$project/assets/touch-keyboard/keyboard.js" "$target/assets/touch-keyboard/"
for name in startup.html startup.css startup.js logo-max-homeos.png; do
    if [ -f "$project/assets/branding/$name" ]; then
        install -m 0644 "$project/assets/branding/$name" "$target/assets/branding/"
    fi
done
python3 "$project/scripts/install/install-path.py" "$project/config/systemd/max-homeos-kiosk-autostart@.service"
systemctl daemon-reload
