#!/bin/sh
set -eu

user=${1:-$(id -un)}
systemd-analyze
for unit in network-online.target ssh.service "max-homeos-agent@$user.service"; do
    timestamp=$(systemctl show "$unit" -P ActiveEnterTimestampMonotonic)
    printf '%s ' "$unit"
    awk -v us="$timestamp" 'BEGIN {
        if (us > 0) printf "%.3f s after kernel start\n", us/1000000;
        else print "no active timestamp";
    }'
done

journalctl -b -o short-monotonic -u ssh.service -g 'Server listening' -n 2 --no-pager
journalctl -b -o short-monotonic -u "max-homeos-agent@$user.service" -g 'MQTT connected' --no-pager
journalctl -b -o short-monotonic _SYSTEMD_USER_UNIT=max-homeos-kiosk.service -g 'Dashboard endpoint reachable' --no-pager
journalctl -b -o short-monotonic -u max-homeos-kiosk-vt.service -g 'Fullscreen kiosk window mapped' --no-pager

free -m
vmstat 1 6
for sensor in /sys/class/hwmon/hwmon*; do
    if [ "$(cat "$sensor/name")" = coretemp ]; then
        for input in "$sensor"/temp*_input; do printf '%s m°C\n' "$(cat "$input")"; done
    fi
done
