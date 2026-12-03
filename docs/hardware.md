# Hardware compatibility

| Component | Verified reference tablet |
| --- | --- |
| OS | Debian 13 amd64 with systemd |
| CPU and GPU | Intel Celeron N2940 (Bay Trail), i915 DRM and Mesa Crocus, accelerated glamor |
| RAM | 4 GB installed |
| Panel | Internal eDP, 1280×800 landscape at 60 Hz |
| Touch | Focaltech FT5926 via libinput |
| Backlight | Kernel Intel backlight interface |
| Network | Realtek RTL8723BU with rtl8xxxu |

Potentially compatible x86 tablets need Debian 13 amd64, stable graphics and input support, a free local VT, and an independent recovery route. A tablet with working Xorg modesetting, a DRM render node and libinput multitouch is a candidate. Verify `glxinfo -B`, `xrandr --current` and `xinput list` on the device. Inspect connector/backlight candidates with the preflight script and test physical input before enabling startup. Multiple connectors or backlights may require explicit selection. A 4 GB recommendation reflects the tested hardware. A minimum RAM threshold and compatibility with other tablets have not been established.
