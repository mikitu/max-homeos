#!/bin/sh
set -eu

case "${1:-}:$#" in
    --plan:1)
        exec apt-get -s --no-install-recommends --no-remove --no-upgrade install python3-paho-mqtt
        ;;
    --install:1|--install-reboot-helper:2) ;;
    *)
        echo "Usage: $0 --plan | --install | --install-reboot-helper KIOSK_USER" >&2
        exit 2
        ;;
esac
if [ "$(id -u)" -ne 0 ]; then
    echo 'Installation requires administrator privileges. The agent itself is unprivileged.' >&2
    exit 1
fi
project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)

if [ "$1" = --install-reboot-helper ]; then
    user=$2
    if ! printf '%s\n' "$user" | grep -Eq '^[a-z_][a-z0-9_-]*$' || ! id -u "$user" >/dev/null 2>&1 || [ "$(id -u "$user")" -eq 0 ]; then
        echo 'Choose an existing non-root kiosk user.' >&2
        exit 1
    fi
    install -m 0644 "$project/config/systemd/max-homeos-reboot.service" /etc/systemd/system/
    rule=$(mktemp)
    trap 'rm -f -- "$rule"' EXIT
    cat > "$rule" <<RULE
polkit.addRule(function (action, subject) {
    if (subject.user === "$user" &&
        action.id === "org.freedesktop.systemd1.manage-units" &&
        action.lookup("unit") === "max-homeos-reboot.service" &&
        action.lookup("verb") === "start") {
        return polkit.Result.YES;
    }
});
RULE
    install -m 0644 "$rule" /etc/polkit-1/rules.d/60-max-homeos-reboot.rules
else
    target=$(python3 "$project/scripts/install/install-path.py")
    apt-get -y --no-install-recommends --no-remove --no-upgrade install python3-paho-mqtt
    install -d -m 0755 "$target/agent"
    install -m 0644 "$project"/agent/main.py "$project"/agent/panel.py "$target/agent"/
    install -m 0644 "$project/VERSION" "$target/VERSION"
    python3 "$project/scripts/install/install-path.py" "$project/config/systemd/max-homeos-agent@.service"
fi
systemctl daemon-reload
