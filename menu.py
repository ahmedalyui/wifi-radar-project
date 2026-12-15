"""
menu.py - a simple numbered menu, so nobody has to remember commands.

Start it with START_WINDOWS.bat (Windows, double-click) or ./start_linux.sh (Linux).
Every choice just runs one of the normal scripts with the right options.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
from portable import IS_WINDOWS, fix_console  # noqa: E402

try:
    import config
    import environments as envs
except ImportError as e:
    sys.exit(f"Missing package ({e.name}). Run the setup first: "
             + ("SETUP_WINDOWS.bat" if IS_WINDOWS else "./setup_linux.sh"))

ITEMS = [
    ("1", "Demo with the SIMULATOR (no hardware needed)"),
    ("2", "LIVE with the ESP32 - class demo (short timers)"),
    ("3", "LIVE with the ESP32 - normal use (5-minute timers)"),
    ("4", "Choose the room (environment profile)"),
    ("5", "Train the radar for a NEW room"),
    ("6", "Find the ESP32 on the network"),
    ("7", "Check the USB cable / driver (before flashing)"),
    ("8", "Set up Telegram alerts"),
    ("9", "Charts of the last session (for the report)"),
    ("10", "Check / repair the installation"),
    ("0", "Quit"),
]


def py(*args):
    """Run a project script with this same Python (the virtual environment)."""
    print("\n> python " + " ".join(args) + "\n")
    try:
        return subprocess.call([sys.executable] + list(args), cwd=HERE)
    except KeyboardInterrupt:
        return 1


def ask(text, default=""):
    try:
        value = input(f"{text}" + (f" [{default}]" if default else "") + ": ").strip()
    except EOFError:
        value = ""
    return value or default


def pause():
    try:
        input("\nPress Enter to go back to the menu...")
    except EOFError:
        pass


def choose_room(current):
    names = envs.list_envs()
    if not names:
        print("\nNo trained rooms yet. Use option 5 to train one (about 8 minutes).")
        return current
    print()
    py("train_environment.py", "--list")
    print("\n  0  no room (default model)")
    for i, n in enumerate(names, 1):
        print(f"  {i}  {n}")
    pick = ask("Use which room", "0")
    if pick.isdigit() and 1 <= int(pick) <= len(names):
        room = names[int(pick) - 1]
        print(f"Room '{room}' selected for this menu. To make it permanent set "
              f"ACTIVE_ENVIRONMENT = \"{room}\" in config.py")
        return room
    return None


def train_room():
    print("\nTrain the radar for a new room. Put the board and the phone where you will use them.")
    name = ask("Room name (letters/digits, e.g. classroom)")
    if not envs.valid_name(name):
        print("Use only letters, digits, - or _")
        return
    kind = ask("1 = real board (records 3 x 2 min)   2 = SIMULATED practice room", "1")
    if kind == "2":
        py("train_environment.py", name, "--sim")
    else:
        seconds = ask("Seconds per recording", "120")
        py("train_environment.py", name, "--seconds", seconds if seconds.isdigit() else "120")


def main():
    fix_console()
    room = config.ACTIVE_ENVIRONMENT
    while True:
        print("\n" + "=" * 56)
        print("  WiFi Radar  ·  camera-free motion sensing + DSS")
        print(f"  room: {room or 'default (no room profile)'}")
        print("=" * 56)
        for key, text in ITEMS:
            print(f"  {key:>2}  {text}")
        choice = ask("\nChoose a number")
        env = ["--env", room] if room else ["--no-env"]
        if choice == "1":
            print("In the window: m = someone walks, a = arm/disarm, q = quit")
            py("wifi_radar.py", "--sim", "--demo", *(["--env", room] if room and _sim_room(room) else ["--no-env"]))
        elif choice == "2":
            print("Laptop and board must be on the phone hotspot (2.4 GHz). q = quit")
            py("wifi_radar.py", "--demo", *env)
        elif choice == "3":
            py("wifi_radar.py", *env)
        elif choice == "4":
            room = choose_room(room)
        elif choice == "5":
            train_room()
            pause()
        elif choice == "6":
            py("find_board.py")
            pause()
        elif choice == "7":
            py("check_usb.py")
            pause()
        elif choice == "8":
            print("You need: Telegram on your phone, internet on this laptop, and a bot token from "
                  "@BotFather.\nFull steps: documents/Telegram_Setup_Guide.pdf")
            py("telegram_setup.py")
            pause()
        elif choice == "9":
            py("plot_session.py")
            pause()
        elif choice == "10":
            py("setup_env.py", "--quick")
            pause()
        elif choice in ("0", "q", "quit", "exit"):
            return
        else:
            print("Type one of the numbers in the list.")


def _sim_room(room):
    """With the simulator, only a SIMULATED room profile makes sense."""
    p = envs.load_profile(room) or {}
    return bool(p.get("simulated"))


if __name__ == "__main__":
    main()
