"""
record_all.py - guided recording of the three classes for the classifier (real board).

    python record_all.py                  2 minutes each: empty, still, walking
    python record_all.py --seconds 90     shorter
    python record_all.py --round 2        a second set (another position / day): more honest results

Before you start: laptop and board on the phone hotspot, board 3-8 m from the phone,
no espectre.dev Monitor tab open. Then follow the instructions on screen.
Afterwards:  python train_classifier.py
"""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

import config  # noqa: E402
import wifi_radar  # noqa: E402
from find_board import resolve_host  # noqa: E402

STEPS = [
    ("empty", "LEAVE the room and close the door. Nobody inside (pets too).", 20),
    ("still", "SIT still on a chair 1-2 m from the line between phone and board. Breathe normally, no phone.", 8),
    ("walking", "WALK around the room at normal speed, crossing the phone-board line often.", 5),
]


def countdown(seconds, text):
    for s in range(seconds, 0, -1):
        print(f"\r  {text} starts in {s:2d} s ", end="", flush=True)
        time.sleep(1)
    print("\a\r  GO" + " " * 40)


def main():
    ap = argparse.ArgumentParser(description="Guided recording: empty / still / walking")
    ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--round", type=int, default=1,
                    help="just a reminder for yourself: every run adds new time-stamped files")
    ap.add_argument("--host", help="board IP (default: find it)")
    args = ap.parse_args()

    host = args.host or resolve_host(config.ESP32_HOST)
    if not host:
        sys.exit("Board not found. Is the laptop on the phone hotspot? Try: python find_board.py")
    print(f"Board: {host}.  {len(STEPS)} recordings x {args.seconds} s.  Ctrl+C stops at any time.\n")

    for label, what, lead in STEPS:
        print(f"=== {label.upper()} ===  {what}")
        input("  Press Enter when ready... ")
        countdown(lead, "Recording")
        # wifi_radar adds its own 5 s countdown before recording
        wifi_radar.main(["--host", host, "--record", label, "--duration", str(args.seconds)])
        print("\a  done.\n")
    print("All three recorded in recordings/.  Next:  python train_classifier.py")


if __name__ == "__main__":
    from portable import fix_console
    fix_console()
    main()
