"""
setup_env.py - checks and installs everything WiFi Radar needs (Windows and Linux).

Easiest:  double-click SETUP_WINDOWS.bat (Windows)   or run  ./setup_linux.sh  (Linux)

    python setup_env.py              check + install what's missing + self-test (needs internet once)
    python setup_env.py --check      only check and report, install nothing
    python setup_env.py --retrain    also retrain every classifier from its recordings
    python setup_env.py --quick      skip the unit tests (faster)
    python setup_env.py --board      also look for the ESP32 on the current network
    python setup_env.py --usb        also run the USB check (board plugged in)

It uses ONLY the Python standard library, so it runs before anything is installed.
Every check prints [OK], [FIX] (repaired), [WARN] or [FAIL] with what to do.
"""

import argparse
import glob
import os
import platform
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
from portable import IS_WINDOWS, fix_console, secret_dir, venv_python  # noqa: E402

MIN_PY = (3, 9)
PACKAGES = ["requests", "numpy", "matplotlib", "sklearn", "serial", "pytest"]
FOLDERS = ["logs", "snapshots", "recordings", "charts", "models", "environments"]


class Report:
    def __init__(self):
        self.fails, self.warns, self.fixes = [], [], []

    def ok(self, text):
        print(f"  [OK]   {text}")

    def fix(self, text):
        print(f"  [FIX]  {text}")
        self.fixes.append(text)

    def warn(self, text, how=""):
        print(f"  [WARN] {text}" + (f"\n         -> {how}" if how else ""))
        self.warns.append(text)

    def fail(self, text, how=""):
        print(f"  [FAIL] {text}" + (f"\n         -> {how}" if how else ""))
        self.fails.append(text)


def step(n, title):
    print(f"\n{n}. {title}")


def run(cmd, timeout=900, show=False):
    """Run a command; returns (exit_code, output)."""
    try:
        p = subprocess.run(cmd, cwd=HERE, timeout=timeout, text=True,
                           stdout=None if show else subprocess.PIPE,
                           stderr=subprocess.STDOUT if not show else None)
        return p.returncode, (p.stdout or "")
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)


def check_python(rep):
    v = sys.version_info
    text = f"Python {v.major}.{v.minor}.{v.micro} at {sys.executable}"
    if v[:2] < MIN_PY:
        rep.fail(text + f" is too old (need {MIN_PY[0]}.{MIN_PY[1]}+)",
                 "install Python 3.12 from https://www.python.org/downloads/" if IS_WINDOWS
                 else "sudo apt install python3")
        return False
    rep.ok(text)
    try:
        import tkinter  # noqa: F401
        rep.ok("Tk (window toolkit for the dashboard) is available")
    except ImportError:
        rep.fail("Tk is missing: the dashboard window can't open (text mode --no-gui still works)",
                 "re-run the Python installer > Modify > tick 'tcl/tk and IDLE'" if IS_WINDOWS
                 else "sudo apt install python3-tk")
    return True


def ensure_venv(rep, check_only):
    py = venv_python()
    if os.path.exists(py):
        code, out = run([py, "-c", "import sys; print(sys.version.split()[0])"], timeout=60)
        if code == 0:
            rep.ok(f"virtual environment .venv (Python {out.strip()})")
            return py
        rep.warn(".venv exists but its Python doesn't run (moved from another PC?)")
    elif os.path.isdir(".venv"):
        rep.warn(".venv was made on another operating system (copied folder)")
    else:
        if check_only:
            rep.fail("no virtual environment .venv yet", "run the setup without --check")
            return None
    if check_only:
        rep.fail(".venv is not usable", "run the setup without --check")
        return None
    if os.path.isdir(".venv"):
        shutil.rmtree(".venv", ignore_errors=True)
    print("         creating .venv (about 20 s)...")
    code, out = run([sys.executable, "-m", "venv", ".venv"], timeout=300)
    if code != 0 or not os.path.exists(py):
        how = ("sudo apt install python3-venv   (or python3.12-venv), then run this again"
               if not IS_WINDOWS else "re-install Python from python.org (tick 'Add python.exe to PATH')")
        last = out.strip().splitlines()[-1] if out.strip() else ""
        rep.fail("could not create the virtual environment " + last, how)
        return None
    rep.fix("created the virtual environment .venv")
    return py


def missing_packages(py):
    code, out = run([py, "-c", "import importlib.util as u; "
                     f"print(' '.join(m for m in {PACKAGES!r} if u.find_spec(m) is None))"], timeout=120)
    return out.split() if code == 0 else PACKAGES


def ensure_packages(rep, py, check_only):
    missing = missing_packages(py)
    if not missing:
        code, out = run([py, "-c", "import sklearn, numpy, matplotlib, requests; "
                         "print(f'scikit-learn {sklearn.__version__}, numpy {numpy.__version__}, "
                         "matplotlib {matplotlib.__version__}, requests {requests.__version__}')"])
        rep.ok("packages installed: " + out.strip())
        return True
    if check_only:
        rep.fail("missing packages: " + ", ".join(missing), "run the setup without --check")
        return False
    print(f"         installing {', '.join(missing)} (needs internet, 1-5 min)...")
    run([py, "-m", "pip", "install", "--upgrade", "pip", "-q"], timeout=600)
    code, out = run([py, "-m", "pip", "install", "-r", "requirements.txt"], timeout=1800, show=True)
    still = missing_packages(py)
    if code != 0 or still:
        rep.fail("could not install: " + ", ".join(still or missing),
                 "check the internet connection (the radar hotspot has none: switch to Wi-Fi with "
                 "internet for the setup), then run the setup again")
        return False
    rep.fix("installed the Python packages from requirements.txt")
    return True


def ensure_folders(rep, check_only=False):
    made = [f for f in FOLDERS if not os.path.isdir(f)]
    if check_only:
        if made:
            rep.warn("missing folders: " + ", ".join(made), "run the setup without --check")
    else:
        for f in made:
            os.makedirs(f, exist_ok=True)
    if not IS_WINDOWS:                    # some unzip tools drop the "executable" flag
        for sh in glob.glob("*.sh"):
            if not os.access(sh, os.X_OK):
                if check_only:
                    rep.warn(f"{sh} is not executable", f"run: bash {sh}  (or the setup without --check)")
                else:
                    os.chmod(sh, 0o755)
                    rep.fix(f"made {sh} executable")
    test = os.path.join("logs" if os.path.isdir("logs") else ".", ".write_test")
    try:
        with open(test, "w") as fh:
            fh.write("ok")
        os.remove(test)
        rep.ok("project folder is writable" + (f" (created {', '.join(made)})" if made and not check_only else ""))
    except OSError:
        rep.fail("can't write in the project folder", "copy the folder somewhere you own, e.g. Documents")


def models_to_check():
    """[(model file, how to retrain it as a command list)]"""
    items = []
    if glob.glob(os.path.join("recordings", "*.csv")):
        items.append((os.path.join("models", "activity_classifier.pkl"), ["train_classifier.py"]))
    items.append((os.path.join("models", "activity_classifier_simulated.pkl"), ["train_classifier.py", "--simulate"]))
    for prof in sorted(glob.glob(os.path.join("environments", "*", "profile.json"))):
        name = os.path.basename(os.path.dirname(prof))
        if glob.glob(os.path.join("environments", name, "recordings", "*.csv")):
            items.append((os.path.join("environments", name, "model.pkl"),
                          ["train_environment.py", name, "--train-only"]))
    return items


def ensure_models(rep, py, check_only, force):
    probe = ("import sys, warnings, pickle; warnings.simplefilter('error'); "
             "b = pickle.load(open(sys.argv[1], 'rb')); b['model'].predict_proba([[0.0] * 10])")
    for path, cmd in models_to_check():
        ok = os.path.exists(path) and run([py, "-c", probe, path], timeout=120)[0] == 0
        if ok and not force:
            rep.ok(f"model loads: {path}")
            continue
        why = "retraining (asked)" if ok else ("missing" if not os.path.exists(path)
                                             else "made with another scikit-learn version")
        if check_only:
            rep.warn(f"model {path}: {why}", "run: python setup_env.py --retrain")
            continue
        code, out = run([py] + cmd, timeout=900)
        if code == 0:
            rep.fix(f"retrained {path} ({why})")
        else:
            rep.warn(f"could not retrain {path}", out.strip().splitlines()[-1] if out.strip() else "")


def run_tests(rep, py):
    print("         running the self-tests (about 15 s)...")
    code, out = run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"], timeout=600)
    last = [ln for ln in out.strip().splitlines() if ln.strip()][-1:] or ["no output"]
    if code == 0:
        rep.ok("self-tests: " + last[0].strip("= "))
    else:
        print(out[-2500:])
        rep.fail("some self-tests failed: " + last[0].strip("= "), "send the output above to the team")


def smoke_test(rep, py):
    """Run the real app for 20 simulated seconds in text mode (logs go to a temporary folder)."""
    code_txt = ("import tempfile, config, wifi_radar; config.LOG_FOLDER = tempfile.mkdtemp(); "
                "wifi_radar.main(['--sim', '--scenario', 'walk', '--no-gui', '--fast', "
                "'--duration', '20', '--seed', '1', '--no-env'])")
    code, out = run([py, "-c", code_txt], timeout=180)
    if code == 0 and "Decision changes per rule" in out:
        rep.ok("the app runs (20 s simulator test, text mode)")
    else:
        print(out[-1500:])
        rep.fail("the app did not run in the simulator test", "see the output above")


def check_telegram(rep):
    path = os.path.join(secret_dir(), "telegram.env")
    if os.environ.get("WIFI_RADAR_TELEGRAM_TOKEN") or os.path.exists(path):
        rep.ok("Telegram is set up (" + ("environment variables" if os.environ.get("WIFI_RADAR_TELEGRAM_TOKEN")
                                         else path) + ")")
    else:
        rep.warn("Telegram alerts are not set up (optional)",
                 "see documents/Telegram_Setup_Guide.pdf, or run: python telegram_setup.py")


def main():
    fix_console()
    ap = argparse.ArgumentParser(description="Check and install the WiFi Radar environment")
    ap.add_argument("--check", action="store_true", help="only check, install nothing")
    ap.add_argument("--retrain", action="store_true", help="retrain every classifier")
    ap.add_argument("--quick", action="store_true", help="skip the unit tests")
    ap.add_argument("--board", action="store_true", help="look for the ESP32 on this network")
    ap.add_argument("--usb", action="store_true", help="run the USB check")
    args = ap.parse_args()

    print("=" * 64)
    print(" WiFi Radar setup  ·  " + platform.system() + " " + platform.release()
          + ("  ·  CHECK ONLY" if args.check else ""))
    print(" Folder: " + HERE)
    print("=" * 64)
    rep = Report()

    step(1, "Python")
    if not check_python(rep):
        return finish(rep)
    step(2, "Virtual environment (.venv, private to this folder)")
    py = ensure_venv(rep, args.check)
    if not py:
        return finish(rep)
    step(3, "Python packages")
    if not ensure_packages(rep, py, args.check):
        return finish(rep)
    step(4, "Folders")
    ensure_folders(rep, args.check)
    step(5, "Trained models")
    ensure_models(rep, py, args.check, args.retrain)
    step(6, "Self-test")
    smoke_test(rep, py)
    if not args.quick:
        run_tests(rep, py)
    step(7, "Optional parts")
    check_telegram(rep)
    if args.usb:
        code, out = run([py, "check_usb.py"], timeout=60)
        print("\n".join("         " + ln for ln in out.strip().splitlines()))
        (rep.ok if code == 0 else rep.warn)("USB check " + ("passed" if code == 0 else "found problems (see above)"))
    if args.board:
        code, out = run([py, "find_board.py"], timeout=120)
        print("\n".join("         " + ln for ln in out.strip().splitlines()[-8:]))
        (rep.ok if code == 0 else rep.warn)("ESP32 " + ("found on this network" if code == 0
                                                        else "not found (is this laptop on the phone hotspot?)"))
    return finish(rep)


def finish(rep):
    print("\n" + "=" * 64)
    if rep.fails:
        print(f" NOT READY: {len(rep.fails)} problem(s) to fix (see [FAIL] above), then run the setup again.")
        code = 1
    else:
        print(" READY." + (f"  ({len(rep.fixes)} thing(s) installed or repaired)" if rep.fixes else ""))
        print(" Start the app:  " + ("double-click START_WINDOWS.bat" if IS_WINDOWS else "./start_linux.sh"))
        code = 0
    if rep.warns:
        print(f" {len(rep.warns)} warning(s): optional, see [WARN] above.")
    print("=" * 64)
    return code


if __name__ == "__main__":
    sys.exit(main())
