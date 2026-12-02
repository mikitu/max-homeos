import runpy
import socket
import tempfile
import unittest
from pathlib import Path


display_busy = runpy.run_path(
    Path(__file__).resolve().parents[1] / "scripts/kiosk/display-busy.py"
)["display_busy"]


class DisplayGuardTests(unittest.TestCase):
    def test_stale_socket_is_free_and_live_socket_is_busy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "X0")
            self.assertFalse(display_busy(path))
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(path)
                listener.listen(1)
                self.assertTrue(display_busy(path))
            self.assertTrue(Path(path).is_socket())
            self.assertFalse(display_busy(path))

    def test_abstract_socket_is_busy(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "X0")
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind("\0" + path)
                listener.listen(1)
                self.assertTrue(display_busy(path))
