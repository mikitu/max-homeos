"""Treat display :0 as busy only if an X11 socket is live or inaccessible."""
import socket
import sys


def display_busy(address):
    for name in (address, "\0" + address):
        with socket.socket(socket.AF_UNIX) as display:
            display.settimeout(1)
            try:
                display.connect(name)
            except (FileNotFoundError, ConnectionRefusedError):
                continue
            except OSError:
                return True
            else:
                return True
    return False


if __name__ == "__main__":
    sys.exit(0 if display_busy("/tmp/.X11-unix/X0") else 1)
