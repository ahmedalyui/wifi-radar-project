#!/usr/bin/env bash
# Run any WiFi Radar script with the project's Python, e.g.
#    ./radar.sh wifi_radar.py --sim --demo
#    ./radar.sh train_environment.py classroom
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then echo "Run ./setup_linux.sh first."; exit 1; fi
exec .venv/bin/python "$@"
