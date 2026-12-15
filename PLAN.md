# Plan: from today (Mon 30 Nov 2026) to the demo (after 15 Dec)

About **1 hour a day**. The software is already written and tested, so most steps are
"plug in, check, record". Tick each box when its **Done when** is true.

| ✓ | Day | Step | Time | Done when |
|---|---|---|---|---|
| ☐ | Mon 30 Nov | **Order the parts** (`WiFi_Radar_Shopping_List.pdf`): ESP32 30-pin + matching data cable from Future Electronics Egypt (≈ 370 EGP) | 15 min | order confirmed |
| ☐ | Mon 30 Nov | Run the simulator: `python wifi_radar.py --sim --demo`, try keys `a`, `m`, `s` | 30 min | you've seen R1–R5 fire in the window |
| ☐ | Tue 1 Dec | Laptop prep: `sudo usermod -aG dialout $USER`, log out/in; `python -m pytest -q` | 20 min | `check_usb.py` complains only "no board"; 29 tests pass |
| ☐ | Tue 1 Dec | Rehearse the network path: `python fake_board.py` + `python wifi_radar.py --host 127.0.0.1 --demo` | 20 min | dashboard says LIVE ESP32 · 127.0.0.1 and reacts |
| ☐ | Wed 2 Dec | Read report chapters 1–5 (how CSI works, architecture, DSS) | 1 h | you can explain the architecture figure aloud |
| ☐ | Wed 2 Dec | (Optional) Telegram bot (README → Telegram) | 20 min | `t` key gives a message on your phone |
| ☐ | parts arrive (~Thu 3 Dec) | `check_usb.py` with the board → flash ESPectre → Wi-Fi provisioning (`FIRMWARE.md` steps 2–4) | 1 h | phone hotspot lists the board |
| ☐ | same day | ESPectre Monitor check (`FIRMWARE.md` step 5) | 20 min | walking = MOTION, occupancy ≥ 70 % |
| ☐ | Fri 4 Dec | Connect the app: `python find_board.py`, `python wifi_radar.py --demo` | 1 h | walking = R3, armed walking = R1, unplug = R4 |
| ☐ | Sat 5 Dec | Placement + tuning at home (`TEST_PLAN.md` H8–H11) | 1 h | no false alarm in a 5-min empty room; walk detected at 5 m |
| ☐ | Sun 6 Dec | Record real data: 2 min each of empty / still / walking (2 positions if possible) → `python train_classifier.py` | 1 h | `charts/classifier/confusion_matrix.png` from **real** data |
| ☐ | Mon 7 Dec | A 10-minute real session following the demo story → `python plot_session.py` → copy the charts into `report_source/figures/` → `python report_source/build_report.py` | 1 h | the report shows real charts next to the simulated ones |
| ☐ | Tue 8 Dec | Remaining home tests: still person, through a wall, Telegram (H12–H16) | 1 h | home section of `TEST_PLAN.md` filled in |
| ☐ | Wed 9 Dec | **Classroom test** if you can get in (C1–C6) | 1 h | you know where to put phone + board, and which threshold |
| ☐ | Thu 10 Dec | Slides (8–10): reuse the report figures and dashboard snapshots | 1.5 h | slides done |
| ☐ | Fri 11–Sat 12 Dec | Rehearse `DEMO_SCRIPT.md` 3 times, including Plan B | 2 × 45 min | 5 minutes, no surprises |
| ☐ | Sun 13–Tue 15 Dec | **Buffer** (late delivery, broken board → order the backup board) | – | – |
| ☐ | Demo day | Checklist in `DEMO_SCRIPT.md` | – | – |

**If the board arrives late:** everything except the real recordings can be shown with
`--sim` or `fake_board.py`. The report marks simulated data clearly. Say so honestly.

**If the board is dead on arrival:** order the backup board (ESP32-S3, 490 EGP, same shop).
Nothing in the software changes.
