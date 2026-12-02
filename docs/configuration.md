# Configuration

Use the local account chosen for the kiosk. Its configured Debian hostname is used by your existing network tools. MAX HomeOS does not require a specific hostname or rename the system.

Create `${XDG_CONFIG_HOME:-$HOME/.config}/max-homeos/dashboard-url` containing the dashboard URL on one line. Chromium uses the separate profile under `${XDG_DATA_HOME:-$HOME/.local/share}/max-homeos/browser-profile`. Configure and authenticate from the tablet. Keep the profile private. The fixed settings in the system service use the user's standard home directories unless an environment override is supplied by the administrator.

The agent reads `~/.config/max-homeos/mqtt.toml` by default. Copy the example and fill in the broker hostname, port, TLS settings and account. Write the password into a separate user-owned mode-0600 file and reference its path. Keep the directory at mode 0700. Device identity derives from the system machine ID, so cloned installations require unique machine IDs.

The agent checks connected DRM outputs and kernel backlight interfaces when configured as `auto`. Exactly one candidate is required. Set explicit names from preflight if the device reports multiple candidates. The Wi-Fi interface can be chosen in the same file or left empty for detection. Display numbering, polling and topic prefixes are configurable. Manual rotation requires the RandR output and input device name or ID listed by `xrandr` and `xinput`. Verify coordinate mapping after every change.
