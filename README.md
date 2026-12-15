# WiFi Radar: detecting people with Wi-Fi signals only (no camera)

An ESP32 running the open-source **ESPectre** firmware measures the Wi-Fi channel (CSI) and
reports a **motion score** about 4 times a second. This laptop app reads that score over
Wi-Fi, runs a **rule-based Decision Support System** (5 rules, timers, explanations and a
weighted risk score), shows a live **dashboard**, logs everything to CSV, sends
**Telegram** alerts, and can be **trained for a new room** in about 8 minutes.
Runs on **Windows 10/11 and Linux** from the same folder.

## Start here

| | Windows | Linux |
|---|---|---|
| 1. Install once (needs internet) | double-click `SETUP_WINDOWS.bat` | `./setup_linux.sh` |
| 2. Start (numbered menu) | double-click `START_WINDOWS.bat` | `./start_linux.sh` |
| Run one script directly | `radar.bat wifi_radar.py --sim --demo` | `./radar.sh wifi_radar.py --sim --demo` |

Windows: install Python 3.12 from python.org first and tick **"Add python.exe to PATH"**.
Linux (Ubuntu): `sudo apt install python3-venv python3-tk` first.

## Project layout

```
wifi_radar.py            start the app (real board, or --sim for the simulator)
radar_app.py             connects the pieces: source -> DSS -> log -> dashboard -> Telegram
decision_engine.py       the DSS: the 5 rules, timers, risk score and explanations
dashboard.py             the live matplotlib window
config.py                every threshold and timer, commented
espectre_client.py       talks to the ESPectre HTTP API on the ESP32
simulator.py             the same data without hardware
activity_classifier.py   empty / still / walking classifier
train_classifier.py      trains the default classifier into models/
train_environment.py     trains a room profile into environments/<room>/
environments.py          loads and applies a room profile
session_logger.py        session and event CSV logs
telegram_alert.py        phone and group alerts
menu.py                  the numbered menu behind START_WINDOWS.bat
setup_env.py             install, check and repair
find_board.py            finds the board on the hotspot network
fake_board.py            a pretend ESPectre board on this laptop
check_usb.py             USB cable, driver and permission check before flashing
record_all.py            guided recording of the three classes
plot_session.py          charts of the newest session, for the report
tests/                   36 unit tests, no hardware needed
models/                  the default classifier (.pkl)
recordings/              labelled CSI recordings, used for training
logs/                    session and event CSVs from past runs
charts/                  charts made from past sessions
snapshots/               dashboard snapshots taken with the "s" key
environments/<room>/     one trained room: model.pkl, profile.json, its recordings and charts
documents/               report, slides, guides and test sheets (PDF / PPTX)
docs_source/             HTML and CSS that build documents/
report_source/           HTML and CSS that build the full report
shopping_list/           the shopping list page and its photos
SETUP_WINDOWS.bat  START_WINDOWS.bat  radar.bat          Windows launchers
setup_linux.sh     start_linux.sh      radar.sh           Linux launchers
FIRMWARE.md  DEMO_SCRIPT.md  TEST_PLAN.md  PLAN.md  START_HERE.txt   notes and plans
```

## Documents (`documents/`)

| File | For |
|---|---|
| `Slides_WiFi_Radar.pptx` (+ `.pdf`) | the presentation for Dr. Fatma, with speaker notes |
| `Usage_Guide.pdf` | install and use it, step by step (Windows + Linux) |
| `Telegram_Setup_Guide.pdf` | alerts on your phone or in a team group |
| `Team_Technical_Report.pdf` | how every part works, file by file (for the team) |
| `Remaining_Tests.pdf` | printable sheets for the tests still to do |
| `WiFi_Radar_Report.pdf` | the full project report: physics, DSS, scenarios, results, viva Q&A |
| `WiFi_Radar_Shopping_List.pdf` | what to buy, with photos and EGP prices |

Also: `FIRMWARE.md` (flash the board), `DEMO_SCRIPT.md` (5-minute demo), `TEST_PLAN.md`, `PLAN.md`.

## The menu

```
 1  Demo with the SIMULATOR (no hardware needed)
 2  LIVE with the ESP32 - class demo (short timers)
 3  LIVE with the ESP32 - normal use (5-minute timers)
 4  Choose the room (environment profile)
 5  Train the radar for a NEW room
 6  Find the ESP32 on the network
 7  Check the USB cable / driver (before flashing)
 8  Set up Telegram alerts
 9  Charts of the last session (for the report)
10  Check / repair the installation
```

Dashboard keys: `a` arm/disarm · `s` snapshot · `t` Telegram test · `c` recalibrate ·
`m` simulated walk (simulator) · `q` quit.

## The rules (knowledge base)

| Rule | IF | THEN |
|---|---|---|
| R1 INTRUDER | ARMED and motion for ≥ 3 s | **ALERT** "check the room now" (latched for 10 s, Telegram + photo) |
| R2 ROOM EMPTY | no motion and no still person for ≥ 5 min | INFO "switch off lights and AC" |
| R3 ACTIVITY | motion while DISARMED | OK "room in use" (occupancy log) |
| R4 SENSOR FAULT | no data from the board for ≥ 5 s | WARNING "check the sensor" |
| R5 LONG STILLNESS | signs of a still person for ≥ 10 min | WARNING "check on the person" (experimental) |

Every number is in `config.py`, with comments. `--demo` shortens R2/R5 to 30 s / 40 s.

## Room profiles (train for a new place)

```bash
python train_environment.py classroom          # guided: empty / still / walking, 2 min each
python wifi_radar.py --env classroom --demo     # use its model and tuned settings
python train_environment.py --list
```

Or menu options 5 and 4. Each room gets `environments/<room>/` with its recordings, its own
classifier (`model.pkl`), the tuned R5 presence threshold (and a board threshold if the empty
room shows false motion) in `profile.json`, and charts. `environments/home` was made from the
real recordings of 30 Nov (65 % vs 48 % for ESPectre alone). `ACTIVE_ENVIRONMENT` in
`config.py` makes a room the default. No board? `python train_environment.py practice --sim`
makes a SIMULATED room for the simulator.

## All commands

| Command | What it does |
|---|---|
| `python wifi_radar.py` | live board, normal timers |
| `python wifi_radar.py --demo` | live, short timers for the class demo |
| `python wifi_radar.py --sim --scenario still` | simulator: `demo`, `empty`, `walk`, `still`, `loss`, `intruder`, `classroom` |
| `python wifi_radar.py --env ROOM` / `--no-env` | use / ignore a trained room |
| `python wifi_radar.py --host 10.0.0.5` | use this board IP |
| `python wifi_radar.py --no-gui` | text-only mode |
| `python wifi_radar.py --record walking --duration 120 [--env ROOM]` | record labelled data |
| `python train_environment.py ROOM [--sim] [--train-only] [--from-folder DIR]` | train a room profile |
| `python train_classifier.py [--simulate]` | train the default classifier |
| `python record_all.py` | guided recording into `recordings/` |
| `python find_board.py` | find the board on the hotspot |
| `python check_usb.py` | USB cable / driver / permissions / browser check |
| `python fake_board.py` | a pretend ESPectre board on this laptop |
| `python plot_session.py` | charts of the newest session |
| `python telegram_setup.py` | one-time Telegram setup (private chat or team group) |
| `python setup_env.py [--check] [--retrain] [--quick]` | check / install / repair |
| `python -m pytest -q` | 36 unit tests, no hardware needed |

("python" = the project's Python: use `radar.bat` / `./radar.sh`, or activate `.venv` first:
`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Linux.)

## Telegram (optional)

1. Telegram → `@BotFather` → `/newbot` → copy the token.
2. Send "hi" to your bot (or add it to a group and send `/start@your_bot`).
3. `python telegram_setup.py` (menu 8): paste the token; it finds the chat, sends a test and saves
   both in a private file outside the project (`~/.config/wifi_radar/` or `%APPDATA%\wifi_radar\`).

Full guide: `documents/Telegram_Setup_Guide.pdf`.

## When something goes wrong

| Message / symptom | Fix |
|---|---|
| "Can't reach the ESP32" | board powered? same hotspot? hotspot **2.4 GHz**? menu 6 |
| "port 62587 is closed, so it isn't ESPectre" | wrong IP, or the board is still starting |
| "board is busy (HTTP 503)" | close the espectre.dev Monitor tab: the board allows only 2 viewers |
| `SENSOR FAULT` while the board is on | phone too far, or it blocks ping (FIRMWARE.md step 5) |
| MOTION all the time | busy room: train the room, raise `BOARD_THRESHOLD`, move the link to a doorway |
| no COM port (Windows) | menu 7: it names the missing driver (CH343 for our CH9102 board) |
| no USB port (Linux) | menu 7: charge-only cable, `brltty`, or `dialout` group |
| "Missing Python package" | start with the launcher, or run the setup |
| no window appears | run the setup: it checks Tk |
| classifier "could not be loaded" | `python setup_env.py --retrain` |

## Rebuilding the documents

`python docs_source/build_docs.py` (team report, guides, test sheets), `python report_source/build_report.py`,
`python shopping_list/build.py` (all need Chrome or Edge), `python docs_source/make_slides.py` (needs `python-pptx`).

## Credits

Sensing firmware: [ESPectre](https://github.com/francescopace/espectre) by Francesco Pace (GPLv3),
used unchanged through its public HTTP API. Everything in this folder (laptop app, DSS,
simulator, classifier, room profiles, setup tools, tests, documents) is this project's own work.
