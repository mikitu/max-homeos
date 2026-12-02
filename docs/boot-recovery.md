# Kiosk boot, recovery and maintenance

The root-owned `max-homeos-kiosk-autostart@kiosk.service` is attached to the existing graphical target. It starts after logind and systemd-user-sessions. The system launcher ensures the kiosk user's systemd manager exists, acquires the shared tty8 launch lock, and opens the previously validated PAM/logind session on tty8. Xorg, Openbox, the cursor helper, and Chromium run as the unprivileged kiosk user. The root launcher handles VT allocation and the systemd service lifecycle. The browser retains its existing profile and sandbox flags.

A fixed display socket and the tty8 guard prevent a duplicate session. The startup check probes both pathname and abstract X11 sockets, so a dead Xorg process can leave a stale pathname without blocking recovery. Stopping the outer system service releases the VT and restores the previous console. tty1 and the existing diagnostic TTYs stay accessible.

## Ordering and startup

The kiosk does not depend on Wi-Fi being fully online before it can show graphics. The startup client displays a lightweight MAX HomeOS loading window using existing X11 utilities. It checks the configured HTTP(S) endpoint with a five-second deadline per attempt and waits two, four, eight, sixteen, then at most thirty seconds between failures. It starts Chromium automatically when the endpoint answers and removes the loading window once the fullscreen browser maps. Diagnostics go to journald.

The MQTT agent remains a separate enabled service. Its connection has Paho's existing exponential backoff and retained availability will. The agent is free to start without a live kiosk while the loading window waits.

## Recovery

| Failure | Result |
| --- | --- |
| Chromium exits | The user browser service restarts it in the existing X session. It backs off from two to fifteen seconds and has a start-rate limit. |
| Xorg or Openbox exits | The X session is cleaned up. The outer system service creates a new session with three-to-forty-five-second restart backoff and a start-rate limit. |
| Agent exits unexpectedly | Systemd restarts it with a three-to-sixty-second backoff and a start-rate limit. The broker can publish its offline will in the interim. |
| Broker becomes unavailable | The agent backs off and republishes state and discovery on reconnect. Existing local navigation remains available. |
| Home Assistant goes away after startup | Its frontend reconnects on the existing page. The kiosk adds no periodic page reload and no reboot on application failure. |
| Network or endpoint is slow during initial startup | The loading window stays visible, and Chromium begins when the endpoint answers. |

## Maintenance

| Operation | Command |
| --- | --- |
| Install or refresh root-owned launcher files | `sudo ./scripts/install/kiosk-autostart.sh` |
| Start | `sudo systemctl start max-homeos-kiosk-autostart@kiosk.service` |
| Stop and return to the previous console | `sudo systemctl stop max-homeos-kiosk-autostart@kiosk.service` |
| Restart | `sudo systemctl restart max-homeos-kiosk-autostart@kiosk.service` |
| View status | `systemctl status max-homeos-kiosk-autostart@kiosk.service` |
| View boot and graphical logs | `sudo journalctl -b -u max-homeos-kiosk-autostart@kiosk.service -u max-homeos-kiosk-vt.service` |
| View browser logs | `journalctl --user -b -u max-homeos-kiosk.service` |
| Disable future graphical launches | `sudo systemctl disable max-homeos-kiosk-autostart@kiosk.service` |
| Restore the text-console environment now and at next boot | `sudo systemctl disable --now max-homeos-kiosk-autostart@kiosk.service` |
| Re-enable after maintenance | `sudo systemctl enable --now max-homeos-kiosk-autostart@kiosk.service` |

If a fault exhausted the start-rate limit, correct the fault and run `sudo systemctl reset-failed max-homeos-kiosk-autostart@kiosk.service` before starting again. To restore the original manual launcher workflow, disable and stop the system service, then run the local or remote launcher from the installation guide. Leave the Chromium profile and private dashboard URL in place. The original boot target, getty, SSH, Avahi, and NetworkManager units remain intact.

After an approved reboot, run `sudo ./scripts/diagnostics/boot-timing.sh kiosk` for boot duration, service and listener timestamps, MQTT connection, dashboard endpoint and fullscreen milestones, and a host resource sample. Confirm actual dashboard interactivity separately with an on-device interaction or a temporary, private browser timing probe. The service and fullscreen milestones alone do not establish remote client availability or interactivity.

## Power and reboot

The optional root-owned reboot unit and the exact named-user Polkit rule implement the MQTT reboot path. The agent's private `allow_reboot` option remains disabled pending explicit reboot approval. The approved test will be the first execution of the reboot path. No component failure invokes it.

The tablet reports AMI firmware 5.6.5 and exposes no firmware-attribute interface for the AC-restoration setting. The inspected EFI variable names did not identify a power-restore setting. Firmware setup may expose one, but its availability requires independent confirmation at the tablet. No firmware settings were changed. AC was online and the battery reported 100% and Full. Behavior on external power loss and battery runtime remain unmeasured.

[systemd restart and backoff options](https://www.freedesktop.org/software/systemd/man/257/systemd.service.html)

## RC1

For an RC1 backup, keep the trusted checkout commit, installed unit files and private device settings in an access-controlled location. If transferring the browser profile, stop Chromium for a consistent copy, preserve mode 0700 and ownership, and encrypt the archive because it contains session material. Back up the MQTT password and dashboard URL separately from Git. Keep an independent SSH or console session during access changes. See [security rollback and approval gates](security.md).
