# Firmware: put ESPectre on the ESP32 (no compiling, ~30 minutes)

ESPectre is flashed **from the browser**. Checked against the ESPectre docs on 30 Nov 2026
(release 3.2.x). Button names on espectre.dev may change slightly over time: look for the
same idea. After each step, compare with **"What you should see"**.

---

## Step 0: prepare the laptop (once, 10 min)

**Windows:** nothing to do here except the USB driver: plug the board in and run menu option 7
(`python check_usb.py`). If it says *no driver*, install the driver it links (our board's chip is a
**CH9102 → WCH CH343 driver**), then unplug and replug. Use **Chrome or Edge**. The port is called
`COM3` (or another number) instead of `/dev/ttyUSB0`. The rest of this page is the same.

**Linux (Ubuntu):**

```bash
sudo usermod -aG dialout $USER
```

Then **log out and log in again** (or reboot). Without this, Chrome can't open the USB port.
(`check_usb.py` found you are not in this group yet.)

If the board has a **CH340** USB chip (the shop or `check_usb.py` will tell you), also remove
`brltty`, a braille-display program that steals CH340 ports on Ubuntu:

```bash
sudo apt remove brltty
```

Use **Google Chrome** (already installed). Firefox can't flash, and the Snap version of
Chromium often can't see USB ports.

## Step 1: set the phone hotspot to 2.4 GHz

- **Android:** Settings → Network → Hotspot & tethering → Wi-Fi hotspot → **AP band: 2.4 GHz**.
- **iPhone:** Settings → Personal Hotspot → turn on **Maximize Compatibility** (this forces 2.4 GHz).
- Use a simple name and password (letters and digits), e.g. `RadarNet` / `radar12345`.

> What you should see: your laptop can join the hotspot. The ESP32 **cannot** see 5 GHz
> networks at all. This is the number-one beginner problem.

## Step 2: plug in the board and check the USB

Plug the ESP32 into the laptop with the **data** cable, then:

```bash
cd "$HOME/College/Dr. Fatma's Project Wifi Radar"
source .venv/bin/activate
python check_usb.py
```

> What you should see: `[OK] USB chip found: CP2102 ...` (or CH340), `[OK] Serial port(s): /dev/ttyUSB0`,
> and "All good". The red power LED on the board is on.
>
> If it says *No ESP32 USB chip found*: the cable is almost certainly **charge-only**. Use
> another cable (test it by moving a file to a phone).

## Step 3: flash ESPectre from Chrome

1. Open **https://espectre.dev/tools/flash/** in Chrome.
2. Choose the **Native** firmware and the **Release** channel. Native is the standalone firmware
   with the local HTTP API that this app uses.
3. Click **Connect USB device**. A small Chrome pop-up lists serial ports: choose the one called
   *CP2102 USB to UART Bridge Controller (ttyUSB0)* or *USB Serial (ttyUSB0)* → **Connect**.
4. The installer detects the chip ("ESP32"). On the first install, choose the option that
   **erases the whole flash**, and confirm.
5. Keep the page open. A progress bar runs for about 1–2 minutes, then the board restarts.

> What you should see: a progress percentage, then a success message and a Wi-Fi setup form.
>
> Stuck at "Connecting..." or "Failed to connect"? Put the board in download mode by hand: **hold BOOT**,
> press and release **EN** (reset), release **BOOT**, then click Connect again.

## Step 4: give it the hotspot name and password (Wi-Fi provisioning)

The installer shows a Wi-Fi form (Improv Serial). Pick your hotspot, type the password, and
click **Connect**.

> What you should see: "Connected" and a link to the device. On the phone's hotspot screen a new device
> appears (named like `espectre-…` or `espressif`). Write down its IP address if the phone shows it.

To redo this later (for example a new hotspot), **hold BOOT for 3 seconds**. The board
forgets its Wi-Fi and waits for provisioning again, so repeat steps 3–4 (you can skip the
erase).

## Step 5: check that it senses (ESPectre's own Monitor)

1. Make sure the laptop is on the **same hotspot**.
2. Open **https://espectre.dev/tools/monitor/** → connect to the device (auto-discovery, or type its IP).
   Allow local-network access if Chrome asks.
3. Place the board **3–8 m** from the phone. Keep the room still for ~10 s.
4. Walk between the phone and the board.

> What you should see: a live graph whose movement score jumps above the threshold line when you walk,
> and the state switching **IDLE → MOTION → IDLE**. Under *Diagnostics*, **occupancy should be
> ≥ 70 %** (better > 85 %) and RSSI better than about −70 dBm.

If **calibration never finishes** or occupancy stays low, some phones don't answer the
board's ping packets. Open *Motion settings → Advanced sensing settings* and change the
**Wi-Fi traffic source** to **DNS** or **Wi-Fi raw**, or click **Auto-tune** and apply its
recommendation.

## Step 6: connect WiFi Radar

**Close the Monitor tab first.** The board accepts only 2 live viewers. Then:

```bash
python find_board.py          # prints the board's IP (e.g. 192.168.43.57)
python wifi_radar.py --demo
```

> What you should see: "connected to 192.168.43.57 (high_accuracy)" in the terminal, and the dashboard
> graph moving. Walking → `R3 ROOM IN USE`. Press `a` and walk → `R1 INTRUDER`. Unplug the board → `R4 SENSOR FAULT`
> within 5 s.

The app switches the board to the **High Accuracy** detector when it starts
(`BOARD_DETECTOR` in `config.py`). That detector needs no calibration and gave 0 false
alarms per hour in ESPectre's published tests, which suits a noisy classroom. Set
`BOARD_DETECTOR = None` to leave the board as it is.

## Recovery

| Problem | Fix |
|---|---|
| Board joined the wrong network / new hotspot | hold BOOT 3 s, then provisioning again (step 4) |
| Strange behaviour after an update | re-flash with "erase" (step 3) |
| App says "board is busy (503)" | close espectre.dev Monitor tabs, wait 10 s |
| App says "port 62587 is closed" | wrong IP: `python find_board.py` |

## How the laptop talks to the board (for the viva)

ESPectre's **Direct HTTP API** listens on port **62587**, base path `/espectre/v1`
(ESPectre `docs/API.md`):

| Request | Used for |
|---|---|
| `GET /espectre/v1/sensing` | threshold, detector, ready / calibrating |
| `GET /espectre/v1/wifi` | band (warns if 5 GHz), channel, RSSI |
| `GET /espectre/v1/events` | live **Server-Sent Events** stream: `motion` event `{"state":"motion","score":0.82}` every 250 ms, heartbeat every 10 s |
| `PATCH /espectre/v1/sensing` | select the High Accuracy detector / a threshold |
| `POST /espectre/v1/sensing/calibrations` | recalibrate (key `c`) |

The board only answers known web origins, so the app sends
`Origin: https://test.espectre.dev`, the same as ESPectre's own command-line tool.
