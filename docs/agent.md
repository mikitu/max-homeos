# MAX HomeOS MQTT agent

The Python agent uses Debian's `python3-paho-mqtt` and one persistent MQTT 5 connection. It runs as the kiosk's Unix account under a hardened systemd system unit so telemetry can run with or without a graphical session. Kiosk-dependent controls are unavailable when the browser is absent. The agent does not start the kiosk.

## Install and commission

Review and install the agent.

```sh
./scripts/install/agent.sh --plan
sudo ./scripts/install/agent.sh --install
```

Create a private copy of [the template](../config/mqtt/agent.example.toml) at `~/.config/max-homeos/mqtt.toml` as the kiosk account and configure the existing broker. The template requires a broker host and defaults to verified TLS. Use the broker's certificate hostname and configured CA as appropriate. For a plain LAN-only listener, configure `tls = false` and its explicit port. Plain MQTT provides no transit encryption.

If the broker requires authentication, set `username` and `password_file` in the TOML. Store the password in that separate file, owned by the kiosk user with mode 0600. Keep both files outside the repository. The service does not print credential content.

Validate and start the service as appropriate. Replace `kiosk` with the kiosk account on your tablet.

```sh
/usr/bin/python3 -B /usr/local/lib/max-homeos/agent/main.py --check
sudo systemctl enable --now max-homeos-agent@kiosk.service
journalctl -u max-homeos-agent@kiosk.service
```

## Discovery and topics

The device is named **MAX HomePanel** and uses manufacturer **MAX HomeOS**. Model comes from DMI with a generic x86 tablet fallback. The software version comes from `VERSION`. A device identifier derived from the local machine ID stays stable across service and OS restarts. The machine ID itself is kept local.

Let `<id>` be the identifier printed by `--check` and `<base>` be `max-homeos/<id>`. Both the topic and discovery prefixes are configurable.

| Topic | Purpose |
| --- | --- |
| `homeassistant/device/<id>/config` | Retained device discovery for all 20 entities |
| `homeassistant/status` | Home Assistant birth message subscribed by agent |
| `<base>/availability` | Retained online/offline and broker Last Will |
| `<base>/kiosk` | Retained availability for session-bound controls |
| `<base>/reboot_enabled` | Retained availability for the separately enabled reboot button |
| `<base>/state` | Retained JSON telemetry and hardware state |
| `<base>/command/<control>` | Allowlisted commands, published without retain |

The agent republishes discovery and current state on connection and Home Assistant birth. It polls system telemetry every 30 seconds and display state every five seconds by default. Faster display polls publish only changes. Telemetry includes CPU temperature and load, RAM usage and available memory, disk usage, battery level and status, AC power, Wi-Fi signal, broker-route local address, uptime, browser status, display power, requested brightness, applied brightness and software version.

The requested brightness comes from the kernel backlight setpoint and drives the number entity. Applied brightness comes from `actual_brightness` and can read zero when DPMS turns off the panel. The display entities use the DRM connector's DPMS state. Touch wake and local brightness adjustments are picked up by the hardware poll.

## Commands and permissions

| Command suffix | Accepted payload | Operation |
| --- | --- | --- |
| `display` | `ON` or `OFF` | Xorg DPMS in the active kiosk session |
| `brightness` | Integer 0–100, including integer-valued decimals | Active logind session writes only the configured backlight |
| `reload_dashboard` | `PRESS` | Ctrl+R only when the active fullscreen window belongs to the kiosk Chromium main process |
| `restart_browser` | `PRESS` | TERM the supervised Chromium main process so the session restarts it with the same profile |
| `reboot` | `PRESS` | Optional fixed systemd reboot unit |

Commands use an exact allowlist, reject retained and duplicate packets, and use fixed argument vectors. The active seat and process checks constrain display and reload actions to the kiosk. Brightness uses logind and requires no dedicated privileged helper. Restart signals the existing process and preserves the browser profile.

Use a dedicated broker identity scoped to publish the exact discovery topic and the state and availability topics under its own base. Grant subscribe access to its own command topics and Home Assistant birth. Grant only trusted controllers publish access to its command topics. Keep those publishes non-retained.

### Optional reboot

Reboot is disabled by default. To enable it, an administrator installs the optional unit and polkit rule for the named kiosk user, then sets `allow_reboot = true` in its private TOML and restarts the agent.

```sh
sudo ./scripts/install/agent.sh --install-reboot-helper kiosk
```

The rule authorizes that Unix account to start one named root-owned unit. It grants no shell or general systemd administration. Any process running as that account can request the same unit, so enable it only if that account and the MQTT command publishers are trusted. Never use the reboot button for validation without explicit approval.

## Reliability and rollback

Paho reconnects with exponential backoff from two seconds to one minute. MQTT availability is retained. The broker's Last Will marks an unexpected disconnect offline, and a graceful stop publishes offline before disconnecting. Systemd restarts the agent after an unexpected failure. The unit uses journald's existing rotation and rate-limits its own logs.

Disable the service with `sudo systemctl disable --now max-homeos-agent@kiosk.service`. Keep the private config for later commissioning. To remove the discovered device, clear its retained discovery topic using an authorized MQTT client, then clear its retained state and availability topics if retiring the device. The kiosk session can continue independently. If the optional reboot helper was installed and is no longer needed, disable reboot in the private configuration and remove only the helper unit and its named polkit rule.

[Home Assistant MQTT discovery](https://www.home-assistant.io/integrations/mqtt/) · [Eclipse Paho Python client](https://eclipse.dev/paho/files/paho.mqtt.python/html/)
