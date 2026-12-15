"""
espectre_client.py - talks to the ESP32 running the ESPectre firmware, over Wi-Fi.

ESPectre has a small local web API ("Direct HTTP", port 62587, path /espectre/v1):
    GET  /espectre/v1/sensing             -> threshold, detector, ready, calibrating
    GET  /espectre/v1/wifi                -> band (2g/5g), channel, signal strength
    GET  /espectre/v1/events              -> a live stream (Server-Sent Events). The board
                                             sends a "motion" event ~4 times a second:
                                             {"timestamp_ms": 42000, "state": "motion", "score": 0.82}
    PATCH /espectre/v1/sensing            -> change detector / threshold
    POST /espectre/v1/sensing/calibrations -> recalibrate
(Source: ESPectre docs/API.md, checked 30 Nov 2026.)

EspectreSource runs the stream in a background thread and hands new readings to
the app, so a slow network never freezes the dashboard. If the connection
drops, it explains the likely cause in plain English and keeps retrying.
"""

import json
import queue
import threading
import time

import requests

from decision_engine import Reading

API = "/espectre/v1"


# ------------------------------------------------------------------ SSE parsing
def parse_sse(lines):
    """Turn the lines of a Server-Sent Events stream into (event_name, data_dict).

    The format is simple text:
        event: motion
        data: {"timestamp_ms":42000,"state":"idle","score":0.0123}
        <empty line = end of one event>
    Lines starting with ':' are comments (ESPectre sends ': heartbeat' every 10 s);
    we report them as ("heartbeat", {}) so the app knows the board is alive.
    """
    event, data = "message", []
    for raw in lines:
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
        line = line.rstrip("\r")
        if line == "":
            if data:
                text = "\n".join(data)
                try:
                    payload = json.loads(text)
                except ValueError:
                    payload = {"text": text}
                yield event, payload
            event, data = "message", []
        elif line.startswith(":"):
            yield "heartbeat", {}
        elif line.startswith("event:"):
            event = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())


# --------------------------------------------------------------- friendly errors
def explain_error(exc, host, port):
    """Plain-English explanation of the usual beginner problems."""
    text = str(exc)
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        code = exc.response.status_code
        if code == 403:
            return ("The board refused the request (HTTP 403, 'origin'). Set ESPECTRE_ORIGIN in "
                    "config.py to 'https://test.espectre.dev' (the origin ESPectre accepts).")
        if code in (429, 503):
            return ("The board is busy (HTTP %d). It accepts only 2 live viewers: close the "
                    "espectre.dev Monitor tab or other copies of this app, then wait 10 s." % code)
        if code == 409:
            return ("The board is busy with another job (HTTP 409): raw CSI collection, "
                    "calibration or an update. Wait a minute or restart the board.")
        if code == 404:
            return ("The board answered but doesn't know this request (HTTP 404). Is it running "
                    "ESPectre 3.x 'Native' firmware? Re-flash it (FIRMWARE.md).")
        return f"The board answered with HTTP error {code}."
    if isinstance(exc, requests.ConnectTimeout) or "timed out" in text.lower():
        return (f"Can't reach the ESP32 at {host}. Check that: (1) the board is powered (red LED on), "
                "(2) it joined the SAME phone hotspot as this laptop, (3) the hotspot is 2.4 GHz "
                "(the ESP32 cannot see 5 GHz; on Android: Hotspot > AP band > 2.4 GHz; on iPhone: "
                "turn on 'Maximize Compatibility'), (4) the IP is right: run  python find_board.py")
    if "refused" in text.lower():
        return (f"Something answered at {host}, but port {port} is closed, so it isn't ESPectre. "
                "Wrong IP (maybe another phone/laptop)? Run  python find_board.py  to find the board. "
                "If the board was just plugged in, wait ~10 s for it to start.")
    if "no route" in text.lower() or "unreachable" in text.lower() or "name or service" in text.lower():
        return (f"This laptop has no route to {host}. Is the laptop connected to the phone hotspot "
                "(not college Wi-Fi or Ethernet)? Then run  python find_board.py")
    if isinstance(exc, (requests.ReadTimeout, requests.exceptions.ChunkedEncodingError)):
        return ("The board stopped sending data (no heartbeat). It may have lost power or Wi-Fi, "
                "or moved too far from the phone. Retrying...")
    return f"Connection problem with the board at {host}: {text[:160]}"


# ------------------------------------------------------------------- the client
class EspectreClient:
    """Thin wrapper around ESPectre's Direct HTTP API."""

    def __init__(self, host, port=62587, origin="https://test.espectre.dev", timeout=3.0):
        self.host, self.port, self.timeout = host, port, timeout
        self.base = f"http://{host}:{port}{API}"
        self.session = requests.Session()
        self.session.headers.update({"Origin": origin, "Accept": "application/json"})

    def get(self, resource):
        r = self.session.get(f"{self.base}/{resource}", timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def update_sensing(self, **fields):
        r = self.session.patch(f"{self.base}/sensing", json=fields, timeout=self.timeout)
        r.raise_for_status()
        return r.json()

    def recalibrate(self):
        r = self.session.post(f"{self.base}/sensing/calibrations", json={}, timeout=self.timeout)
        if r.status_code == 409:
            return {"accepted": False, "message": "already calibrating"}
        r.raise_for_status()
        return r.json()

    def events(self, read_timeout=15.0):
        """Yield (event, data) from the live stream until it breaks."""
        headers = {"Accept": "text/event-stream"}
        with self.session.get(f"{self.base}/events", headers=headers, stream=True,
                              timeout=(self.timeout, read_timeout)) as r:
            r.raise_for_status()
            # chunk_size=1: hand over each line as soon as it arrives. (chunk_size=None
            # would wait for the whole body when the board doesn't use chunked encoding.)
            # The stream is tiny (~300 bytes/s), so reading byte by byte costs nothing.
            yield from parse_sse(r.iter_lines(chunk_size=1, decode_unicode=False))


# ------------------------------------------------------------------- the source
class EspectreSource:
    """Background thread that keeps a live connection to the board.

    The app calls poll(now) every 250 ms to collect the new readings, and
    status(now) to show the connection state.
    """

    label = "LIVE ESP32"

    def __init__(self, host, port=62587, origin="https://test.espectre.dev", timeout=3.0,
                 read_timeout=15.0, detector=None, threshold=None, log=print):
        self.client = EspectreClient(host, port, origin, timeout)
        self.host, self.port = host, port
        self.read_timeout = read_timeout
        self.want_detector, self.want_threshold = detector, threshold
        self.log = log
        self.readings = queue.Queue()
        self.threshold = 0.5
        self.detector = "?"
        self.calibrating = False
        self.ready = False
        self.connected = False
        self.message = "connecting..."
        self.last_event_t = None
        self.wifi = {}
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="espectre", daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()

    # -- called from the app ------------------------------------------------
    def poll(self, now=None):
        out = []
        while True:
            try:
                out.append(self.readings.get_nowait())
            except queue.Empty:
                return out

    def take_controls(self, now):
        return []

    def recalibrate(self, now=None):
        try:
            if self.detector == "high_accuracy":
                return "High Accuracy detector needs no calibration (threshold is trained)."
            res = self.client.recalibrate()
            return res.get("message", "calibration started: keep the room still ~10 s")
        except requests.RequestException as e:
            return explain_error(e, self.host, self.port)

    def status(self, now=None):
        if not self.connected:
            sensor = "disconnected"
        elif self.calibrating or not self.ready:
            sensor = "calibrating"
        else:
            sensor = "ok"
        return {"connected": self.connected, "sensor_status": sensor, "host": self.host,
                "detector": self.detector, "message": self.message, "wifi": self.wifi}

    # -- background thread -------------------------------------------------
    def _apply_sensing(self, s):
        self.threshold = float(s.get("threshold", self.threshold))
        self.detector = s.get("detector", self.detector)
        self.calibrating = bool(s.get("calibrating", False))
        self.ready = bool(s.get("ready", True))

    def _setup(self):
        """Read the board's settings once per connection (and apply ours)."""
        wifi = self.client.get("wifi")
        self.wifi = {k: wifi.get(k) for k in ("ssid", "band", "channel", "rssi_dbm")}
        if wifi.get("band") == "5g":
            self.log("WARNING: the board is on 5 GHz. ESPectre senses best on 2.4 GHz Wi-Fi 4; "
                     "set your hotspot to 2.4 GHz.")
        rssi = wifi.get("rssi_dbm")
        if isinstance(rssi, (int, float)) and rssi < -80:
            self.log(f"WARNING: weak signal ({rssi} dBm). Move the board closer to the phone (3-8 m).")
        sensing = self.client.get("sensing")
        changes = {}
        if self.want_detector and sensing.get("detector") != self.want_detector:
            changes["detector"] = self.want_detector
        if self.want_threshold is not None and abs(sensing.get("threshold", -1) - self.want_threshold) > 1e-6:
            changes["threshold"] = float(self.want_threshold)
        if changes:
            try:
                self.client.update_sensing(**changes)
                self.log(f"board settings changed: {changes}")
                sensing = self.client.get("sensing")
            except requests.RequestException as e:
                self.log("could not change the board settings: " + explain_error(e, self.host, self.port))
        self._apply_sensing(sensing)

    def _run(self):
        backoff = 1.0
        while not self._stop.is_set():
            try:
                self._setup()
                self.connected = True
                self.message = f"connected to {self.host} ({self.detector})"
                self.log(self.message)
                backoff = 1.0
                for event, data in self.client.events(read_timeout=self.read_timeout):
                    if self._stop.is_set():
                        return
                    now = time.time()
                    self.last_event_t = now
                    if event == "motion":
                        self.ready = True
                        self.readings.put(Reading(t=now, state=data.get("state", "idle"),
                                                  score=float(data.get("score", 0.0)),
                                                  threshold=self.threshold))
                    elif event == "sensing":
                        self._apply_sensing(data)
                    elif event == "wifi":
                        self.wifi.update({k: data.get(k) for k in ("band", "channel", "rssi_dbm") if k in data})
                    elif event == "fault":
                        self.log("board reports a fault: " + str(data.get("message", data)))
                    elif event == "health" and data.get("status") == "offline":
                        self.message = "board says it is offline"
                self.message = "the board closed the stream; reconnecting"
            except requests.RequestException as e:
                self.message = explain_error(e, self.host, self.port)
            except Exception as e:  # never let the thread die
                self.message = f"unexpected error: {e}"
            if self.connected:
                self.log(self.message)
            self.connected = False
            self._stop.wait(backoff)
            backoff = min(backoff * 2, 8.0)
