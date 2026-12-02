# Troubleshooting

Check host service state using `systemctl`, Wi-Fi connection using `nmcli device status`, and name resolution from another LAN machine with `getent hosts your configured mDNS hostname`. Verify SSH from a second client session while retaining the working remote channel.

A restricted shell may expose hardware via sysfs but hide system D-Bus and device nodes. Repeat blocked checks in an approved host context before diagnosing missing drivers or failed services. For graphics, inspect `/sys/class/drm`, the real `/dev/dri`, logind seat status and the session renderer. Test touch from the active local seat.

For a temporary kiosk, check `systemctl --user status max-homeos-kiosk.service` and `journalctl --user -u max-homeos-kiosk.service` from the same account. The supervisor delays retries by two seconds and stops after repeated failures. Correct the underlying error and launch again from the console. Check `chrome://sandbox` and `chrome://gpu` during an isolated diagnostic run for sandbox and renderer state.

If the local launcher fails before a new Xorg log appears, confirm the command was run on the tablet's active text VT. Capture the terminal error before retrying. The SSH launcher writes its session output to `journalctl -u max-homeos-kiosk-vt.service`. Stop any existing graphical session before starting another one on display :0.

## RC1

If the logo flashes during startup but the dashboard opens, record whether the flash precedes the logo or occurs during the handoff. This RC1 issue is tracked in [release notes](releases/v1.0.0-rc.1.md). If MQTT reboot is unavailable, that is the intended RC1 behavior. Keep the optional reboot policy disabled while diagnosing it.
