#!/usr/bin/env python3
"""Prepare a local, page-scoped Chromium extension for a kiosk launch."""
import json
from pathlib import Path
import shutil
import sys
import uuid
from urllib.parse import urlsplit, urlunsplit

dashboard, asset_directory, extension_directory = sys.argv[1:4]
keyboard = len(sys.argv) < 5 or sys.argv[4] == "1"
branding = Path(sys.argv[5]).resolve() if len(sys.argv) > 5 else None
url = urlsplit(dashboard)
if url.scheme == "file":
    pattern = "file:///*"
    scope = {"file": url.path}
elif url.scheme in ("http", "https") and url.hostname and not (url.username or url.password):
    hostname = url.hostname.encode("idna").decode()
    if ":" in hostname:
        hostname = f"[{hostname}]"
    pattern = f"{url.scheme}://{hostname}/*"
    scope = {"protocol": f"{url.scheme}:", "hostname": hostname, "port": str(url.port or "")}
    if (url.scheme, scope["port"]) in (("http", "80"), ("https", "443")):
        scope["port"] = ""
else:
    sys.exit("The touch keyboard requires a dashboard URL without embedded credentials.")

assets, extension = Path(asset_directory), Path(extension_directory)
extension.mkdir(mode=0o700, parents=True, exist_ok=True)
manifest = {
    "manifest_version": 3,
    "name": "MAX HomeOS Touch Keyboard",
    "version": "1.0.0",
    "content_scripts": [],
}
if keyboard:
    manifest["content_scripts"].append({"matches": [pattern], "js": ["scope.js", "keyboard.js"]})
    shutil.copyfile(assets / "keyboard.js", extension / "keyboard.js")
if branding:
    manifest["content_scripts"].append({
        "matches": [pattern],
        "css": ["startup.css"],
        "js": ["startup-config.js", "startup.js"],
        "run_at": "document_start",
    })
    manifest["web_accessible_resources"] = [{"resources": ["logo-max-homeos.png"], "matches": [pattern]}]
    startup = {
        "token": uuid.uuid4().hex,
        "dashboard": dashboard,
        "origin": "null" if url.scheme == "file" else f"{url.scheme}://{hostname}" + (f":{scope['port']}" if scope["port"] else ""),
    }
    runtime = Path(sys.argv[6])
    if url.scheme in ("http", "https"):
        marker = f"~max-homeos-startup={startup['token']}"
        (runtime / "startup-url").write_text(
            urlunsplit(url._replace(fragment=url.fragment + marker)), encoding="utf-8"
        )
    for name in ("startup.html", "startup.css", "logo-max-homeos.png"):
        (runtime / name).symlink_to(branding / name)
    (runtime / "startup.js").symlink_to(branding / "startup.js")
    config = f"const maxHomeOSStartup = {json.dumps(startup)};\n"
    for directory in (runtime, extension):
        (directory / "startup-config.js").write_text(config, encoding="utf-8")
    for name in ("startup.js", "startup.css", "logo-max-homeos.png"):
        shutil.copyfile(branding / name, extension / name)
(extension / "manifest.json").write_text(json.dumps(manifest) + "\n", encoding="utf-8")
(extension / "scope.js").write_text(
    f"const maxHomeOSKeyboardScope = {json.dumps(scope)};\n", encoding="utf-8"
)
