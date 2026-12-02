# MAX HomeOS engineering instructions

Keep the kiosk and agent unprivileged and Chromium sandboxed. Preserve local recovery and existing remote administration. Use conservative, reproducible Debian package transactions and verify hardware paths on the target device. Require explicit approval before rebooting or changing access policy.

Use isolated working directories for experiments. Do not commit credentials, device identifiers, browser profiles, dashboard screenshots with private content, or raw diagnostic output. Test MQTT with a disposable broker or approved test account. Keep remote reboot disabled by default. Document measured behavior and the hardware that was actually tested.
