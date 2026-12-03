#!/usr/bin/env python3
"""One-step DevTime setup for macOS, Windows and Linux. Stdlib only.

1. Asks for your DevTime API key and checks it against the server.
2. Updates ~/.wakatime.cfg. If WakaTime is already configured, heartbeats go to both.
3. Uploads Claude Code token history, then repeats every hour.

Safe to run again.
"""
import argparse
import base64
import configparser
import getpass
import os
import plistlib
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = "https://devtime-api-rxc1.onrender.com/api/v1"
HOME = Path.home()
CFG = HOME / ".wakatime.cfg"
DIR = HOME / ".devtime"
LABEL = "com.devtime.ai"


def check_key(url, key):
    auth = base64.b64encode(key.encode()).decode()
    req = urllib.request.Request(
        f"{url}/ai-usage", data=b"[]", method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"})
    try:
        urllib.request.urlopen(req, timeout=90).close()
    except urllib.error.HTTPError as e:
        sys.exit("The server rejected this key. Create a new one on the Setup page." if e.code == 401
                 else f"Server error {e.code}. Try again in a minute.")
    except urllib.error.URLError as e:
        sys.exit(f"Cannot reach {url}: {e.reason}")


def set_line(lines, section, name, value):
    """Set `name = value` inside [section], leaving every other line untouched."""
    header = f"[{section}]"
    start = next((i for i, l in enumerate(lines) if l.strip() == header), None)
    if start is None:
        lines += [header, f"{name} = {value}"]
        return
    i = start + 1
    while i < len(lines) and not lines[i].lstrip().startswith("["):
        if lines[i].split("=")[0].strip() == name:
            lines[i] = f"{name} = {value}"
            return
        i += 1
    lines.insert(start + 1, f"{name} = {value}")


def write_wakatime_cfg(url, key):
    text = CFG.read_text(encoding="utf-8") if CFG.exists() else ""
    cfg = configparser.ConfigParser(interpolation=None, strict=False)
    cfg.read_string(text)
    old_key = cfg.get("settings", "api_key", fallback="")
    old_url = cfg.get("settings", "api_url", fallback="")
    if CFG.exists():
        backup = CFG.with_name(".wakatime.cfg.before-devtime")
        if not backup.exists():
            shutil.copy2(CFG, backup)
    lines = text.splitlines()
    if old_key and old_key != key and old_url.rstrip("/") != url:
        set_line(lines, "api_urls", ".*", f"{url}|{key}")
        mode = "WakaTime kept, DevTime added"
    else:
        set_line(lines, "settings", "api_url", url)
        set_line(lines, "settings", "api_key", key)
        mode = "DevTime only"
    CFG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return mode


def write_private(path, text):
    path.write_text(text, encoding="utf-8")
    os.chmod(path, 0o600)


def schedule(script):
    """Run the AI usage collector every hour. Returns a description."""
    if sys.platform == "darwin":
        plist = HOME / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        plist.parent.mkdir(parents=True, exist_ok=True)
        with open(plist, "wb") as f:
            plistlib.dump({"Label": LABEL, "ProgramArguments": [sys.executable, str(script)],
                           "StartInterval": 3600, "RunAtLoad": True,
                           "StandardOutPath": str(DIR / "ai.log"),
                           "StandardErrorPath": str(DIR / "ai.log")}, f)
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
        subprocess.run(["launchctl", "load", str(plist)], check=True)
        return "hourly (macOS LaunchAgent)"
    if os.name == "nt":
        pyw = Path(sys.executable).with_name("pythonw.exe")  # no console window every hour
        exe = pyw if pyw.exists() else Path(sys.executable)
        subprocess.run(["schtasks", "/Create", "/F", "/SC", "HOURLY", "/TN", "DevTime AI usage",
                        "/TR", f'"{exe}" "{script}"'], check=True)
        return "hourly (Windows Task Scheduler)"
    return f"not scheduled. Add to crontab: 0 * * * * {sys.executable} {script}"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--no-schedule", action="store_true")
    a = ap.parse_args()
    url = a.url.rstrip("/")

    print("DevTime setup\n\nGet your key: DevTime dashboard > Setup > New key > Copy key")
    key = os.getenv("DEVTIME_API_KEY") or getpass.getpass("Paste key (stays hidden), press Enter: ")
    key = key.strip()
    if not key.startswith("waka_"):
        sys.exit("A DevTime key starts with waka_")
    print("Checking key (a sleeping server can take a minute)...")
    check_key(url, key)

    print("Editor tracking:", write_wakatime_cfg(url, key))
    DIR.mkdir(exist_ok=True)
    write_private(DIR / "config.cfg", f"[settings]\napi_url = {url}\napi_key = {key}\n")
    script = DIR / "devtime_ai.py"
    shutil.copy2(Path(__file__).with_name("devtime_ai.py"), script)

    if (HOME / ".claude" / "projects").exists():
        print("Uploading Claude Code history...")
        subprocess.run([sys.executable, str(script), "--full"], check=True)
    else:
        print("No Claude Code history yet.")
    if not a.no_schedule:
        print("AI usage upload:", schedule(script))
    if not (HOME / ".wakatime" / "wakatime-cli").exists() and not list((HOME / ".wakatime").glob("wakatime-cli*")):
        print("\nNo WakaTime plugin found. Install one in your editor: https://wakatime.com/plugins")
    print("\nDone.")


if __name__ == "__main__":
    main()
