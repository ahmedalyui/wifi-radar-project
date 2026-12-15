#!/usr/bin/env bash
# WiFi Radar - start menu for Linux:   ./start_linux.sh
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "WiFi Radar is not set up yet on this computer. Running the setup first..."
  ./setup_linux.sh || exit 1
fi
exec .venv/bin/python menu.py
