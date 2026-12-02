# Security and recovery

Use a trusted checkout for root installation. Run the browser and agent as an unprivileged account, ideally separate from administrators. Preserve Chromium's namespace and seccomp sandbox. Protect the profile, broker password and dashboard configuration with private permissions. Use production kiosk mode without debug flags. The diagnostics profile is disposable and uses a temporary loopback debug endpoint.

Use HTTPS for Home Assistant and TLS with certificate verification for MQTT. Plain MQTT exposes credentials, command traffic and telemetry to network interception. Give the panel account read access to its exact operational command leaves and the Home Assistant status topic. Give it write access only to its own discovery, availability and state leaves. Use a separate Home Assistant account for command publication. Deny reboot permissions unless separately and deliberately commissioned. The agent rejects retained and duplicate commands, bounds payloads and checks the exact allowlist. Authorization for publishers is enforced by the broker.

Keep an independent SSH or text-console connection before updating access policy. Prefer public-key SSH, test an independent login, validate settings with `sshd -t` and keep the old connection until the new one succeeds. Avoid unrestricted passwordless sudo. Keep any maintenance allowlist limited to exact systemd commands and root-owned unit files.

Back up trusted configurations and approved service units in an access-controlled location. Chromium profile backups contain session material. Stop Chromium for a consistent copy and encrypt it. Keep MQTT credentials and dashboard configuration outside Git. When updating Chromium, review Debian's package policy and a simulated targeted upgrade, then test hardware acceleration, sandboxing, touch and authentication again.

[Portability and rollback](installation.md) · [Service recovery](boot-recovery.md) · [Security reporting](../SECURITY.md)
