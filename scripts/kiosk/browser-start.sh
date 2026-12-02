#!/bin/sh
set -eu

dashboard=$1
shift
if [ "${MAX_HOMEOS_BOOT:-0}" = 1 ]; then
    case "$dashboard" in
        http://*|https://*) "$(dirname "$0")/wait-dashboard.sh" "$dashboard" ;;
    esac
fi
if [ -n "${MAX_HOMEOS_STARTUP_DIR:-}" ] && mkdir "$MAX_HOMEOS_STARTUP_DIR/launched" 2>/dev/null; then
    if [ -r "$MAX_HOMEOS_STARTUP_DIR/startup-url" ]; then
        exec /usr/bin/chromium "$@" "$(cat "$MAX_HOMEOS_STARTUP_DIR/startup-url")"
    fi
    exec /usr/bin/chromium "$@" "file://$MAX_HOMEOS_STARTUP_DIR/startup.html"
fi
exec /usr/bin/chromium "$@" "$dashboard"
