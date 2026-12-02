import queue
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from main import Agent, command_value, config_from, detect_hardware
from panel import Panel


class AgentTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.path = self.directory / "mqtt.toml"

    def config(self, extra=""):
        self.path.write_text('[mqtt]\nhost = "localhost"\ntls = false\n' + extra)
        with patch("main.detect_hardware", return_value={
            "connector": ["card0-eDP-1"], "backlight": ["intel_backlight"],
        }):
            return config_from(self.path)

    def test_hardware_detection_prefers_connected_internal_panels(self):
        for connector, state in (
            ("card1-eDP-1", "connected"), ("card0-HDMI-A-1", "connected"), ("card0-DSI-1", "disconnected"),
        ):
            path = self.directory / "class/drm" / connector
            path.mkdir(parents=True)
            (path / "status").write_text(state)
        backlight = self.directory / "class/backlight/panel"
        backlight.mkdir(parents=True)
        (backlight / "max_brightness").write_text("255")
        self.assertEqual(detect_hardware(self.directory), {
            "connector": ["card1-eDP-1"], "backlight": ["panel"],
        })

    def test_auto_hardware_detection_requires_explicit_choice_when_ambiguous(self):
        self.path.write_text('[mqtt]\nhost = "localhost"\n')
        with patch("main.detect_hardware", return_value={
            "connector": ["card0-eDP-1", "card1-eDP-1"], "backlight": ["panel"],
        }), self.assertRaisesRegex(ValueError, r"set panel\.connector explicitly"):
            config_from(self.path)

    def test_wifi_signal_rejects_driver_sentinel(self):
        panel = SimpleNamespace(interface="wlan0")
        for raw, expected in (("-256", None), ("-49", -49)):
            with self.subTest(raw=raw), patch("panel.read", return_value=f"header\nheader\nwlan0: 0000 60. {raw}. -256"):
                self.assertEqual(Panel.wifi_dbm(panel), expected)

    def test_allowlist_and_ranges(self):
        self.assertEqual(command_value("display", b"OFF"), "OFF")
        self.assertEqual(command_value("brightness", b"65.0"), 65)
        self.assertEqual(command_value("brightness", b"0"), 0)
        self.assertEqual(command_value("brightness", b"100"), 100)
        for value in (b"101", b"-1", b"NaN", b"1; reboot", b" 30", b"30.5"):
            with self.subTest(value=value):
                self.assertIsNone(command_value("brightness", value))
        self.assertIsNone(command_value("shell", b"PRESS"))

    def test_retained_duplicate_and_unknown_messages_are_rejected(self):
        agent = Agent(self.config())
        valid_topic = f"{agent.base}/command/reload_dashboard"
        for topic, retain, duplicate in (
            (valid_topic, True, False),
            (valid_topic, False, True),
            (f"{agent.base}/command/reboot", False, False),
            (f"{agent.base}/command/shell", False, False),
        ):
            agent.on_message(None, None, SimpleNamespace(
                topic=topic, retain=retain, dup=duplicate, payload=b"PRESS",
            ))
        with self.assertRaises(queue.Empty):
            agent.inbox.get_nowait()
        agent.on_message(None, None, SimpleNamespace(
            topic=valid_topic, retain=False, dup=False, payload=b"PRESS",
        ))
        self.assertEqual(agent.inbox.get_nowait(), (0, "reload_dashboard", True))

    def test_reboot_opt_in_dispatch_without_system_action(self):
        agent = Agent(self.config())
        agent.panel = Mock()
        agent.execute("reboot", True)
        agent.panel.reboot.assert_not_called()
        with patch("main.Path.is_file", return_value=True):
            enabled = Agent(self.config("\n[panel]\nallow_reboot = true\n"))
        enabled.panel = Mock()
        enabled.execute("reboot", True)
        enabled.panel.reboot.assert_called_once_with()

    def test_private_password_file_required(self):
        credential = self.directory / "test-password"
        credential.write_text("synthetic-fixture\n")
        credential.chmod(0o644)
        configuration = f'username = "test"\npassword_file = "{credential}"\n'
        with self.assertRaisesRegex(ValueError, "private"):
            self.config(configuration)
        credential.chmod(0o600)
        self.assertEqual(self.config(configuration)["mqtt"]["secret"], "synthetic-fixture")

    def test_discovery_uses_single_stable_device(self):
        agent = Agent(self.config())
        discovery = agent.discovery_payload()
        self.assertEqual(discovery["device"]["name"], "MAX HomePanel")
        self.assertEqual(discovery["device"]["identifiers"], [Agent(self.config()).identifier])
        self.assertEqual(discovery["device"]["sw_version"], agent.version)
        self.assertEqual(len(discovery["components"]), 20)
        ids = {entity["unique_id"] for entity in discovery["components"].values()}
        self.assertEqual(len(ids), 20)
        self.assertEqual(discovery["components"]["reboot"]["availability_mode"], "all")
        self.assertEqual(len(discovery["availability"]), 1)
        self.assertNotIn("availability_topic", discovery)


if __name__ == "__main__":
    unittest.main()
