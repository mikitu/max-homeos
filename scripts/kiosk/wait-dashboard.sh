#!/bin/sh
set -eu

# Bound each request without requiring network-online.target or changing the
# host network. Accept a successful response or redirect from this endpoint.
dashboard=$1
delay=2
waiting=0
while ! /usr/bin/curl --noproxy '*' --silent --fail --connect-timeout 3 --max-time 5 \
        --output /dev/null -- "$dashboard"; do
    if [ "$waiting" = 0 ]; then
        echo 'Waiting for the dashboard endpoint.'
        waiting=1
    fi
    sleep "$delay"
    delay=$((delay * 2))
    if [ "$delay" -gt 30 ]; then delay=30; fi
done
echo 'Dashboard endpoint reachable.'
