# Project brief: "WiFi Radar", detecting people with WiFi signals only (no camera)

> **For Claude Code:** this file is the full brief for a new project. Read all of it, then do **Step 0** (ask me the open questions) before writing any code. Build the project in this folder by following the phases in order. After each phase, tell me what to test and what "done" looks like.

---

## 1. Who I am (adapt everything to this)
- A college student and a **beginner** in both Python and Arduino/ESP32. Give me copy-paste commands, plain-English explanations, and one step at a time.
- **Ubuntu** laptop (Dell Precision 5560 with an NVIDIA T1200 4 GB graphics card). Give Windows notes only where they differ.
- Lives in **Egypt**: parts are bought from local shops (e.g. Makers Electronics, Future Electronics Egypt). Give prices in **EGP**.
- **No soldering**: plug-in parts only (USB boards with pre-soldered pins).
- Wants reports and code comments in **English**.
- Wants **minimal effort, low cost, but impressive** to the professor. Reusing open-source projects is fine as long as I understand them well enough to answer questions about them.
- I work **alone**, even though the team is 5 people on paper.

## 2. The assignment
- Professor: Dr. Fatma. The brief is deliberately vague: *"use a WiFi module to detect some object somewhere."*
- The courses being graded: **Decision Support Systems (DSS)** and **Artificial Vision & Pattern Recognition**.
- Graded by a **live demo in class** (it must work reliably, probably over my phone's hotspot), plus a short report and slides.
- I already built a separate camera project ("SmartEye": ESP32-CAM + YOLO + a rule-based DSS + Telegram alerts). **This project is different: it must not use a camera.** WiFi itself is the sensor.

## 3. The idea
Every WiFi packet is sent on many small frequencies at once (OFDM subcarriers). The receiving ESP32 measures how each one arrived: its **Channel State Information (CSI)**. When a person moves, the radio reflections in the room change and the CSI fluctuates. Software that recognises this pattern becomes a **camera-free motion and presence sensor** (standardised since 2025 as **IEEE 802.11bf, WLAN Sensing**).

On top of the sensing, a **Decision Support System** turns "motion / no motion" into recommended actions with explanations (e.g. "Room empty for 5 min: switch off lights and AC", "Motion while ARMED: possible intruder").

**Selling points for the professor:** it works in the dark, protects privacy (no images at all), and can sense through a wall.

## 4. Suggested approach (verify it first)
- **Sensing firmware:** reuse **ESPectre**, an open-source, GPLv3 WiFi-CSI motion detector for ESP32: https://github.com/francescopace/espectre
  - Last time I checked (Nov 2026, release 3.2.1), it runs on a plain ESP32 DevKit and also on C3, C5, C6, S2 and S3 boards. It flashes from the browser at `espectre.dev/tools/flash` with no compiling, and has a live web Monitor at `espectre.dev/tools/monitor`. It offers two detectors: statistical features with logistic fusion, or a tiny MLP neural network. It can publish its state over MQTT or a local HTTP API.
  - **Claude: check all of this against the current ESPectre README and docs before relying on it**, especially *how another program can read the motion state and score* (MQTT topic? HTTP endpoint? serial? ESPHome/Home Assistant only?). Tell me what you found.
- **Laptop app (Python), which is my own work and what I defend in the viva:**
  1. reads the live motion state and score from the ESP32
  2. runs a **rule-based DSS** (see section 6)
  3. shows a live **dashboard** (motion score graph + threshold + current decision + reasons)
  4. sends **Telegram** alerts (optional, off by default)
  5. **logs** everything to CSV and makes charts for the report
- **Pattern-recognition part (for the vision/PR course).** Pick the simplest option that works, and explain why:
  - **Option A (minimum):** explain and tune ESPectre's own detector (features, threshold, the MLP), and show a confusion matrix from my own test recordings (empty room / person walking / person still).
  - **Option B (stronger, only if raw CSI can be streamed to the laptop, e.g. ESPectre's raw mode or Espressif's `esp-csi` tools):** record labelled CSI on the laptop, extract simple features (variance, moving std, per-subcarrier turbulence), train a small classifier with scikit-learn (e.g. random forest or logistic regression) for **empty / still person / walking**, and compare it with ESPectre's detector.
  - Ask me which option I want once you know what is feasible and how long each takes.

## 5. Hardware (keep it cheap and simple)
| Item | Notes | ≈ EGP |
|---|---|---|
| ESP32 DevKit, 30-pin, CP2102 USB chip (or another ESPectre-supported board) | Separate from my ESP32-CAM | ≈ 280 |
| USB **data** cable for it | Check micro-USB vs USB-C on the board | ≈ 50 |
| (Optional) a second ESP32 | Only if the chosen method needs a dedicated transmitter instead of the phone hotspot | ≈ 280 |
| (Optional) power bank | To place the board away from the laptop | ≈ 150 |

The phone hotspot (2.4 GHz) is the WiFi source. Confirm that the chosen setup works with a phone hotspot, or tell me what to use instead.

## 6. Decision Support System (required: it's half the grade)
Copy the style of my SmartEye project. A **rule-based DSS** with:
- **Knowledge base:** IF–THEN rules, for example:
  - **R1 INTRUDER:** system ARMED + motion for ≥ N s → ALERT
  - **R2 ROOM EMPTY:** no motion for ≥ M min → INFO "turn off lights/AC" (energy saving)
  - **R3 ACTIVITY:** motion while DISARMED → OK "room in use" (occupancy log)
  - **R4 SENSOR FAULT:** no data from the ESP32 for ≥ K s → WARNING "check the sensor"
  - **R5 LONG STILLNESS (optional):** presence detected but no movement for a long time → WARNING (e.g. elderly-care "check on the person"), if the sensing can tell "still person" from "empty"
- **Inference engine:** evaluate the rules continuously, with **persistence timers**, a **grace period** (so one noisy reading doesn't reset a timer) and an alert **cool-down**.
- **Explanation facility:** every decision shows *why* (e.g. "motion score 0.82 > threshold 0.35 for 4 s while ARMED").
- **Risk score:** a **Weighted Sum Model** (multi-criteria decision analysis) with weights in a config file.
- **All thresholds in one `config.py`**, with comments a beginner can follow.
- **Unit tests** for the rules that run with no hardware (simulated inputs).

## 7. Must-haves
- **Simulator mode:** the whole laptop app must run **without the ESP32** (fake motion data: an empty room, a walk-past, a person sitting still, sensor loss). I want to build and test the software before the board arrives.
- One-command run, e.g. `python wifi_radar.py` (real board) and `python wifi_radar.py --sim` (simulator).
- A Python virtual environment in `.venv` and a `requirements.txt`. The folder path may contain an apostrophe, so quote paths in every command.
- Clear error messages for the usual beginner problems: the board not on the hotspot, a 5 GHz hotspot, a USB permission problem (`dialout` group, `brltty`), a charge-only cable.
- Keyboard keys in the dashboard: `a` arm/disarm, `s` snapshot of the dashboard, `t` Telegram test, `q` quit.

## 8. Deliverables (in this folder)
1. `README.md`: quick start
2. `PLAN.md`: a step-by-step checklist with a "done when" for each step and time estimates (about 1 hour a day)
3. The laptop app + `config.py` + tests + simulator + `plot_session.py`
4. Firmware notes: exact flashing steps, with screenshot descriptions of what I should see
5. `TEST_PLAN.md`: test cases with steps, expected results and Pass/Fail boxes, both at home and in the real classroom (range, through-a-wall, a room full of fidgeting people, calibration, sensor loss)
6. A **report PDF** in the same spirit as my SmartEye report: how CSI sensing works, architecture diagram, the algorithm, the DSS (rules, risk score, explanations), results (charts and the confusion matrix from my own recordings), limitations, future work, **viva Q&A**, glossary and sources. Mark simulated data clearly as simulated.
7. A 5-minute **demo script**, plus a plan B if the radar misbehaves in class
8. A shopping list with prices in EGP

## 9. Known risks (plan for them)
- **Classrooms are full of moving people**, so the radar may say MOTION all the time. Plan the demo around it: corridor or behind-a-wall placement, ask the class to freeze for 10 s, recalibrate on site.
- **A person sitting perfectly still** may read as "no motion", like a PIR sensor. Be honest about this in the report.
- Calibration needs a still room for a few seconds. Distance between phone and board matters (start at 3–8 m).
- The ESP32 only works on **2.4 GHz** WiFi. College WiFi may need a login, so use the phone hotspot.

## Step 0: ask me these first, then summarise the plan before coding
1. What's the **deadline** and the demo date? (My last estimate was early to mid December 2026.)
2. Do I **already own** an ESP32 DevKit, or must I buy one? Which USB plug does it have?
3. Is this for the same courses (DSS + Vision/Pattern Recognition) and the same professor, and is it graded separately from SmartEye?
4. Pattern-recognition **Option A or B** (section 4), once you've checked what ESPectre allows?
5. Do I want Telegram alerts? (Optional. I'd use a **new** bot token stored in an environment variable, never written in the code.)

Keep the scope small. A **reliable** live demo matters more than extra features. Don't add a camera, YOLO or sensor fusion with SmartEye. That's a different project.
