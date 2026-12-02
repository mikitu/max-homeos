#!/usr/bin/env python3
"""Collect bounded, private resource samples from the running kiosk."""
import argparse
import datetime
import json
import os
from pathlib import Path
import pwd
import re
import subprocess
import time

SYS = Path("/sys")
CGROUP = SYS / "fs/cgroup"
UID = os.getuid()
USER = pwd.getpwuid(UID).pw_name
APP_SLICE = CGROUP / f"user.slice/user-{UID}.slice/user@{UID}.service/app.slice"
AGENT_UNIT = f"max-homeos-agent@{USER}.service"
KIOSK_UNIT = f"max-homeos-kiosk-autostart@{USER}.service"
MAX_LOG_BYTES = 8 * 1024 * 1024


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def integer(value):
    try:
        return int(value)
    except ValueError:
        return None


def counters(path):
    return {parts[0].rstrip(":"): integer(parts[1])
            for line in read(path).splitlines() if len(parts := line.split()) >= 2}


def command(*args, env=None):
    try:
        return subprocess.run(args, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True, timeout=1)
    except (OSError, subprocess.TimeoutExpired):
        return None


def units(*names, user=False):
    scope = ("--user",) if user else ()
    result = command("systemctl", *scope, "show",
                     "--property=Id,MainPID,NRestarts,ControlGroup,ActiveState", *names)
    values = {}
    if result and result.returncode == 0:
        for block in result.stdout.strip().split("\n\n"):
            fields = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
            if "Id" in fields:
                values[fields.pop("Id")] = fields
    return values


def cgroup_sample(path):
    return {
        "memory_bytes": integer(read(path / "memory.current")),
        "cpu_us": counters(path / "cpu.stat").get("usage_usec"),
    }


def established_socket(pid):
    """Check for an established TCP socket owned by the agent without logging addresses."""
    if not pid:
        return False
    try:
        inodes = set()
        for fd in Path(f"/proc/{pid}/fd").iterdir():
            try:
                match = re.fullmatch(r"socket:\[(\d+)\]", os.readlink(fd))
            except FileNotFoundError:
                continue
            if match:
                inodes.add(match[1])
    except OSError:
        return None
    for table in ("tcp", "tcp6"):
        for line in read(f"/proc/{pid}/net/{table}").splitlines()[1:]:
            fields = line.split()
            if len(fields) > 9 and fields[3] == "01" and fields[9] in inodes:
                return True
    return False


def x11_probe():
    env = dict(os.environ, DISPLAY=":0", XAUTHORITY=str(Path.home() / ".Xauthority"))
    start = time.monotonic()
    result = command("xprop", "-root", "_NET_ACTIVE_WINDOW", env=env)
    if result is None or result.returncode:
        return {"roundtrip_ms": None, "window_present": None}
    return {"roundtrip_ms": round((time.monotonic() - start) * 1000, 2),
            "window_present": bool(re.search(r"0x[1-9a-f][0-9a-f]*", result.stdout))}


def sample():
    service = units(AGENT_UNIT, KIOSK_UNIT)
    agent = service.get(AGENT_UNIT, {})
    agent_pid = integer(agent.get("MainPID", ""))
    agent_group = agent.pop("ControlGroup", "")
    if agent_group:
        agent.update(cgroup_sample(CGROUP / agent_group.lstrip("/")))
    agent["rss_kib"] = counters(f"/proc/{agent_pid}/status").get("VmRSS")
    agent["tcp_established"] = established_socket(agent_pid)
    kiosk = service.get(KIOSK_UNIT, {})
    kiosk.pop("ControlGroup", None)
    chromium_groups = {}
    for path in [APP_SLICE / "max-homeos-kiosk.service",
                 *sorted(APP_SLICE.glob("app-org.chromium.Chromium-*.scope"))]:
        if path.is_dir():
            chromium_groups[path.name] = cgroup_sample(path)
    browser = units("max-homeos-kiosk.service", user=True).get("max-homeos-kiosk.service", {})
    browser.pop("ControlGroup", None)
    mem = counters("/proc/meminfo")
    disk = {}
    for path in SYS.glob("block/*"):
        if not (path / "device").exists():
            continue
        stats = read(path / "stat").split()
        if len(stats) > 6:
            disk[path.name] = {"sectors_read": int(stats[2]), "sectors_written": int(stats[6])}
    wifi = {}
    for path in SYS.glob("class/net/*/wireless"):
        interface = path.parent
        wifi[interface.name] = {
            key: integer(read(interface / "statistics" / key))
            for key in ("rx_bytes", "tx_bytes", "rx_errors", "tx_errors")
        }
        wifi[interface.name]["operstate"] = read(interface / "operstate")
    for line in read("/proc/net/wireless").splitlines()[2:]:
        name, _, fields = line.partition(":")
        values = fields.split()
        if name.strip() in wifi and len(values) >= 3:
            wifi[name.strip()]["signal_dbm"] = integer(values[2].rstrip("."))
    power = {}
    for path in SYS.glob("class/power_supply/*"):
        power[path.name] = {key: read(path / key)
                            for key in ("status", "capacity", "online", "current_now", "voltage_now")
                            if (path / key).exists()}
    journal = command("journalctl", "--disk-usage", "--no-pager", env=dict(os.environ, LC_ALL="C"))
    match = re.search(r"take up (\S+) in the file system", journal.stdout) if journal else None
    vm = counters("/proc/vmstat")
    return {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "monotonic_s": round(time.monotonic(), 3),
        "cpu_jiffies": list(map(int, read("/proc/stat").splitlines()[0].split()[1:9])),
        "memory_kib": {key: mem.get(key) for key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree")},
        "swap_pages": {key: vm.get(key) for key in ("pswpin", "pswpout")},
        "thermal_millic": {path.name: integer(read(path / "temp"))
                           for path in SYS.glob("class/thermal/thermal_zone*")},
        "disk": disk, "journal_usage_visible": match[1] if match else None, "wifi": wifi, "power": power, "agent": agent, "kiosk": kiosk, "browser": browser,
        "chromium_cgroups": chromium_groups, "x11": x11_probe(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interval", type=int, default=60, help="seconds between samples (5–3600)")
    parser.add_argument("--duration", type=int, default=86400, help="seconds to collect (5–86400)")
    args = parser.parse_args()
    if not 5 <= args.interval <= 3600 or not args.interval <= args.duration <= 86400:
        parser.error("require 5 <= interval <= 3600 and interval <= duration <= 86400")
    if UID == 0:
        parser.error("run as the unprivileged kiosk owner")
    os.umask(0o077)
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    directory = state / "max-homeos/stability"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
    path = directory / f"{stamp}-{os.getpid()}.jsonl"
    start = time.monotonic()
    with path.open("x", buffering=1) as output:
        print(path, flush=True)
        for offset in range(0, args.duration + 1, args.interval):
            time.sleep(max(0, start + offset - time.monotonic()))
            record = json.dumps(sample(), separators=(",", ":"))
            if output.tell() + len(record) + 1 > MAX_LOG_BYTES:
                break
            print(record, file=output)


if __name__ == "__main__":
    main()
