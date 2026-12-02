#!/bin/bash
set -eu
umask 077

if [ "$(id -u)" -eq 0 ]; then
    echo 'Chromium requires an unprivileged session.' >&2
    exit 1
fi

project=$(CDPATH='' cd -- "$(dirname -- "$0")/../.." && pwd)
profile_root=${XDG_DATA_HOME:-"$HOME/.local/share"}/max-homeos
case "$#" in
    0) profile=$profile_root/browser-profile ;;
    1)
        if [ "$1" != --diagnostics ]; then
            echo 'Usage: start.sh [--diagnostics]' >&2; exit 2
        fi
        profile=$profile_root/diagnostic-profile
        set -- --remote-debugging-port=0
        ;;
    *) echo 'Usage: start.sh [--diagnostics]' >&2; exit 2 ;;
esac

default_url="file://$project/assets/kiosk-test/index.html"
dashboard=${MAX_HOMEOS_DASHBOARD_URL:-"$default_url"}
config=${XDG_CONFIG_HOME:-"$HOME/.config"}/max-homeos/dashboard-url
if [ -z "${MAX_HOMEOS_DASHBOARD_URL:-}" ] && [ -r "$config" ]; then
    dashboard=$(cat "$config")
fi
case "$dashboard" in
    http://?*|https://?*|"$default_url") ;;
    *) echo 'Dashboard URL must be HTTP or HTTPS.' >&2; exit 2 ;;
esac
mkdir -p -- "$profile"
startup_dir=
keyboard_enabled=1
if [ "${MAX_HOMEOS_TOUCH_KEYBOARD:-1}" = 0 ]; then keyboard_enabled=0; fi
if [ "$#" -eq 0 ] && [ -r "$project/assets/branding/logo-max-homeos.png" ]; then
    startup_dir=$(mktemp -d "${XDG_RUNTIME_DIR:-/tmp}/max-homeos-startup.XXXXXX")
    set -- "$@" --load-extension="$profile_root/touch-extension"
    python3 "$project/scripts/kiosk/prepare-keyboard.py" "$dashboard" "$project/assets/touch-keyboard" \
        "$profile_root/touch-extension" "$keyboard_enabled" "$project/assets/branding" "$startup_dir"
elif [ "$keyboard_enabled" = 1 ]; then
    python3 "$project/scripts/kiosk/prepare-keyboard.py" "$dashboard" "$project/assets/touch-keyboard" \
        "$profile_root/touch-extension"
    set -- "$@" --load-extension="$profile_root/touch-extension"
fi

# The window manager and browser supervisor are both required. Xinit
# tears down Xorg whenever this client exits.
openbox &
wm=$!
unclutter --timeout 2 --hide-on-touch &
cursor=$!
splash=
runner=
monitor=
cleanup() {
    if [ -n "$runner" ]; then kill "$runner" 2>/dev/null || :; fi
    systemctl --user stop max-homeos-kiosk.service 2>/dev/null || :
    if [ -n "$monitor" ]; then kill "$monitor" 2>/dev/null || :; fi
    if [ -n "$splash" ]; then kill "$splash" 2>/dev/null || :; fi
    kill "$wm" "$cursor" 2>/dev/null || :
    if [ -n "$startup_dir" ]; then
        rm -f -- "$startup_dir"/{startup.html,startup.css,startup.js,startup-config.js,startup-url,logo-max-homeos.png}
        rmdir "$startup_dir/launched" "$startup_dir" 2>/dev/null || :
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM

if [ "${MAX_HOMEOS_BOOT:-0}" = 1 ] || [ -n "$startup_dir" ]; then
    xsetroot -solid '#000000'
fi
if [ "${MAX_HOMEOS_BOOT:-0}" = 1 ] && [ -z "$startup_dir" ]; then
    xmessage -center -buttons '' -xrm 'Xmessage*background: #101822' \
        -xrm 'Xmessage*foreground: #e9f0f7' 'MAX HomeOS
Opening dashboard…' &
    splash=$!
fi

if [ -n "$splash" ]; then
    (
        while kill -0 "$splash" 2>/dev/null; do
            window=$(xprop -root _NET_ACTIVE_WINDOW | awk '{print $NF}')
            if xprop -id "$window" _NET_WM_STATE 2>/dev/null | grep -q _NET_WM_STATE_FULLSCREEN; then
                echo 'Fullscreen kiosk window mapped.'
                kill "$splash" 2>/dev/null || :
                break
            fi
            sleep 1
        done
    ) &
    monitor=$!
fi
systemd-run --user --unit=max-homeos-kiosk --wait --collect --quiet \
    --property=Restart=always --property=RestartSec=2s --property=RestartSteps=3 \
    --property=RestartMaxDelaySec=15s \
    --property=StartLimitIntervalSec=60s --property=StartLimitBurst=6 \
    --property=TimeoutStopSec=10s --property=KillMode=mixed \
    --setenv="DISPLAY=$DISPLAY" --setenv="XAUTHORITY=${XAUTHORITY:-$HOME/.Xauthority}" \
    --setenv="MAX_HOMEOS_BOOT=${MAX_HOMEOS_BOOT:-0}" \
    --setenv="MAX_HOMEOS_STARTUP_DIR=$startup_dir" \
    "$project/scripts/kiosk/browser-start.sh" "$dashboard" --user-data-dir="$profile" \
    --kiosk --no-first-run --hide-crash-restore-bubble "$@" &
runner=$!
wait -n "$wm" "$runner"
