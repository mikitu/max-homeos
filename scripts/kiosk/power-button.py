#!/usr/bin/python3
import fcntl
import os
import pwd
import selectors
import struct
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path


# Linux evdev ABI for the x86 tablet.
INPUT_EVENT = struct.Struct("@llHHi")
EVIOCGRAB = 0x40044590
EV_KEY = 1
KEY_POWER = 116
POWER_BUTTONS = {"PNP0C0C/button/input0", "LNXPWRBN/button/input0"}


def toggle_display(account):
    options = {
        "env": {"DISPLAY": ":0", "XAUTHORITY": f"{account.pw_dir}/.Xauthority", "LC_ALL": "C"},
        "user": account.pw_uid,
        "group": account.pw_gid,
        "extra_groups": [],
        "check": True,
        "capture_output": True,
        "text": True,
        "timeout": 4,
    }
    status = subprocess.run(["/usr/bin/xset", "-q"], **options).stdout
    if "Monitor is On" in status:
        target = "off"
    elif "Monitor is " in status:
        target = "on"
    else:
        raise RuntimeError("Xorg did not report a DPMS monitor state")
    subprocess.run(["/usr/bin/xset", "dpms", "force", target], **options)
    print(f"Power button switched the display {target}.", flush=True)


def watch_buttons(account):
    with ExitStack() as devices, selectors.DefaultSelector() as selector:
        for entry in sorted(Path("/sys/class/input").glob("event*")):
            physical_path = entry / "device/phys"
            if physical_path.is_file() and physical_path.read_text().strip() in POWER_BUTTONS:
                device = devices.enter_context(open(Path("/dev/input") / entry.name, "rb", buffering=0))
                # Keep the key out of Xorg so it cannot wake DPMS before we read its state.
                fcntl.ioctl(device, EVIOCGRAB, 1)
                selector.register(device, selectors.EVENT_READ)
        if not selector.get_map():
            raise RuntimeError("No ACPI power button found")
        print(f"Watching {len(selector.get_map())} ACPI power button devices.", flush=True)

        pressed = {}
        last_device = None
        last_release = float("-inf")
        while True:
            for key, _ in selector.select():
                data = key.fileobj.read(INPUT_EVENT.size)
                if not data:
                    raise RuntimeError("ACPI power button disconnected")
                seconds, microseconds, event_type, code, value = INPUT_EVENT.unpack(data)
                if (event_type, code) != (EV_KEY, KEY_POWER):
                    continue
                timestamp = seconds + microseconds / 1_000_000
                if value == 1:
                    pressed[key.fd] = timestamp
                elif value == 0:
                    started = pressed.pop(key.fd, None)
                    if started is None or not 0 <= timestamp - started < 1:
                        continue
                    # Some firmware reports one press on both ACPI devices.
                    if key.fd != last_device and abs(timestamp - last_release) < 0.25:
                        continue
                    last_device, last_release = key.fd, timestamp
                    try:
                        toggle_display(account)
                    except (RuntimeError, subprocess.SubprocessError) as error:
                        print(f"Power button could not switch the display: {error}", flush=True)


if __name__ == "__main__":
    account = pwd.getpwnam(sys.argv[1])
    if account.pw_uid == 0:
        sys.exit("The display must belong to an unprivileged kiosk account.")
    watch_buttons(account)
