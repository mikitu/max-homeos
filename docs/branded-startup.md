# Branded kiosk startup

The kiosk expects the original artwork at `assets/branding/logo-max-homeos.png`. Preserve its dimensions and alpha channel. The installer copies the branding assets into the root-owned kiosk installation. Until the original PNG is available, the launcher uses the existing unbranded startup behavior.

For an HTTP or HTTPS dashboard, the first Chromium launch opens Home Assistant directly. The private launcher adds a random marker to the URL fragment. The extension removes the marker at document start and paints the same official artwork over the live document. The dashboard initializes underneath with the authenticated profile. At least five seconds elapse after the first logo paint. If the dashboard takes longer to render, the overlay waits briefly for its ready state and then fades over the live page for 800 ms. The image is centered at 60% of the viewport width and maintains its original proportions.

The fragment is absent on ordinary reloads, and a runtime marker prevents a browser restart in the same graphical session from arming it again. The bundled local test page uses a local splash document and a five-second hold before navigation. The online dashboard transition is the validated RC1 path.

No additional packages, permanent processes or startup browser flags are required. The pre-existing endpoint wait and Chromium settings are retained. Before the official visual check, the implementation was exercised with a disposable 3:2 transparent PNG and Chromium profile. The fixture confirmed the black fullscreen overlay, 60% width, original proportions, a live page beneath it, the configured 800 ms fade, and no splash on ordinary dashboard reload.

Use the official PNG at the branding path. It is a 1536×1024 RGBA file. The distribution preview retains the original pixels and alpha channel. A kiosk-only restart on the tablet moved from the MAX HomeOS browser page to the authenticated Home Assistant Overview and kept fullscreen active at the native 1280×800 output. SSH and the MQTT agent remained active. No reboot was performed.
The operator approved the centered logo on black and the transition into Home Assistant, with no observed white flash or browser controls.

[Chrome content-script timing](https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts)

Phase 8 eliminated a startup stall but recorded two flashes. RC1 removed the cross-document cut and suppressed dashboard transition snapshots during startup. The operator approved the witnessed kiosk restart. A pre-logo light frame remained in the instrumented trace. See [RC1 release notes](releases/v1.0.0-rc.1.md).
