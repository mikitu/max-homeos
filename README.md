![MAX HomeOS banner with an illustrated dashboard](assets/branding/banner-max-homeos.png)

<sub>Illustrated dashboard: design concept.</sub>

# MAX HomeOS

![Version](https://img.shields.io/badge/version-v1.0.0--rc.1-orange)
![Debian](https://img.shields.io/badge/Debian-13-A81D33)
![Architecture](https://img.shields.io/badge/architecture-x86--64-blue)
![Home Assistant](https://img.shields.io/badge/Home%20Assistant-compatible-18BCF2)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Give old hardware a new home.**

MAX HomeOS turns a compatible x86 touchscreen tablet into a dedicated Home Assistant panel. It runs as a kiosk on Debian with an authenticated Chromium profile, hardware-accelerated graphics where supported, and a touch keyboard for the configured dashboard.

**Current version:** v1.0.0-rc.1. The original reference tablet is the only validated hardware. The portable packaging is available for community evaluation. A complete installation on a fresh Debian 13 amd64 system has yet to be verified.

## Features

- Unattended Xorg, Openbox and Chromium kiosk with service recovery.
- Branded startup, persistent dashboard authentication and an origin-scoped touch keyboard.
- Optional MQTT discovery for device telemetry, display power, brightness and browser controls.
- Remote maintenance through the administrator's existing Debian access.
- Optional bounded stability sampling.

## Architecture

```mermaid
flowchart LR
    Boot["systemd + logind"] --> Session["Unprivileged Xorg + Openbox"]
    Session --> Kiosk["Sandboxed Chromium"]
    Kiosk --> Dashboard["Home Assistant dashboard"]
    Kernel["Linux hardware interfaces"] --> Agent["Unprivileged MQTT agent"]
    Agent <--> Broker["MQTT broker"]
    Broker <--> HA["Home Assistant MQTT integration"]
    Agent --> Session
```

## Verified reference measurements

| Measurement | Observed on the reference tablet |
| --- | ---: |
| Native output | 1280×800 at 60 Hz |
| Firmware to systemd graphical target, one boot | 30.905 s |
| CPU idle in a 20-second post-recovery sample | 94.87% |
| RAM used in that sample | 1,095–1,142 MiB |
| Swap activity in that sample | 0 |
| SoC temperatures in that sample | 45–51 °C |
| Browser frame interval in an earlier warm dashboard sample | 16.7 ms median |
| Physical touch to second browser animation callback in an earlier test | 40–42 ms median |

These observations include the original device's workload. The systemd target timestamp does not measure dashboard interactivity, and the touch measurement ends at a browser callback.

## Quick start

Use Debian 13 amd64, systemd, a working local console and verified administrative recovery access. A compatible DRM GPU, touchscreen and usable backlight interface are needed for the corresponding features. The tested tablet has an Intel Celeron N2940 and 4 GB RAM. Installation is intended for users comfortable administering Debian. Provide your own Home Assistant installation and dashboard.

```sh
./scripts/install/preflight.sh
./scripts/install/graphics.sh --plan
./scripts/install/chromium.sh --plan
```

Review the transactions, install the approved packages and test from the local VT before enabling autostart. Set your Home Assistant URL in the private user configuration and sign in manually. MQTT is optional and uses an existing broker. [Installation](docs/installation.md) · [Configuration](docs/configuration.md) · [MQTT entities](docs/agent.md)

## Known limitations

The reference tablet showed occasional light frames before the startup logo. Hardware video decoding and firmware power restoration are device-dependent. Other devices may need manual hardware selection, touch mapping or rotation. The 24-hour reference run recorded a Wi-Fi outage requiring manual recovery. A later router restart recovered automatically on the reference tablet. Recovery from the original WPA handshake timeout remains open. Clean-install results from the community are welcome. The project does not ship screenshots of private dashboards.

[Hardware compatibility](docs/hardware.md) · [Security and recovery](docs/security.md) · [Troubleshooting](docs/troubleshooting.md) · [Roadmap](ROADMAP.md) · [RC1 release notes](docs/releases/v1.0.0-rc.1.md)
