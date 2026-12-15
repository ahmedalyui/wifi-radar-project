"""
config.py - every WiFi Radar setting in one place. Edit this file only.

Times are in SECONDS unless the name says otherwise.
After changing something, just restart:  python wifi_radar.py
"""
import os

from portable import secret_dir

# ---------------------------------------------------------------------------
# 1) WHERE IS THE ESP32?
#    The ESP32 runs the ESPectre firmware, which has a small web API on port 62587.
#    "auto"            -> search the hotspot network for the board (takes ~3 s)
#    "192.168.43.57"   -> use this IP address (faster; see FIRMWARE.md, step 6)
#    You can also override it once from the command line:  python wifi_radar.py --host 192.168.43.57
# ---------------------------------------------------------------------------
ESP32_HOST = "auto"
ESP32_PORT = 62587                     # fixed by ESPectre, don't change
# ESPectre only answers requests that say they come from a known "origin".
# This is the origin ESPectre's own command-line tool uses, and the firmware accepts it.
ESPECTRE_ORIGIN = "https://test.espectre.dev"
CONNECT_TIMEOUT_S = 3                  # how long to wait when connecting to the board
NO_DATA_RECONNECT_S = 15               # no event or heartbeat for this long -> reconnect

# ---------------------------------------------------------------------------
# 2) THE DETECTOR ON THE BOARD (ESPectre has two)
#    "high_accuracy" -> small neural network (MLP), needs NO calibration, fewest false alarms.
#                       Best for a classroom, where you can't get a perfectly still room.
#    "lightweight"   -> two statistical features; must calibrate on a STILL room (~10 s).
#    None            -> don't touch the board's setting.
#    BOARD_THRESHOLD: None = keep the board's own threshold, or a number 0..1 to force one
#    (higher = fewer false alarms but misses small movements).
# ---------------------------------------------------------------------------
BOARD_DETECTOR = "high_accuracy"
BOARD_THRESHOLD = None

# ---------------------------------------------------------------------------
# 3) DECISION RULES (the knowledge base of the Decision Support System)
#    R1 INTRUDER       ARMED + motion for >= INTRUDER_AFTER_S          -> ALERT
#    R2 ROOM EMPTY     no motion for >= EMPTY_AFTER_S                  -> INFO  (save energy)
#    R3 ACTIVITY       motion while DISARMED                           -> OK    (room in use)
#    R4 SENSOR FAULT   no data from the ESP32 for >= SENSOR_TIMEOUT_S  -> WARNING
#    R5 LONG STILLNESS signs of a still person for >= STILL_AFTER_S   -> WARNING (experimental)
# ---------------------------------------------------------------------------
INTRUDER_AFTER_S = 3        # N: seconds of motion while ARMED before the INTRUDER alert
EMPTY_AFTER_S = 5 * 60      # M: 5 minutes of no motion -> "room empty, switch off lights/AC"
SENSOR_TIMEOUT_S = 5        # K: no data this long -> "check the sensor"
STILL_AFTER_S = 10 * 60     # L: still person this long -> "check on the person" (R5)
GRACE_PERIOD_S = 2.0        # a gap shorter than this does NOT reset a timer (one noisy reading)
ALERT_COOLDOWN_S = 60       # don't repeat the same alert more often than this
ALERT_HOLD_S = 10           # the INTRUDER alarm stays on this long after the movement stops
NOTIFY_LEVEL = "WARNING"    # send Telegram messages for WARNING and ALERT
START_ARMED = False         # press "a" in the dashboard to arm / disarm

# Short timers for the live demo, so the professor doesn't wait 5 minutes.
# They replace the values above when you start with:  python wifi_radar.py --demo
DEMO_TIMERS = {"EMPTY_AFTER_S": 30, "STILL_AFTER_S": 40}

# R5 needs to tell a STILL person from an EMPTY room. ESPectre only says motion / idle,
# so we use a simple clue: a person sitting still (breathing, small shifts) usually keeps
# the motion score a little above the empty-room level, but below the threshold.
#   presence clue = average score over PRESENCE_WINDOW_S >= PRESENCE_MIN_RATIO x threshold
# If you trained the optional classifier (train_classifier.py), its "still" answer is used too.
# This is EXPERIMENTAL: tune PRESENCE_MIN_RATIO with your own recordings (see TEST_PLAN.md).
ENABLE_STILLNESS_RULE = True
PRESENCE_WINDOW_S = 10
PRESENCE_MIN_RATIO = 0.05   # tuned on real recordings (30 Nov): the High Accuracy score is ~0 in an
                            # empty room; a still person gives a 10 s average >= 0.025 in 83% of windows
PRESENCE_CONFIRM_S = 5      # the clue must last this long to count (one odd reading doesn't)

# ---------------------------------------------------------------------------
# 4) RISK SCORE (Weighted Sum Model, a multi-criteria decision method)
#    risk = sum( weight x criterion ),  every criterion is first scaled to 0..1.
#    The weights must add up to 100, so the risk is 0..100.
# ---------------------------------------------------------------------------
RISK_WEIGHTS = {
    "armed": 35,        # 1 if the system is ARMED (nobody should be here)
    "intensity": 20,    # how strong the movement is: score / (2 x threshold)
    "persistence": 15,  # how long the movement lasts: seconds / INTRUDER_AFTER_S (max 1)
    "night": 10,        # 1 between NIGHT_HOURS (fewer people around)
    "blind": 20,        # 1 if the sensor is not sending data (we can't see anything)
}
NIGHT_HOURS = (22, 6)        # from 22:00 to 06:00
RISK_MEDIUM_FROM = 40        # 0-39 LOW, 40-64 MEDIUM, 65-100 HIGH
RISK_HIGH_FROM = 65

# ---------------------------------------------------------------------------
# 5) TELEGRAM ALERTS (optional)
#    a) In Telegram talk to @BotFather -> /newbot -> copy the token
#    b) Send "hi" to your new bot, then run once:  python telegram_setup.py
#       It saves the token + chat id in a private file OUTSIDE this folder
#       (Linux: ~/.config/wifi_radar/telegram.env   Windows: %APPDATA%\wifi_radar\telegram.env),
#       so the token never ends up in your report, slides or zip file.
#    c) Set TELEGRAM_ENABLED = True and press "t" in the dashboard to test.
#    (Advanced: environment variables WIFI_RADAR_TELEGRAM_TOKEN / _CHAT_ID override the file.)
# ---------------------------------------------------------------------------
TELEGRAM_ENABLED = True


def _telegram_secret(name):
    """Environment variable first, then the private file written by telegram_setup.py."""
    if os.environ.get(name):
        return os.environ[name]
    path = os.path.join(secret_dir(), "telegram.env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            key, _, value = line.strip().partition("=")
            if key == name:
                return value
    return ""


TELEGRAM_TOKEN = _telegram_secret("WIFI_RADAR_TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = _telegram_secret("WIFI_RADAR_TELEGRAM_CHAT_ID")
TELEGRAM_SNAPSHOT_ON_ALERT = True   # attach a picture of the dashboard to ALERT messages

# ---------------------------------------------------------------------------
# 6) SIMULATOR (python wifi_radar.py --sim) - works without any hardware
# ---------------------------------------------------------------------------
SIM_THRESHOLD = 0.50        # the threshold the fake board reports
SIM_SEED = None             # a number = the same "random" data every run (good for tests)

# ---------------------------------------------------------------------------
# 7) OPTIONAL CLASSIFIER (pattern recognition extra: empty / still / walking)
#    Train it with:  python train_classifier.py   (see README, "Optional extra")
#    If the file below exists, the dashboard shows its answer and R5 uses it.
# ---------------------------------------------------------------------------
USE_CLASSIFIER = True
CLASSIFIER_FILE = "models/activity_classifier.pkl"                 # trained on YOUR recordings
SIM_CLASSIFIER_FILE = "models/activity_classifier_simulated.pkl"   # trained with --simulate (used only with --sim)
CLASSIFIER_WINDOW_S = 3     # the classifier looks at the last 3 s of motion scores

# ---------------------------------------------------------------------------
# 7b) ENVIRONMENTS (train the radar for a NEW room: classroom, lab, corridor, ...)
#    Every room reflects Wi-Fi differently, so a model trained at home is weaker in class.
#       python train_environment.py classroom        guided: record + train + tune (~8 min)
#       python wifi_radar.py --env classroom          use that room's model and tuned settings
#    ACTIVE_ENVIRONMENT: None = the default model above, or a name to always use that room.
# ---------------------------------------------------------------------------
ACTIVE_ENVIRONMENT = None
ENVIRONMENTS_FOLDER = "environments"

# ---------------------------------------------------------------------------
# 8) DASHBOARD AND FILES
# ---------------------------------------------------------------------------
GRAPH_SECONDS = 60          # how much history the live graph shows
REFRESH_MS = 250            # dashboard refresh (ESPectre sends ~4 readings per second)
LOG_FOLDER = "logs"         # one CSV per session (+ an events CSV)
SNAPSHOT_FOLDER = "snapshots"
RECORDINGS_FOLDER = "recordings"
CHARTS_FOLDER = "charts"
