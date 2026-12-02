# Architecture

A root-owned systemd launcher coordinates VT allocation, PAM and logind. It starts one graphical session as the configured non-root user. Xorg and libinput handle output and touch, and Openbox provides the minimal window manager. Mesa provides hardware acceleration on the validated Intel stack.

The session supervises a user systemd Chromium service with bounded restarts. Chromium runs in its normal sandbox and uses a persistent profile outside the source tree. The branded overlay appears on the first production launch in a managed session. The touch keyboard is an on-device Chromium extension constrained to the configured dashboard origin.

The optional Python MQTT agent runs as the kiosk user with a read-only home view, an empty capability set and a single persistent broker connection. It publishes telemetry from kernel interfaces and accepts allowlisted commands. Display and browser actions target the active graphical session. It discovers into Home Assistant through an existing broker.

The installers manage application files and unit templates. Host networking, SSH, DNS discovery, Home Assistant and the MQTT broker remain under the administrator's control. [Configuration](configuration.md) · [Service recovery](boot-recovery.md) · [Security boundaries](security.md)
