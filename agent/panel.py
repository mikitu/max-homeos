"""Read tablet state and run fixed commands in the kiosk owner's session."""
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

SYS = Path("/sys/class")
PROC = Path("/proc")
KIOSK_UNIT = "max-homeos-kiosk.service"


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""


def number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class Panel:
    def __init__(self, config):
        self.uid = os.getuid()
        self.backlight = config["backlight"]
        self.connector = config["connector"]
        self.interface = config["wifi_interface"]
        self.home = Path.home()
        self.previous_cpu = self.cpu_ticks()
        self.cgroup = (
            Path("/sys/fs/cgroup/user.slice")
            / f"user-{self.uid}.slice/user@{self.uid}.service/app.slice/{KIOSK_UNIT}/cgroup.procs"
        )
        self.env = {
            **os.environ,
            "XDG_RUNTIME_DIR": f"/run/user/{self.uid}",
            "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{self.uid}/bus",
            "DISPLAY": config["display"],
            "XAUTHORITY": str(self.home / ".Xauthority"),
        }

    @staticmethod
    def cpu_ticks():
        ticks = [int(token) for token in read(PROC / "stat").splitlines()[0].split()[1:9]]
        return sum(ticks), ticks[3] + ticks[4]

    def cpu_percent(self):
        total, idle = self.cpu_ticks()
        previous_total, previous_idle = self.previous_cpu
        self.previous_cpu = (total, idle)
        elapsed = total - previous_total
        return round(100 * (1 - (idle - previous_idle) / elapsed), 1) if elapsed > 0 else None

    @staticmethod
    def cpu_temperature():
        candidates = []
        for hwmon in (SYS / "hwmon").glob("hwmon*"):
            if read(hwmon / "name") in {"coretemp", "k10temp", "zenpower"}:
                candidates.extend(number(read(path)) for path in hwmon.glob("temp*_input"))
        if not any(value is not None for value in candidates):
            for zone in (SYS / "thermal").glob("thermal_zone*"):
                if read(zone / "type") in {"x86_pkg_temp", "cpu-thermal"}:
                    candidates.append(number(read(zone / "temp")))
        return max((value / 1000 for value in candidates if value is not None), default=None)

    def wifi_dbm(self):
        for row in read(PROC / "net/wireless").splitlines()[2:]:
            interface, _, columns = row.partition(":")
            if columns and (not self.interface or interface.strip() == self.interface):
                parts = columns.split()
                if len(parts) >= 3:
                    signal = number(parts[2].rstrip("."))
                    if signal is not None and -127 <= signal < 0:
                        return signal
        return None

    @staticmethod
    def battery_state():
        battery = None
        adapters = []
        for supply in sorted((SYS / "power_supply").glob("*")):
            kind = read(supply / "type")
            if kind == "Battery" and battery is None:
                battery = supply
            if kind == "Mains":
                online = number(read(supply / "online"))
                if online is not None:
                    adapters.append(online)
        return {
            "battery_level": number(read(battery / "capacity")) if battery else None,
            "battery_status": (read(battery / "status") or None) if battery else None,
            "ac_power": ("ON" if any(adapters) else "OFF") if adapters else None,
        }

    def browser_running(self):
        for pid in read(self.cgroup).split():
            if read(PROC / pid / "comm") == "chromium":
                return True
        return False

    def display_state(self):
        dpms = read(SYS / "drm" / self.connector / "dpms").upper()
        directory = SYS / "backlight" / self.backlight
        maximum = number(read(directory / "max_brightness"))
        wanted = number(read(directory / "brightness"))
        actual = number(read(directory / "actual_brightness"))
        return {
            "browser_status": "running" if self.browser_running() else "stopped",
            "display_status": ("ON" if dpms == "ON" else "OFF") if dpms in {"ON", "OFF", "STANDBY", "SUSPEND"} else None,
            "brightness": round(wanted * 100 / maximum) if maximum and wanted is not None else None,
            "brightness_actual": round(actual * 100 / maximum) if maximum and actual is not None else None,
        }

    def telemetry(self):
        memory = {}
        for line in read(PROC / "meminfo").splitlines():
            key, _, rest = line.partition(":")
            if key in {"MemTotal", "MemAvailable"}:
                memory[key] = int(rest.split()[0])
        total = memory.get("MemTotal")
        available = memory.get("MemAvailable")
        disk = shutil.disk_usage("/")
        return {
            "cpu_temperature": self.cpu_temperature(),
            "cpu_usage": self.cpu_percent(),
            "memory_usage": round(100 * (total - available) / total, 1) if total and available is not None else None,
            "available_memory": round(available / 1024, 1) if available is not None else None,
            "disk_usage": round(100 * disk.used / disk.total, 1),
            "wifi_signal": self.wifi_dbm(),
            "uptime": int(float(read(PROC / "uptime").split()[0])),
            **self.battery_state(),
        }

    def command(self, *argv):
        return subprocess.run(
            argv, env=self.env, check=True, timeout=4, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ).stdout.strip()

    def active_kiosk(self):
        if not self.browser_running():
            raise RuntimeError("kiosk browser is unavailable")
        session = self.command("/usr/bin/loginctl", "show-seat", "seat0", "-p", "ActiveSession", "--value")
        if not re.fullmatch(r"[A-Za-z0-9]+", session):
            raise RuntimeError("active seat session is unavailable")
        details = dict(
            line.split("=", 1) for line in self.command(
                "/usr/bin/loginctl", "show-session", session, "-p", "User", "-p", "VTNr", "-p", "Active"
            ).splitlines()
        )
        vt = details.get("VTNr", "0")
        if (details.get("User") != str(self.uid) or details.get("Active") != "yes"
                or not vt.isdecimal() or vt == "0" or read(SYS / "tty/tty0/active") != f"tty{vt}"):
            raise RuntimeError("kiosk owner does not own the active graphical seat")
        return session

    def display(self, state):
        self.active_kiosk()
        self.command("/usr/bin/xset", "dpms", "force", state.lower())

    def brightness(self, percent):
        session = self.active_kiosk()
        maximum = number(read(SYS / "backlight" / self.backlight / "max_brightness"))
        if not maximum:
            raise RuntimeError("backlight unavailable")
        device = shlex.split(self.command(
            "/usr/bin/busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1",
            "org.freedesktop.login1.Manager", "GetSession", "s", session,
        ))
        if len(device) != 2 or device[0] != "o" or not device[1].startswith("/org/freedesktop/login1/session/"):
            raise RuntimeError("logind session path unavailable")
        self.command(
            "/usr/bin/busctl", "call", "org.freedesktop.login1", device[1],
            "org.freedesktop.login1.Session", "SetBrightness", "ssu", "backlight",
            self.backlight, str(round(percent * maximum / 100)),
        )

    def chromium_pid(self):
        pid = self.command(
            "/usr/bin/systemctl", "--user", "show", KIOSK_UNIT, "-p", "MainPID", "--value"
        )
        if not re.fullmatch(r"[1-9][0-9]*", pid) or read(PROC / pid / "comm") != "chromium":
            raise RuntimeError("kiosk Chromium main process is unavailable")
        app_slice = "/" + str(self.cgroup.parent.parent.relative_to("/sys/fs/cgroup"))
        ownership = read(PROC / pid / "cgroup")
        if ownership not in {
            f"0::{app_slice}/{KIOSK_UNIT}",
            f"0::{app_slice}/app-org.chromium.Chromium-{pid}.scope",
        }:
            raise RuntimeError("kiosk Chromium main process is outside the kiosk user's app slice")
        return pid

    def reload_dashboard(self):
        self.active_kiosk()
        pid = self.chromium_pid()
        window = self.command("/usr/bin/xprop", "-root", "_NET_ACTIVE_WINDOW").split()[-1]
        if not re.fullmatch(r"0x[1-9a-f][0-9a-f]*", window):
            raise RuntimeError("active Chromium window is unavailable")
        properties = self.command("/usr/bin/xprop", "-id", window, "_NET_WM_PID", "_NET_WM_STATE")
        if not re.search(rf"^_NET_WM_PID\(CARDINAL\) = {pid}$", properties, re.MULTILINE):
            raise RuntimeError("active window is not owned by the kiosk browser")
        if "_NET_WM_STATE_FULLSCREEN" not in properties:
            raise RuntimeError("active kiosk window is not fullscreen")
        reload_window(self.env["DISPLAY"], int(window, 16))

    def restart_browser(self):
        self.chromium_pid()
        self.command(
            "/usr/bin/systemctl", "--user", "kill", "--kill-whom=main", "--signal=TERM", KIOSK_UNIT
        )

    def reboot(self):
        self.command(
            "/usr/bin/systemctl", "--no-ask-password", "--no-block", "start", "max-homeos-reboot.service"
        )


def reload_window(display_name, expected_window):
    """Deliver Ctrl+R through the XTEST extension on the authenticated display."""
    import ctypes as c

    # Xlib reads Xauthority from the process environment. These values are
    # installed at startup before the MQTT network thread is started.
    x11 = c.CDLL("libX11.so.6")
    xtst = c.CDLL("libXtst.so.6")
    x11.XOpenDisplay.argtypes = [c.c_char_p]
    x11.XOpenDisplay.restype = c.c_void_p
    x11.XCloseDisplay.argtypes = [c.c_void_p]
    x11.XKeysymToKeycode.argtypes = [c.c_void_p, c.c_ulong]
    x11.XKeysymToKeycode.restype = c.c_uint
    xtst.XTestFakeKeyEvent.argtypes = [c.c_void_p, c.c_uint, c.c_int, c.c_ulong]
    xtst.XTestFakeKeyEvent.restype = c.c_int
    x11.XDefaultRootWindow.argtypes = [c.c_void_p]
    x11.XDefaultRootWindow.restype = c.c_ulong
    x11.XInternAtom.argtypes = [c.c_void_p, c.c_char_p, c.c_int]
    x11.XInternAtom.restype = c.c_ulong
    x11.XGrabServer.argtypes = x11.XUngrabServer.argtypes = [c.c_void_p]
    x11.XFree.argtypes = [c.c_void_p]
    uchar_pointer = c.POINTER(c.c_ubyte)
    x11.XGetWindowProperty.argtypes = [
        c.c_void_p, c.c_ulong, c.c_ulong, c.c_long, c.c_long, c.c_int, c.c_ulong,
        c.POINTER(c.c_ulong), c.POINTER(c.c_int), c.POINTER(c.c_ulong),
        c.POINTER(c.c_ulong), c.POINTER(uchar_pointer),
    ]
    display = x11.XOpenDisplay(display_name.encode())
    if not display:
        raise RuntimeError("cannot open authenticated X display")
    try:
        control = x11.XKeysymToKeycode(display, 0xFFE3)
        reload_key = x11.XKeysymToKeycode(display, ord("r"))
        if not control or not reload_key:
            raise RuntimeError("reload keys unavailable")
        root = x11.XDefaultRootWindow(display)
        atom = x11.XInternAtom(display, b"_NET_ACTIVE_WINDOW", 1)
        value_type, value_format = c.c_ulong(), c.c_int()
        count, remaining, value = c.c_ulong(), c.c_ulong(), uchar_pointer()
        x11.XGrabServer(display)
        try:
            status = x11.XGetWindowProperty(
                display, root, atom, 0, 1, 0, 33, c.byref(value_type), c.byref(value_format),
                c.byref(count), c.byref(remaining), c.byref(value),
            )
            try:
                if (status or value_type.value != 33 or value_format.value != 32 or count.value != 1
                        or c.cast(value, c.POINTER(c.c_ulong))[0] != expected_window):
                    raise RuntimeError("active kiosk window changed before reload")
            finally:
                if value:
                    x11.XFree(value)
            try:
                for key, pressed in ((control, 1), (reload_key, 1), (reload_key, 0)):
                    if not xtst.XTestFakeKeyEvent(display, key, pressed, 0):
                        raise RuntimeError("XTEST keyboard event failed")
            finally:
                xtst.XTestFakeKeyEvent(display, control, 0, 0)
        finally:
            x11.XUngrabServer(display)
    finally:
        x11.XCloseDisplay(display)
