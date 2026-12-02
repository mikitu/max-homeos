# Changelog

## 1.0.0-rc.1

- Prepared a privacy-reviewed distribution snapshot with portable installation paths, hardware discovery and read-only preflight checks.

- Added release and security documentation, a candidate least-privilege maintenance rule, and protection against agent clock changes.
- Verified that the deployed MQTT reboot authorization was withdrawn.
- Bounded the optional stability sampler and added visible journal allocation measurements.
- Fixed a splash startup stall, removed the cross-document splash cut, and suppressed dashboard transition snapshots during the branded hold.

- Added systemd kiosk autostart, dashboard readiness checks, and graphical session recovery.
- Added an unprivileged systemd MQTT agent with retained device discovery, telemetry and allowlisted kiosk controls.
- Integrated the existing Home Assistant dashboard and fixed the touch keyboard for slotted native modal fields.
- Added the focus-aware touch keyboard, temporary SSH launcher and manual touchscreen rotation helper.
- Added the Chromium kiosk launcher, persistent profiles, crash supervision and local MAX HomeOS hardware test dashboard.
- Installed the Phase 2 graphics packages and added a repeatable installer and test launcher.
- Created the initial MAX HomeOS repository and engineering instructions.
- Recorded Phase 0–1 evidence and proposed the Phase 2 graphics validation plan.
