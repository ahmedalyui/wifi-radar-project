# 5-minute demo script

**Setup before the class starts (10 min, out of sight):**

- Phone hotspot ON (2.4 GHz), laptop and board connected, laptop plugged into the projector.
- Board on a chair or shelf **3–5 m from the phone**, ideally with the sensing link across the
  **doorway / corridor**, not across the students (see C3 in `TEST_PLAN.md`).
- Close every espectre.dev tab. Start: menu option 2 (= `python wifi_radar.py --demo`, DISARMED).
- Telegram ON, phone sound ON. Check the dashboard shows **LIVE ESP32**.
- Open a second terminal at the project folder for Plan B.

| Time | Say | Do | The class sees |
|---|---|---|---|
| 0:00 | "There is **no camera** in this project. The only sensor is this ESP32 and the Wi-Fi signal from my phone." | Hold up the board, point at the phone | – |
| 0:30 | "Wi-Fi sends every packet on 52 small frequencies. When I move, the reflections in the room change, and the board measures that as a *motion score*." | Point at the graph | flat blue line under the orange threshold |
| 1:00 | "Watch the score when I walk between the phone and the board." | Walk through the link | score jumps, red MOTION band, **R3 ROOM IN USE** with its reasons |
| 1:45 | "It's a Decision Support System: every decision explains *why*." | Read the 'Why' box aloud | numbers: score 0.8 > threshold 0.5 for 2 s |
| 2:15 | "Now it's night: I arm the system." | Press `a`, then walk through again | after 3 s **INTRUDER** (red), risk ≥ 65, phone buzzes with a photo of the dashboard |
| 3:00 | "The risk is a Weighted Sum Model: armed 35 + intensity 20 + persistence 15..." | Point at the coloured risk bar | – |
| 3:30 | "What if somebody unplugs the sensor?" | Unplug the board | **SENSOR FAULT** within 5 s: the system knows when it is blind |
| 4:00 | "It works in the dark and through walls, and it stores no images, so it's private by design." | Plug the board back in, press `a` (disarm) | reconnects by itself |
| 4:30 | "Limits: a person sitting perfectly still looks like an empty room, just like a PIR sensor. The optional classifier and rule R5 try to fix that. The confusion matrix is in the report." | Show the confusion matrix slide | – |
| 5:00 | "Questions?" | – | – |

If the professor waits, show **ROOM EMPTY** (R2): nobody moves for 30 s, and the advice
"switch off lights and AC" appears.

## If the classroom is too busy (MOTION all the time)

1. "Could everyone freeze for 10 seconds?" Usually works and makes a nice moment.
2. Move the link into the corridor / doorway: "it sees me through the wall".
3. Raise the threshold: edit `BOARD_THRESHOLD = 0.7` in `config.py`, restart (20 s).

## Plan B (the board misbehaves)

| Problem | Switch to | Say |
|---|---|---|
| Board not found / hotspot trouble | menu option 1 = `python wifi_radar.py --sim --demo` (press `m` to walk, `a` to arm) | "This is the same software with the board's data simulated, which I used to develop it before the hardware arrived." |
| Want to show the real network path anyway | `python fake_board.py` + `python wifi_radar.py --host 127.0.0.1 --demo` | "A software copy of the board's API, used in my automated tests." |
| Everything fails | show `snapshots/` PNGs and the session charts in the report | "Here is a recorded session from my room." |

Always say clearly when data is simulated.

## Demo-day checklist

- [ ] Board + cable + spare cable + power bank / charger
- [ ] Phone charged, hotspot 2.4 GHz, mobile data ON (for Telegram)
- [ ] Laptop charged, menu open (`START_WINDOWS.bat` / `./start_linux.sh`), classroom room profile selected (menu 4)
- [ ] Telegram set up on this laptop (menu 8) and a test message received (`t` in the dashboard)
- [ ] Snapshots of a good real session saved (Plan B)
- [ ] `--demo` timers (30 s / 40 s), not the 5-minute ones
