"""
check_usb.py - finds the usual USB problems BEFORE you flash the ESP32 (Windows and Linux).

    python check_usb.py        (plug the board in first)

It checks: is the board visible? is the cable charge-only? (Windows) is the USB driver
installed? (Linux) did "brltty" steal it, are you in the "dialout" group?
Is there a browser that can flash (Chrome or Edge)?
"""

import getpass
import glob
import os
import shutil
import subprocess
import sys

from portable import IS_WINDOWS, fix_console

# USB chip IDs used on ESP32 boards (vendor:product) -> (name, Windows driver page)
CHIPS = {
    "10c4:ea60": ("CP2102 / CP210x (Silicon Labs)",
                  "https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers"),
    "1a86:7523": ("CH340 (WCH)", "https://www.wch-ic.com/downloads/CH341SER_EXE.html"),
    "1a86:55d4": ("CH9102 / CH343 (WCH)", "https://www.wch-ic.com/downloads/CH343SER_EXE.html"),
    "1a86:55d3": ("CH343 (WCH)", "https://www.wch-ic.com/downloads/CH343SER_EXE.html"),
    "0403:6001": ("FT232 (FTDI)", "https://ftdichip.com/drivers/vcp-drivers/"),
    "303a:1001": ("ESP32-S3 / C3 / C6 built-in USB", None),
    "303a:0002": ("ESP32-S2 built-in USB", None),
}


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def serial_ports():
    """[(port, 'vid:pid' or '', description)] using pyserial (works on every OS)."""
    try:
        from serial.tools import list_ports
    except ImportError:
        ports = sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))
        return [(p, "", "") for p in ports]
    out = []
    for p in list_ports.comports():
        vidpid = f"{p.vid:04x}:{p.pid:04x}" if p.vid is not None else ""
        out.append((p.device, vidpid, p.description or ""))
    return out


def windows_usb_devices():
    """VID:PID of every USB device Windows knows, including ones WITHOUT a driver."""
    text = run(["powershell", "-NoProfile", "-Command",
                "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB*' } | "
                "ForEach-Object { $_.Status + '|' + $_.InstanceId + '|' + $_.FriendlyName }"])
    found = {}
    for line in text.splitlines():
        parts = line.strip().split("|")
        if len(parts) < 2:
            continue
        status, inst = parts[0], parts[1].upper()
        if "VID_" in inst and "PID_" in inst:
            vid = inst.split("VID_")[1][:4].lower()
            pid = inst.split("PID_")[1][:4].lower()
            found[f"{vid}:{pid}"] = status
    return found


def find_browser():
    names = ["google-chrome", "google-chrome-stable", "chrome", "msedge", "microsoft-edge"]
    for n in names:
        if shutil.which(n):
            return n
    if IS_WINDOWS:
        for env in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env, "")
            for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
                if base and os.path.exists(os.path.join(base, rel)):
                    return os.path.join(base, rel)
    for n in ("chromium", "chromium-browser"):
        if shutil.which(n):
            return n
    return None


def main():
    fix_console()
    problems = 0
    print("WiFi Radar USB check (" + ("Windows" if IS_WINDOWS else sys.platform) + ")\n" + "-" * 48)

    ports = serial_ports()
    known_ports = [(dev, vp, desc) for dev, vp, desc in ports if vp in CHIPS]

    # 1) Is a known USB-serial chip connected?
    chips = {vp for _, vp, _ in known_ports}
    no_driver = {}
    if IS_WINDOWS:
        for vp, status in windows_usb_devices().items():
            if vp in CHIPS:
                if status.upper() == "OK":
                    chips.add(vp)
                else:
                    no_driver[vp] = status
    else:
        lsusb = run(["lsusb"])
        chips |= {vp for vp in CHIPS if vp in lsusb}

    if chips or no_driver:
        for vp in sorted(chips | set(no_driver)):
            print(f"[OK]   USB chip found: {CHIPS[vp][0]} ({vp})")
    else:
        problems += 1
        print("[FAIL] No ESP32 USB chip found.")
        print("       Most common cause: a CHARGE-ONLY cable (it powers the board but has no data wires).")
        print("       Try another cable (one that can move files to a phone), and another USB port.")
        print("       Is the board's red power LED on?")

    # 2) Did a serial port appear?
    if known_ports:
        for dev, vp, desc in known_ports:
            print(f"[OK]   Serial port: {dev}  ({desc or CHIPS[vp][0]})")
    elif not chips:
        usb_ports = [p for p in ports if p[1]]                 # skip the built-in ttyS* ports
        if usb_ports:
            print("[info] Other USB serial ports (unknown chip, may still be the board): " +
                  ", ".join(f"{d} ({vp} {desc})" for d, vp, desc in usb_ports))
    if no_driver:
        for vp in no_driver:
            problems += 1
            name, url = CHIPS[vp]
            print(f"[FAIL] Windows sees the {name} chip but has NO DRIVER for it (no COM port).")
            print(f"       Install the driver: {url}   then unplug and replug the board.")
    elif chips and not known_ports:
        problems += 1
        if IS_WINDOWS:
            vp = sorted(chips)[0]
            print("[FAIL] The chip is there but no COM port appeared. Install/repair the driver:")
            print(f"       {CHIPS[vp][1] or 'Windows Update'}   then unplug and replug.")
        else:
            print("[FAIL] The chip is there but no /dev/ttyUSB* or /dev/ttyACM* appeared.")

    if not IS_WINDOWS:
        # 3) brltty (a braille-display program) grabs CH340 boards on Ubuntu
        brltty = shutil.which("brltty") or os.path.exists("/usr/bin/brltty")
        ch340 = any(v.startswith("1a86") for v in chips)
        if brltty and (ch340 or (chips and not known_ports)):
            problems += 1
            print("[FAIL] 'brltty' is installed and can steal CH340 boards (the port appears and vanishes).")
            print("       Fix (you don't need braille support):  sudo apt remove brltty   then unplug/replug.")
        elif brltty:
            print("[info] 'brltty' is installed. If the port keeps disappearing:  sudo apt remove brltty")

        # 4) Permission: the user must be in the 'dialout' group
        import grp
        user = getpass.getuser()
        try:
            gid = grp.getgrnam("dialout").gr_gid
            added = user in grp.getgrnam("dialout").gr_mem
            in_group = gid in os.getgroups() or os.getgid() == gid      # active in THIS login session?
        except KeyError:
            in_group, added = True, True
        if in_group:
            print(f"[OK]   User '{user}' is in the 'dialout' group")
        elif added:
            problems += 1
            print(f"[FAIL] '{user}' was added to 'dialout', but this login session doesn't have it yet.")
            print("       Fix: LOG OUT and log in again (or reboot), then reopen Chrome.")
        else:
            problems += 1
            print(f"[FAIL] User '{user}' is NOT in the 'dialout' group, so Chrome can't open the port.")
            print("       Fix:  sudo usermod -aG dialout $USER    then LOG OUT and log in again (or reboot).")
        for dev, _, _ in known_ports:
            if not os.access(dev, os.R_OK | os.W_OK):
                print(f"[warn] No read/write access to {dev} right now (fixed by the dialout step + re-login).")

    # 5) Browser for the web flasher (Web Serial: Chrome or Edge)
    browser = find_browser()
    if browser and "chromium" in os.path.basename(browser):
        print("[warn] Only Chromium found. The Snap version may not see USB ports; if so run:")
        print("       sudo snap connect chromium:raw-usb    or install Google Chrome.")
    elif browser:
        print(f"[OK]   Browser that can flash: {os.path.basename(browser)} (open espectre.dev/tools/flash)")
    else:
        problems += 1
        print("[FAIL] No Chrome or Edge found. Install Google Chrome: https://www.google.com/chrome/ "
              "(Firefox can't flash).")

    print("-" * 48)
    print("All good: open https://espectre.dev/tools/flash/ in Chrome or Edge (FIRMWARE.md, step 3)."
          if problems == 0 else f"{problems} problem(s) to fix first (see above).")
    return problems


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
