"""
portable.py - small helpers so WiFi Radar runs the same on Windows and Linux.

    IS_WINDOWS           True on Windows
    fix_console()        print Unicode (·, ≥, ✅) without crashing an old Windows console
    venv_python()        path of the project's virtual-environment Python
    activate_hint()      the command that activates the virtual environment on this OS
    run_hint(script)     how to run a project script on this OS (e.g. "radar.bat wifi_radar.py")
    secret_dir()         private folder OUTSIDE the project for the Telegram token
    set_env_hint(k, v)   how to set an environment variable in this OS's terminal
"""

import os
import sys

IS_WINDOWS = os.name == "nt"
HERE = os.path.dirname(os.path.abspath(__file__))


def fix_console():
    """Windows terminals can use an old code page (cp1252/cp437) that can't print '≥' or emoji.
    Switch stdout/stderr to UTF-8 and replace anything that still can't be shown."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def venv_python(root=HERE):
    if IS_WINDOWS:
        return os.path.join(root, ".venv", "Scripts", "python.exe")
    return os.path.join(root, ".venv", "bin", "python")


def activate_hint():
    return r".venv\Scripts\activate" if IS_WINDOWS else "source .venv/bin/activate"


def run_hint(script_and_args):
    """The beginner-friendly way to run a script: through the launcher, which uses the venv."""
    return ("radar.bat " if IS_WINDOWS else "./radar.sh ") + script_and_args


def secret_dir():
    """Windows: %APPDATA%\\wifi_radar   Linux/macOS: ~/.config/wifi_radar (outside the project)."""
    if IS_WINDOWS and os.environ.get("APPDATA"):
        return os.path.join(os.environ["APPDATA"], "wifi_radar")
    return os.path.join(os.path.expanduser("~"), ".config", "wifi_radar")


def set_env_hint(name, value):
    if IS_WINDOWS:
        return f'set {name}={value}      (PowerShell:  $env:{name}="{value}")'
    return f'export {name}="{value}"'
