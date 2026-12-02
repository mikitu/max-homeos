"""MAX HomeOS telemetry and allowlisted MQTT controls."""
import argparse
import hashlib
import json
import logging
import os
import queue
import re
import signal
import ssl
import subprocess
import stat
import threading
import time
import tomllib
from pathlib import Path

import paho.mqtt.client as mqtt

from panel import Panel, read

LOG = logging.getLogger("max-homeos")
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = Path.home() / ".config/max-homeos/mqtt.toml"

SENSORS = {
    "cpu_temperature": ("CPU temperature", "°C", "temperature"),
    "cpu_usage": ("CPU usage", "%", None),
    "memory_usage": ("Memory usage", "%", None),
    "available_memory": ("Available memory", "MiB", "data_size"),
    "disk_usage": ("Disk usage", "%", None),
    "battery_level": ("Battery level", "%", "battery"),
    "battery_status": ("Battery status", None, None),
    "wifi_signal": ("Wi-Fi signal", "dBm", "signal_strength"),
    "ip_address": ("IP address", None, None),
    "uptime": ("Uptime", "s", "duration"),
    "browser_status": ("Browser status", None, None),
    "brightness_actual": ("Applied brightness", "%", None),
    "version": ("Version", None, None),
}
COMMANDS = ("display", "brightness", "reload_dashboard", "restart_browser", "reboot")


def json_payload(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def bounded(value, name, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer between {minimum} and {maximum}")
    return value


def detect_hardware(root=Path("/sys")):
    drm = root / "class/drm"
    connectors = [path.name for path in sorted(drm.glob("card*-*"))
                  if read(path / "status") == "connected"]
    internal = [name for name in connectors if re.match(r"card[0-9]+-(eDP|LVDS|DSI)-", name)]
    return {
        "connector": internal or connectors,
        "backlight": [path.name for path in sorted((root / "class/backlight").glob("*"))
                      if (path / "max_brightness").is_file()],
    }


def config_from(path):
    with path.open("rb") as stream:
        config = tomllib.load(stream)
    broker = config["mqtt"]
    if not isinstance(broker.get("host"), str) or not broker["host"].strip():
        raise ValueError("MQTT host is required")
    tls = broker.setdefault("tls", True)
    if type(tls) is not bool:
        raise ValueError("MQTT tls must be a boolean")
    broker["port"] = bounded(broker.get("port", 8883 if tls else 1883), "port", 1, 65535)
    for key, default, pattern in (
        ("topic_prefix", "max-homeos", r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*"),
        ("discovery_prefix", "homeassistant", r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*"),
    ):
        value = broker.setdefault(key, default)
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            raise ValueError(f"invalid MQTT {key}")
    username = broker.get("username")
    if "password" in broker:
        raise ValueError("use password_file for credentials")
    if username:
        if not isinstance(username, str) or not broker.get("password_file"):
            raise ValueError("MQTT username requires password_file")
        credential = Path(broker["password_file"]).expanduser()
        with credential.open(encoding="utf-8") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) & 0o077):
                raise ValueError("password_file must be private and owned by the agent user")
            broker["secret"] = stream.read().rstrip("\r\n")
        if not broker["secret"]:
            raise ValueError("MQTT password is empty")
    elif broker.get("password_file"):
        raise ValueError("password_file requires a username")
    panel = config.setdefault("panel", {})
    polling = config.setdefault("polling", {})
    polling["telemetry_seconds"] = bounded(polling.get("telemetry_seconds", 30), "telemetry_seconds", 5, 3600)
    polling["display_seconds"] = bounded(polling.get("display_seconds", 5), "display_seconds", 1, 300)
    for key, default in (
        ("connector", "auto"), ("backlight", "auto"), ("wifi_interface", ""),
    ):
        value = panel.setdefault(key, default)
        if not isinstance(value, str) or (value and not re.fullmatch(r"[A-Za-z0-9_-]+", value)):
            raise ValueError(f"invalid {key}")
    if "auto" in (panel["connector"], panel["backlight"]):
        candidates = detect_hardware()
        for key, devices in candidates.items():
            if panel[key] == "auto":
                if len(devices) != 1:
                    raise ValueError(f"set panel.{key} explicitly; detected {len(devices)} candidates")
                panel[key] = devices[0]
    if not panel["connector"] or not panel["backlight"]:
        raise ValueError("connector and backlight must be configured")
    if not isinstance(panel.setdefault("display", ":0"), str) or not re.fullmatch(r":\d+", panel["display"]):
        raise ValueError("display must be a local X display number")
    if type(panel.setdefault("allow_reboot", False)) is not bool:
        raise ValueError("allow_reboot must be a boolean")
    return config


def device_id():
    machine_id = read(Path("/etc/machine-id"))
    if not re.fullmatch(r"[0-9a-f]{32}", machine_id):
        raise ValueError("valid system machine-id required")
    raw = f"max-homeos:{machine_id}".encode()
    return "maxpanel-" + hashlib.sha256(raw).hexdigest()[:16]


def device_model():
    product = read(Path("/sys/class/dmi/id/product_name"))
    return product if product and product.lower() not in {
        "to be filled by o.e.m.", "system product name", "default string", "not specified",
    } else "Generic x86 tablet"


def command_value(name, payload):
    if name == "display":
        return payload.decode("ascii") if payload in {b"ON", b"OFF"} else None
    if name == "brightness":
        if not re.fullmatch(rb"[0-9]{1,3}(?:\.0{1,3})?", payload):
            return None
        value = int(payload.split(b".", 1)[0])
        return value if 0 <= value <= 100 else None
    if name in COMMANDS and payload == b"PRESS":
        return True
    return None


class Agent:
    def __init__(self, config):
        self.config = config
        self.panel = Panel(config["panel"])
        os.environ["XAUTHORITY"] = self.panel.env["XAUTHORITY"]
        self.identifier = device_id()
        self.version = (ROOT / "VERSION").read_text().strip()
        broker = config["mqtt"]
        self.base = f"{broker['topic_prefix']}/{self.identifier}"
        self.discovery = f"{broker['discovery_prefix']}/device/{self.identifier}/config"
        self.birth = f"{broker['discovery_prefix']}/status"
        self.reboot_enabled = (
            config["panel"]["allow_reboot"] and Path("/etc/systemd/system/max-homeos-reboot.service").is_file()
        )
        if config["panel"]["allow_reboot"] and not self.reboot_enabled:
            LOG.warning("reboot disabled because its optional systemd unit is missing")
        self.actions = {
            f"{self.base}/command/{name}": name for name in COMMANDS
            if name != "reboot" or self.reboot_enabled
        }
        self.inbox = queue.Queue(maxsize=16)
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.announce = threading.Event()
        self.epoch = 0
        self.last_command = {}
        self.state = {"version": self.version}
        self.last_display = None
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=self.identifier, protocol=mqtt.MQTTv5
        )
        self.client.will_set(f"{self.base}/availability", "offline", qos=1, retain=True)
        self.client.reconnect_delay_set(2, 60)
        self.client.max_queued_messages_set(24)
        if broker.get("username"):
            self.client.username_pw_set(broker["username"], broker["secret"])
        if broker["tls"]:
            self.client.tls_set_context(ssl.create_default_context(cafile=broker.get("ca_file")))
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_connect_fail = self.on_connect_fail
        self.client.on_message = self.on_message
        self.client.on_publish = self.on_publish
        self.client.on_subscribe = self.on_subscribe

    def on_connect(self, client, _userdata, _flags, reason, _properties):
        if reason.is_failure:
            LOG.warning("broker rejected connection (%s)", reason)
            return
        self.epoch += 1
        options = mqtt.SubscribeOptions(qos=1, retainAsPublished=True, retainHandling=2)
        client.subscribe([(topic, options) for topic in (*self.actions, self.birth)])
        self.announce.set()
        self.wake.set()
        LOG.info("MQTT connected")

    def on_disconnect(self, _client, _userdata, _flags, reason, _properties):
        self.epoch += 1
        if not self.stop.is_set():
            LOG.info("MQTT disconnected (%s)", reason)
        self.wake.set()

    @staticmethod
    def on_connect_fail(_client, _userdata):
        LOG.info("MQTT connection unavailable, retrying with backoff")

    @staticmethod
    def on_publish(_client, _userdata, _mid, reason, _properties):
        if reason.is_failure:
            LOG.warning("broker rejected publication (%s)", reason)

    @staticmethod
    def on_subscribe(_client, _userdata, _mid, reasons, _properties):
        if any(reason.is_failure for reason in reasons):
            LOG.warning("broker rejected at least one subscription")

    def on_message(self, _client, _userdata, message):
        if message.topic == self.birth and message.payload == b"online":
            self.announce.set()
            self.wake.set()
        if message.retain or message.dup or len(message.payload) > 16:
            return
        name = self.actions.get(message.topic)
        if not name:
            return
        value = command_value(name, message.payload)
        if value is not None:
            try:
                self.inbox.put_nowait((self.epoch, name, value))
            except queue.Full:
                return
            self.wake.set()

    def discovery_payload(self):
        components = {}

        def component(name, platform, label, state_key=None, **extra):
            config = {
                "p": platform,
                "name": label,
                "unique_id": f"{self.identifier}_{name}",
                "default_entity_id": f"{platform}.max_homepanel_{name}",
                **extra,
            }
            if state_key:
                config["state_topic"] = f"{self.base}/state"
                config["value_template"] = "{{ value_json." + state_key + " }}"
            components[name] = config

        for name, (label, unit, device_class) in SENSORS.items():
            extra = {"entity_category": "diagnostic"}
            if unit:
                extra.update(unit_of_measurement=unit, state_class="measurement")
            if device_class:
                extra["device_class"] = device_class
            component(name, "sensor", label, name, **extra)
        component("ac_power", "binary_sensor", "AC power", "ac_power", device_class="plug")
        component("display_status", "binary_sensor", "Display on", "display_status")
        kiosk_availability = [
            {"topic": f"{self.base}/availability"},
            {"topic": f"{self.base}/kiosk"},
        ]
        component(
            "display", "switch", "Display", "display_status",
            command_topic=f"{self.base}/command/display", availability=kiosk_availability,
            availability_mode="all", retain=False,
        )
        component(
            "brightness", "number", "Brightness", "brightness", min=0, max=100, step=1,
            unit_of_measurement="%", mode="slider", command_topic=f"{self.base}/command/brightness",
            availability=kiosk_availability, availability_mode="all", retain=False,
        )
        for button, label in (("reload_dashboard", "Reload dashboard"), ("restart_browser", "Restart Chromium")):
            component(
                button, "button", label, command_topic=f"{self.base}/command/{button}",
                availability=kiosk_availability, availability_mode="all", retain=False,
            )
        component(
            "reboot", "button", "System reboot", command_topic=f"{self.base}/command/reboot",
            availability=[
                {"topic": f"{self.base}/availability"}, {"topic": f"{self.base}/reboot_enabled"}
            ],
            availability_mode="all", retain=False,
        )
        return {
            "device": {
                "identifiers": [self.identifier], "name": "MAX HomePanel", "manufacturer": "MAX HomeOS",
                "model": device_model(), "sw_version": self.version,
            },
            "origin": {"name": "MAX HomeOS Agent", "sw_version": self.version},
            "availability": [{"topic": f"{self.base}/availability"}],
            "qos": 1,
            "components": components,
        }

    def publish(self, topic, value):
        return self.client.publish(topic, value, qos=1, retain=True)

    def publish_state(self, sample_all=False, force=False):
        display = self.panel.display_state()
        if sample_all:
            self.state.update(self.panel.telemetry())
            connection = self.client.socket()
            try:
                self.state["ip_address"] = connection.getsockname()[0] if connection else None
            except OSError:
                self.state["ip_address"] = None
        if sample_all or force or display != self.last_display:
            self.state.update(display)
            self.publish(f"{self.base}/state", json_payload(self.state))
            if force or self.last_display is None or self.last_display["browser_status"] != display["browser_status"]:
                self.publish(f"{self.base}/kiosk", "online" if display["browser_status"] == "running" else "offline")
            self.last_display = display

    def execute(self, name, value):
        now = time.monotonic()
        if now - self.last_command.get(name, -100) < (3 if name in {"reload_dashboard", "restart_browser", "reboot"} else 0.4):
            return
        self.last_command[name] = now
        try:
            if name == "display":
                self.panel.display(value)
            elif name == "brightness":
                self.panel.brightness(value)
            elif name == "reload_dashboard":
                self.panel.reload_dashboard()
            elif name == "restart_browser":
                self.panel.restart_browser()
            elif name == "reboot" and self.reboot_enabled:
                self.panel.reboot()
            else:
                return
        except (OSError, RuntimeError, ValueError, IndexError, subprocess.SubprocessError) as error:
            LOG.warning("command %s failed (%s)", name, type(error).__name__)
        else:
            LOG.info("command %s completed", name)

    def halt(self, *_args):
        self.stop.set()
        self.wake.set()

    def run(self):
        broker = self.config["mqtt"]
        self.client.connect_async(broker["host"], broker["port"], keepalive=20)
        self.client.loop_start()
        next_state = next_display = 0
        try:
            while not self.stop.is_set():
                self.wake.clear()
                now = time.monotonic()
                if not self.client.is_connected():
                    self.wake.wait(5)
                    continue
                if self.announce.is_set():
                    self.announce.clear()
                    self.publish(self.discovery, json_payload(self.discovery_payload()))
                    self.publish(f"{self.base}/reboot_enabled", "online" if self.reboot_enabled else "offline")
                    self.publish_state(sample_all=True, force=True)
                    self.publish(f"{self.base}/availability", "online")
                    next_state = now + self.config["polling"]["telemetry_seconds"]
                    next_display = now + self.config["polling"]["display_seconds"]
                try:
                    epoch, name, value = self.inbox.get_nowait()
                except queue.Empty:
                    command = False
                else:
                    command = epoch == self.epoch and self.client.is_connected()
                    if command:
                        self.execute(name, value)
                    if not self.inbox.empty():
                        self.wake.set()
                if command or now >= min(next_state, next_display):
                    sample_all = now >= next_state
                    self.publish_state(sample_all=sample_all, force=command)
                    next_display = now + self.config["polling"]["display_seconds"]
                    if sample_all:
                        next_state = now + self.config["polling"]["telemetry_seconds"]
                self.wake.wait(max(0, min(next_state, next_display) - time.monotonic()))
        finally:
            if self.client.is_connected():
                try:
                    final = self.publish(f"{self.base}/availability", "offline")
                    final.wait_for_publish(3)
                    if final.is_published():
                        self.client.disconnect()
                except (RuntimeError, ValueError):
                    pass
            self.client.loop_stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--check", action="store_true", help="validate configuration without connecting")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if os.getuid() == 0:
            raise ValueError("the agent must run unprivileged")
        agent = Agent(config_from(args.config))
    except (KeyError, OSError, ValueError) as error:
        LOG.error("configuration check failed: %s", error)
        return 2
    if args.check:
        print(f"Configuration valid. Device {agent.identifier}; discovery {agent.discovery}.")
        return 0
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, agent.halt)
    agent.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
