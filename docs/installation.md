# Installation

## Before changes

Use an existing Debian 13 amd64 install with Python 3 and a simple non-root local account for the kiosk. Keep a verified independent SSH or console session. Reserve tty8 for managed kiosk startup. Use a trusted distribution checkout for commands that run as root. Back up existing MAX HomeOS files and any units that would be replaced. The package and unit installers can be rerun. They do not enable the services.

```sh
./scripts/install/preflight.sh
./scripts/install/graphics.sh --plan
./scripts/install/chromium.sh --plan
./scripts/install/agent.sh --plan
```

Review the APT plans. On the target system, install graphics and Chromium with their `--install` switches under sudo. From the kiosk user's active local console, run `./scripts/kiosk/start.sh` and verify the local test page, graphics acceleration, scrolling and the touchscreen. Then create the private dashboard configuration and sign in. [Configuration](configuration.md)

## Managed startup

Run `sudo ./scripts/install/kiosk-autostart.sh` from the trusted checkout. Optional MQTT setup uses `sudo ./scripts/install/agent.sh --install`. To override the application directory, pass the same protected absolute path via `sudo env MAX_HOMEOS_LIBDIR=/opt/max-homeos …` to each installer. The installer renders the systemd service file to match. Systemd units continue to be installed under `/etc/systemd/system`. Verify installed units with `systemd-analyze verify`. The templates in the checkout must be rendered first.

As the desired kiosk account, set `kiosk_user=$(id -un)`. Start the managed kiosk with `sudo systemctl start "max-homeos-kiosk-autostart@$kiosk_user.service"` from an administrative session and confirm authentication, hardware rendering and touch. Test stop and recovery. Enable the unit after successful acceptance. Enable the MQTT agent separately after verifying broker connectivity, configuration and command ACLs. Start with remote reboot disabled.

## Physical Power button

On the supported ACPI tablet, the optional Power-button service toggles the kiosk display on a short press. The kiosk and network stay active. Install the service and enable it for the kiosk account while the kiosk is running.

```sh
sudo ./scripts/install/power-button.sh
power_unit=$(systemd-escape --template=max-homeos-power-button@.service "$kiosk_user")
sudo systemctl enable --now "$power_unit"
```

Press Power twice to check that the display turns off and back on. Inspect the transitions with `sudo journalctl -u "$power_unit"`. To restore Debian's Power-button action, run `sudo systemctl disable --now "$power_unit"`.

## Rollback

Stop and disable the exact kiosk and agent instances to restore text-console operation. Keep the private configuration and profile. Restore any previous unit files and installed application directory from the backup, reload systemd and restart only the restored units necessary for the device. Review package removal with an APT simulation before removing anything. The installers do not change SSH, Wi-Fi, hostnames, Avahi or the broker.
