#!/usr/bin/env python3
"""Resolve a protected installation path and render a systemd unit template."""
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


def install_path(value):
    if not re.fullmatch(r"/(?:usr/local/lib|opt)(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)+", value):
        raise ValueError("choose an absolute application directory under /usr/local/lib or /opt")
    target = Path(value)
    protected = (target / name for name in (
        "agent", "assets", "assets/branding", "assets/kiosk-test",
        "assets/touch-keyboard", "scripts", "scripts/kiosk",
    ))
    for path in (*reversed(target.parents), target, *protected):
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError(f"installation ancestor must be a root-owned protected directory: {path}")
    return target


def main():
    try:
        target = install_path(os.environ.get("MAX_HOMEOS_LIBDIR", "/usr/local/lib/max-homeos"))
        if len(sys.argv) == 1:
            print(target)
            return
        if len(sys.argv) != 2 or os.geteuid() != 0:
            raise ValueError("rendering a system unit requires root and exactly one unit template")
        template = Path(sys.argv[1])
        if template.name not in (
            "max-homeos-agent@.service",
            "max-homeos-kiosk-autostart@.service",
            "max-homeos-power-button@.service",
        ):
            raise ValueError("unknown MAX HomeOS system unit")
        unit = template.read_text().replace("@MAX_HOMEOS_LIBDIR@", str(target))
        destination = Path("/etc/systemd/system") / template.name
        with tempfile.NamedTemporaryFile(mode="w", dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
            try:
                stream.write(unit)
                stream.flush()
                temporary.chmod(0o644)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
