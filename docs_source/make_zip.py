"""
make_zip.py - packs the project into WiFi_Radar_Project.zip (top folder WiFi_Radar/).

    python docs_source/make_zip.py

Leaves out what is machine-specific or rebuilt automatically: .venv (each PC makes its own with
the setup), caches, the last board IP, temporary build files and the zip itself.
Shell scripts keep their "executable" permission so ./setup_linux.sh works after unzipping.
"""
import os
import re
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "WiFi_Radar_Project.zip")
TOP = "WiFi_Radar"
SKIP_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache", ".git", ".idea", ".vscode"}
SKIP_FILES = {".last_board_ip", os.path.basename(OUT), os.path.basename(OUT) + ".part"}
SKIP_RE = re.compile(r"(\.pyc$|^_built|\.tmp$|~$)")
TOKEN_RE = re.compile(rb"\b\d{8,10}:[A-Za-z0-9_-]{30,}\b")      # a Telegram bot token


def files():
    for d, dirs, names in os.walk(ROOT):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for n in sorted(names):
            if n in SKIP_FILES or SKIP_RE.search(n):
                continue
            yield os.path.join(d, n)


def main():
    count, size = 0, 0
    with zipfile.ZipFile(OUT + ".part", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in files():
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            data = open(path, "rb").read()
            if TOKEN_RE.search(data):
                sys.exit(f"STOP: {rel} seems to contain a Telegram bot token. Remove it first.")
            info = zipfile.ZipInfo(f"{TOP}/{rel}", time.localtime(os.path.getmtime(path))[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if rel.endswith(".sh") else 0o644
            info.external_attr = (0o100000 | mode) << 16
            z.writestr(info, data)
            count, size = count + 1, size + len(data)
    os.replace(OUT + ".part", OUT)
    print(f"wrote {OUT}: {count} files, {size / 1e6:.1f} MB -> {os.path.getsize(OUT) / 1e6:.1f} MB zipped")


if __name__ == "__main__":
    main()
