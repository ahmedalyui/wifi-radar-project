"""
train_environment.py - train WiFi Radar for a NEW room (classroom, lab, corridor, another flat).

Every room reflects Wi-Fi differently, so the radar works best with a profile made in the
room where it will be used. This script records the three situations, trains the
empty / still / walking classifier on them, tunes the settings, and saves it all as an
"environment" you can switch to with one word.

    python train_environment.py classroom                guided: record 3 x 2 min, train, tune
    python train_environment.py classroom --seconds 90   shorter recordings
    python train_environment.py classroom                (again) adds another round -> more data
    python train_environment.py classroom --train-only   retrain from the room's recordings
    python train_environment.py home --from-folder recordings   make a profile from existing CSVs
    python train_environment.py demo_room --sim          SIMULATED room, no board (practice / tests)
    python train_environment.py --list                   show the trained rooms

Then use it:
    python wifi_radar.py --env classroom      (or set ACTIVE_ENVIRONMENT = "classroom" in config.py)

Before recording: laptop and board on the phone hotspot, board 3-8 m from the phone in the
place you will use it, no espectre.dev Monitor tab open.
"""

import argparse
import glob
import os
import shutil
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

try:
    import config
    import environments as envs
    from portable import fix_console
    from train_classifier import CLASSES, load_recordings, train_and_save
except ImportError as e:
    sys.exit(f"Missing Python package ({e.name}). Run the setup first: SETUP_WINDOWS.bat or ./setup_linux.sh")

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


def record_real(name, seconds, host):
    """Guided recording with the real board, into environments/<name>/recordings/."""
    import wifi_radar
    from find_board import resolve_host
    host = host or resolve_host(config.ESP32_HOST)
    if not host:
        sys.exit("Board not found. Is the laptop on the phone hotspot? Try: python find_board.py\n"
                 "(No board? Practise with:  python train_environment.py NAME --sim)")
    print(f"Board: {host}.  Room '{name}': {len(STEPS)} recordings x {seconds} s.  Ctrl+C stops at any time.\n")
    for label, what, lead in STEPS:
        print(f"=== {label.upper()} ===  {what}")
        input("  Press Enter when ready... ")
        countdown(lead, "Recording")
        wifi_radar.main(["--host", host, "--env", name, "--record", label, "--duration", str(seconds),
                         "--no-countdown"])
        print("\a  done.\n")


def record_simulated(name, seconds):
    """SIMULATED recordings of a made-up room. Each room name gives a different signal strength."""
    import csv
    from simulator import STEP_S, SimSource
    folder = envs.recordings_dir(name)
    os.makedirs(folder, exist_ok=True)
    room = zlib.crc32(name.encode()) % 1000              # same name -> same simulated room
    gain = 0.75 + (room % 50) / 100                      # 0.75 .. 1.24: weaker or stronger room
    rnd = len(glob.glob(os.path.join(folder, "*.csv"))) // 3 + 1
    for label, kind in (("empty", "empty"), ("still", "still"), ("walking", "walk")):
        src = SimSource.steady(kind, threshold=config.SIM_THRESHOLD, seed=room * 10 + rnd * 3 + len(label),
                               start_time=0.0, gain=gain)
        path = os.path.join(folder, f"{label}_sim_round{rnd}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t", "source", "label", "state", "score", "threshold"])
            for r in src.poll(seconds - STEP_S):
                w.writerow([f"{r.t:.3f}", "sim", label, r.state, r.score, r.threshold])
    print(f"Wrote SIMULATED recordings (round {rnd}, signal gain {gain:.2f}) to {folder}")


def import_folder(name, folder):
    dest = envs.recordings_dir(name)
    os.makedirs(dest, exist_ok=True)
    n = 0
    for path in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        if os.path.basename(path).split("_")[0] in CLASSES:
            shutil.copy2(path, dest)
            n += 1
    if not n:
        sys.exit(f"No empty_/still_/walking_ CSV files found in {folder}")
    print(f"Copied {n} recordings from {folder} to {dest}")


def train(name, verbose=True):
    """Train + tune from every recording of the room; write model, charts and profile.json."""
    folder = envs.recordings_dir(name)
    recs = load_recordings(folder)
    have = sorted({r["label"] for r in recs})
    if have != CLASSES:
        raise SystemExit(f"Room '{name}' needs recordings of {CLASSES}, found {have or 'none'} in {folder}.")
    simulated = all(r["simulated"] for r in recs)
    tag = ("SIMULATED DATA" if simulated else "real recordings") + f" · room '{name}'"

    charts = os.path.join(envs.env_dir(name), "charts")
    metrics = train_and_save(recs, charts, envs.model_path(name), verbose=verbose)
    settings, meas, notes, curves = envs.analyse(recs, config.PRESENCE_WINDOW_S, config.PRESENCE_MIN_RATIO)
    os.makedirs(charts, exist_ok=True)
    envs.plot_tuning(curves, os.path.join(charts, "tuning.png"), tag)

    profile = envs.load_profile(name) or envs.new_profile(name, simulated)
    profile.update({
        "updated": time.strftime("%Y-%m-%dT%H:%M:%S"), "simulated": simulated,
        "recordings": len(recs),
        "settings": settings, "measurements": meas, "notes": notes,
        "classifier": {"file": envs.MODEL_FILE,
                       "accuracy": round(metrics["accuracy_random_forest"], 3),
                       "espectre_alone": round(metrics["accuracy_espectre_alone"], 3),
                       "per_class": metrics["per_class"],
                       "train_windows": metrics["train_windows"], "test_windows": metrics["test_windows"]},
    })
    envs.save_profile(profile)
    return profile


def print_summary(p):
    c, m = p["classifier"], p["measurements"]
    sim = "  (SIMULATED DATA)" if p["simulated"] else ""
    print("\n" + "=" * 64)
    print(f" Room '{p['name']}' is trained{sim}")
    print("=" * 64)
    print(f" Recordings: {p['recordings']}   seconds: {m['seconds_recorded']}")
    print(f" Classifier accuracy: {c['accuracy']:.0%}   (ESPectre alone: {c['espectre_alone']:.0%})")
    for cls, v in c["per_class"].items():
        print(f"   {cls:8} recognised {v['recall']:.0%} of the time")
    print(" Tuned settings (used automatically with --env):")
    for k, v in p["settings"].items():
        print(f"   {k:20} = {v if v is not None else 'keep config.py value'}")
    for n in p["notes"]:
        print(" - " + n)
    print(f"\n Charts:  {os.path.join(envs.env_dir(p['name']), 'charts')}")
    print(f" Use it:  python wifi_radar.py --env {p['name']}" + (" --sim" if p["simulated"] else " --demo"))
    print(f" Always:  set ACTIVE_ENVIRONMENT = \"{p['name']}\" in config.py")
    if c["accuracy"] < 0.6 and not p["simulated"]:
        print(" Tip: accuracy is low. Record another round (run this again) with the board in its final place.")


def list_all():
    names = envs.list_envs()
    if not names:
        print("No trained rooms yet. Make one:  python train_environment.py classroom")
        return
    print(f"{'room':16} {'data':10} {'accuracy':>9} {'recordings':>11}  updated")
    for n in names:
        p = envs.load_profile(n)
        acc = p.get("classifier", {}).get("accuracy")
        print(f"{n:16} {'SIMULATED' if p.get('simulated') else 'real':10} "
              f"{(f'{acc:.0%}' if acc is not None else '-'):>9} {p.get('recordings', 0):>11}  {p.get('updated', '')}")
    active = config.ACTIVE_ENVIRONMENT
    print(f"\nActive by default (config.ACTIVE_ENVIRONMENT): {active or 'none'}")


def main(argv=None):
    fix_console()
    ap = argparse.ArgumentParser(description="Train WiFi Radar for a new room (environment profile)")
    ap.add_argument("name", nargs="?", help="room name: letters, digits, - or _ (e.g. classroom, lab2)")
    ap.add_argument("--seconds", type=int, default=120, help="length of each recording (default 120)")
    ap.add_argument("--host", help="board IP (default: find it)")
    ap.add_argument("--train-only", action="store_true", help="don't record, just retrain")
    ap.add_argument("--from-folder", metavar="FOLDER", help="import existing recordings from FOLDER first")
    ap.add_argument("--sim", action="store_true", help="SIMULATED recordings (no board needed)")
    ap.add_argument("--list", action="store_true", help="list the trained rooms")
    args = ap.parse_args(argv)

    if args.list:
        return list_all()
    if not args.name:
        ap.error("give a room name, e.g.  python train_environment.py classroom   (or --list)")
    if not envs.valid_name(args.name):
        ap.error("room name: only letters, digits, - and _ (max 40), e.g. classroom_b12")
    if args.seconds < 60:
        ap.error("--seconds must be at least 60 (the classifier needs enough windows to learn and test)")

    if args.from_folder:
        import_folder(args.name, args.from_folder)
    elif args.sim:
        record_simulated(args.name, args.seconds)
    elif not args.train_only:
        record_real(args.name, args.seconds, args.host)

    profile = train(args.name)
    print_summary(profile)
    return profile


if __name__ == "__main__":
    main()
