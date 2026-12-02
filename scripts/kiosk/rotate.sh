#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    echo 'Usage: rotate.sh normal|left|right|inverted OUTPUT TOUCH_DEVICE' >&2
    exit 2
fi
output=$2
device=$3
case "${1:-}" in
    normal) set -- normal 1 0 0 0 1 0 0 0 1 ;;
    left) set -- left 0 -1 1 1 0 0 0 0 1 ;;
    right) set -- right 0 1 0 -1 0 1 0 0 1 ;;
    inverted) set -- inverted -1 0 1 0 -1 1 0 0 1 ;;
    *) echo "Usage: $0 normal|left|right|inverted OUTPUT TOUCH_DEVICE" >&2; exit 2 ;;
esac
rotation=$1
shift
touch_id=$(xinput list --id-only "$device")
xinput list-props "$touch_id" | grep -q 'Coordinate Transformation Matrix'
xrandr --output "$output" --rotate "$rotation"
if ! xinput set-prop "$touch_id" 'Coordinate Transformation Matrix' "$@"; then
    xrandr --output "$output" --rotate normal
    xinput set-prop "$touch_id" 'Coordinate Transformation Matrix' 1 0 0 0 1 0 0 0 1
    exit 1
fi
