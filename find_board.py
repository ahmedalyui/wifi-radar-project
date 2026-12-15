"""
find_board.py - finds the ESP32 (ESPectre) on the network this laptop is on.

    python find_board.py

It asks every address of your hotspot network (e.g. 192.168.43.1 ... 192.168.43.254)
"are you an ESPectre board?" on port 62587, all at once, in about 3 seconds.
Put the IP it prints into config.py (ESP32_HOST), or keep ESP32_HOST = "auto".
"""

import concurrent.futures as cf
import ipaddress
import os
import socket
import sys

import requests

import config

CACHE_FILE = ".last_board_ip"     # remembers the last board we found


def local_ipv4():
    """This laptop's IP address on the current network (no data is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def port_open(host, port, timeout=0.5):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ask_board(host, port=None, timeout=1.5):
    """Return the board's identity dict if `host` is an ESPectre board, else None."""
    port = port or config.ESP32_PORT
    try:
        r = requests.get(f"http://{host}:{port}/espectre/v1/device", timeout=timeout,
                         headers={"Origin": config.ESPECTRE_ORIGIN})
        if r.ok:
            info = r.json()
            if "device_id" in info or "firmware" in info:
                return info
    except (requests.RequestException, ValueError):
        pass
    return None


def scan(port=None, verbose=False):
    """Scan this laptop's /24 network. Returns a list of (ip, device_info)."""
    port = port or config.ESP32_PORT
    me = local_ipv4()
    if not me or me.startswith("127."):
        if verbose:
            print("This laptop is not connected to any network. Connect it to the phone hotspot first.")
        return []
    net = ipaddress.ip_network(me + "/24", strict=False)
    hosts = [str(h) for h in net.hosts() if str(h) != me]
    if verbose:
        print(f"This laptop is {me}. Scanning {net} for ESPectre on port {port}...")
    with cf.ThreadPoolExecutor(max_workers=64) as pool:
        open_hosts = [h for h, ok in zip(hosts, pool.map(lambda h: port_open(h, port), hosts)) if ok]
    found = []
    for h in open_hosts:
        info = ask_board(h, port)
        if info:
            found.append((h, info))
    return found


def resolve_host(setting, verbose=True):
    """Turn config.ESP32_HOST ("auto" or an IP) into an IP address, or None."""
    if setting and setting != "auto":
        return setting
    if os.path.exists(CACHE_FILE):                      # try last time's board first (fast)
        cached = open(CACHE_FILE).read().strip()
        if cached and ask_board(cached):
            if verbose:
                print(f"Found the board again at {cached}")
            return cached
    found = scan(verbose=verbose)
    if not found:
        return None
    ip, info = found[0]
    if verbose:
        print(f"Found ESPectre board '{info.get('name', '?')}' at {ip} "
              f"(firmware {info.get('firmware', '?')}, chip {info.get('chip', '?')})")
        if len(found) > 1:
            print("  (more boards found: " + ", ".join(i for i, _ in found[1:]) + ")")
    with open(CACHE_FILE, "w") as f:
        f.write(ip)
    return ip


def main():
    found = scan(verbose=True)
    if not found:
        print("\nNo ESPectre board found. Checklist:")
        print("  1. Is the board powered (red LED) and flashed with ESPectre? (FIRMWARE.md)")
        print("  2. Did you give it the hotspot name and password during flashing (Wi-Fi provisioning)?")
        print("  3. Is the hotspot 2.4 GHz? (Android: Hotspot > AP band > 2.4 GHz; iPhone: 'Maximize Compatibility')")
        print("  4. Is THIS laptop connected to the same hotspot?")
        print("  5. Look at the phone's 'connected devices' list: the board shows as 'espressif' or 'espectre-...'.")
        print("     Then try:  python wifi_radar.py --host THAT_IP")
        sys.exit(1)
    print()
    for ip, info in found:
        print(f"  {ip:15}  name={info.get('name')}  firmware={info.get('firmware')}  "
              f"chip={info.get('chip')}  frontend={info.get('frontend')}")
    with open(CACHE_FILE, "w") as f:
        f.write(found[0][0])
    print(f"\nPut this in config.py:   ESP32_HOST = \"{found[0][0]}\"   (or keep \"auto\")")


if __name__ == "__main__":
    from portable import fix_console
    fix_console()
    main()
