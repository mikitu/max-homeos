#!/bin/sh
set -eu

user=$1
uid=$(id -u -- "$user")
if [ "$(id -u)" -ne 0 ] || [ "$uid" -eq 0 ]; then
    echo 'The system launcher requires a non-root kiosk account.' >&2
    exit 1
fi

# Before the first graphical PAM session, ensure the user's D-Bus manager is
# available even when nobody has logged in on a text console.
systemctl start "user@$uid.service"
export SUDO_USER="$user" MAX_HOMEOS_BOOT=1
scripts=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec "$scripts/start-remote.sh"
