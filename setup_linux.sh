#!/usr/bin/env bash
# WiFi Radar - one-command setup for Linux:   ./setup_linux.sh
# It finds Python 3, creates .venv, installs the packages and runs the self-tests.
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is not installed. Ubuntu/Debian:  sudo apt install python3 python3-venv python3-tk"
  exit 1
fi
python3 setup_env.py "$@"
