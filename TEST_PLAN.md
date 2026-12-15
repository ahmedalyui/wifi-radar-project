# Test plan

**Printable version of the tests still to do (with the new Windows, room-profile and Telegram tests): `documents/Remaining_Tests.pdf`.**

Fill in the **Result** column and tick Pass or Fail. "Done" means every test in a section passes
(or has a written workaround). Use `--demo` timers unless the test says otherwise.

## A. Software (no hardware)

| # | Test | Steps | Expected | Result | Pass / Fail |
|---|---|---|---|---|---|
| S1 | Unit tests | `python -m pytest -q` | `36 passed` | | ☐ / ☐ |
| S2 | Demo story | `python wifi_radar.py --sim --demo` and watch 4 min | R3 → R5 → R2 → (armed) R1 → R4 → R2, with reasons | | ☐ / ☐ |
| S3 | Keys | in S2 press `a`, `m`, `s`, `t`, `c`, `q` | arm toggles, fake walk, PNG saved, Telegram message (or "OFF"), calibrating, window closes | | ☐ / ☐ |
| S4 | Network path | `python fake_board.py` + `python wifi_radar.py --host 127.0.0.1 --demo` | LIVE ESP32 · 127.0.0.1, graph moves | | ☐ / ☐ |
| S5 | Reconnect | in S4, stop `fake_board.py` (Ctrl+C) for 20 s, then start it again | R4 SENSOR FAULT, "Can't reach...", then back to normal by itself | | ☐ / ☐ |
| S6 | Charts | `python plot_session.py` | 2 PNGs in `charts/`, stamped SIMULATED DATA | | ☐ / ☐ |

## B. At home with the board

| # | Test | Steps | Expected | Result | Pass / Fail |
|---|---|---|---|---|---|
| H1 | USB | `python check_usb.py` with the board plugged in | all `[OK]` | | ☐ / ☐ |
| H2 | Flash | `FIRMWARE.md` steps 3–4 | board appears on the hotspot | | ☐ / ☐ |
| H3 | Monitor | `FIRMWARE.md` step 5 | MOTION when walking, occupancy ≥ 70 % (write it down) | occupancy: ___ % | ☐ / ☐ |
| H4 | Find board | `python find_board.py` | prints the IP | IP: ___ | ☐ / ☐ |
| H5 | Live app | `python wifi_radar.py --demo` | "connected (high_accuracy)", graph moves | | ☐ / ☐ |
| H6 | Activity | walk through the room | R3 ROOM IN USE within ~2 s | delay: ___ s | ☐ / ☐ |
| H7 | Intruder | `a`, leave, come back in walking | R1 INTRUDER, risk ≥ 65, Telegram (if on) | | ☐ / ☐ |
| H8 | Empty room (false alarms) | leave the room 5 min (normal timers: `python wifi_radar.py`) | no R1 while armed; R2 after 5 min | false motions: ___ | ☐ / ☐ |
| H9 | Range 3 m | board 3 m from the phone, walk across the line | MOTION every time (5 tries) | ___ / 5 | ☐ / ☐ |
| H10 | Range 5 m and 8 m | same as H9 | write the detection rate | 5 m: ___/5 8 m: ___/5 | ☐ / ☐ |
| H11 | Through a wall | phone + board in the next room / corridor, walk on your side | detected? (write it down) | ___ / 5 | ☐ / ☐ |
| H12 | Still person (honesty test) | sit still 2 min near the line | likely IDLE (like a PIR). Note the "avg score" vs empty room → tune `PRESENCE_MIN_RATIO` | empty avg ___ still avg ___ | ☐ / ☐ |
| H13 | Sensor loss | unplug the board's power | R4 SENSOR FAULT within 5–6 s; reconnects by itself after replugging (~10 s) | | ☐ / ☐ |
| H14 | Telegram | `t`, then an intruder | test message + ALERT with dashboard photo | | ☐ / ☐ |
| H15 | Recalibrate | set `BOARD_DETECTOR = "lightweight"`, keep still, press `c` | "calibration started", data resumes after ~10 s | | ☐ / ☐ |
| H16 | Classifier | record 3 × 2 min, `python train_classifier.py` | confusion matrix from real data; write the accuracy | acc: ___ % | ☐ / ☐ |

## C. In the classroom (before demo day if possible)

| # | Test | Steps | Expected | Result | Pass / Fail |
|---|---|---|---|---|---|
| C1 | Hotspot in class | phone hotspot 2.4 GHz, laptop + board join | both connected, app LIVE | | ☐ / ☐ |
| C2 | Busy-room baseline | board + phone across the room during a normal lecture break, 2 min | probably MOTION most of the time: write the % | motion: ___ % | ☐ / ☐ |
| C3 | Corridor / behind-the-wall link | phone + board in the corridor (or behind the wall), class inside | idle unless someone walks in the corridor | | ☐ / ☐ |
| C4 | "Freeze 10 seconds" | ask the class to freeze, then one person walks | IDLE during freeze, MOTION for the walker | | ☐ / ☐ |
| C5 | Threshold tuning | if C3 still has false motion, raise `BOARD_THRESHOLD` (e.g. 0.6, 0.7) | false motion gone, walker still detected | best value: ___ | ☐ / ☐ |
| C6 | Full rehearsal | `DEMO_SCRIPT.md`, timed | ≤ 5 min | ___ min | ☐ / ☐ |
| C7 | Plan B | switch to `python wifi_radar.py --sim --demo` in < 20 s | simulator running | | ☐ / ☐ |

Write down here what you change in `config.py` after testing (so the report can mention it):

- …
