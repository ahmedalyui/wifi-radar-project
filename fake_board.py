"""
fake_board.py - pretends to be an ESP32 running ESPectre, on THIS laptop.

Use it to rehearse the real-board path (network, API, reconnects) before the
board arrives:

    terminal 1:   python fake_board.py --scenario demo
    terminal 2:   python wifi_radar.py --host 127.0.0.1 --demo

It speaks the same API as the real firmware (the subset WiFi Radar uses, from
ESPectre docs/API.md): GET device/health/capabilities/sensing/wifi, PATCH sensing,
POST sensing/calibrations, and the live SSE stream /espectre/v1/events with a
"motion" event every 250 ms and a ": heartbeat" comment every 10 s.
The motion data comes from simulator.py, so it is SIMULATED.
"""

import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from simulator import SCENARIOS, SimSource

ALLOWED_ORIGINS = {"https://espectre.dev", "https://www.espectre.dev", "https://test.espectre.dev"}
MAX_STREAMS = 2         # the real firmware accepts at most two SSE clients


class FakeBoard:
    def __init__(self, scenario="demo", threshold=0.5, seed=None, chunked=True):
        self.t0 = time.time()
        self.chunked = chunked          # ESP-IDF's web server streams with chunked encoding
        self.sim = SimSource(scenario, threshold=threshold, seed=seed, start_time=self.t0)
        self.lock = threading.Lock()
        self.sensing = {"enabled": True, "ready": True, "calibrating": False, "mode": "sensing",
                        "derived_events_paused": False, "detector": "high_accuracy",
                        "threshold": threshold, "motion_on_hits": 4, "motion_off_hits": 3,
                        "traffic_generator_mode": "ping", "csi_target_pps": 100}
        self.streams = 0
        self.calibrating_until = 0.0

    def next_readings(self):
        with self.lock:
            now = time.time()
            if now < self.calibrating_until:
                self.sim.poll(now)          # drop data while "calibrating"
                return [], True
            return self.sim.poll(now), False


def make_handler(board):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):      # keep the terminal quiet
            pass

        def _json(self, code, obj):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _origin_ok(self):
            if self.headers.get("Origin") in ALLOWED_ORIGINS:
                return True
            body = b"origin not allowed"
            self.send_response(403)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return False

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if not n:
                return {}
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            if not self._origin_ok():
                return
            p = self.path.split("?")[0].rstrip("/")
            up = int(time.time() - board.t0)
            if p == "/espectre/v1/device":
                return self._json(200, {"device_id": "fa4eb0a7d0000001", "name": "FakeBoard",
                                        "label": "FakeBoard", "frontend": "native",
                                        "firmware": "3.2.1-fake", "chip": "esp32", "csi_profile": "ht20"})
            if p == "/espectre/v1/health":
                return self._json(200, {"status": "ok", "online": True, "uptime_s": up,
                                        "timestamp_ms": up * 1000})
            if p == "/espectre/v1/capabilities":
                return self._json(200, {"protocol_version": "1.0",
                                        "resources": ["health", "device", "capabilities", "sensing", "wifi", "events"],
                                        "operations": [{"name": "update_sensing", "method": "PATCH", "path": "/sensing",
                                                        "fields": ["enabled", "detector", "threshold"]},
                                                       {"name": "recalibrate", "method": "POST",
                                                        "path": "/sensing/calibrations"}],
                                        "events": ["health", "sensing", "motion", "fault"],
                                        "features": {"csi": False}})
            if p == "/espectre/v1/sensing":
                s = dict(board.sensing, calibrating=time.time() < board.calibrating_until)
                return self._json(200, s)
            if p == "/espectre/v1/wifi":
                return self._json(200, {"configured": True, "connected": True, "ssid": "PhoneHotspot",
                                        "bssid": "aa:bb:cc:dd:ee:ff", "band": "2g", "channel": 6,
                                        "rssi_dbm": -52, "ip": "127.0.0.1"})
            if p == "/espectre/v1/events":
                return self._stream()
            return self._json(404, {"accepted": False, "code": "unsupported", "message": "not found"})

        def do_PATCH(self):
            if not self._origin_ok():
                return
            if self.path.rstrip("/") != "/espectre/v1/sensing":
                return self._json(404, {"accepted": False, "code": "unsupported", "message": "not found"})
            body = self._body()
            bad = [k for k in body if k not in ("enabled", "detector", "threshold")]
            if bad or not body:
                return self._json(400, {"accepted": False, "code": "invalid_params", "message": f"bad fields {bad}"})
            board.sensing.update(body)
            if "threshold" in body:
                board.sim.threshold = float(body["threshold"])
            return self._json(200, {"accepted": True, "code": "ok", "message": "sensing updated"})

        def do_POST(self):
            if not self._origin_ok():
                return
            if self.path.rstrip("/") != "/espectre/v1/sensing/calibrations":
                return self._json(404, {"accepted": False, "code": "unsupported", "message": "not found"})
            if time.time() < board.calibrating_until:
                return self._json(409, {"accepted": False, "code": "busy", "message": "calibration running"})
            board.calibrating_until = time.time() + 5
            return self._json(202, {"accepted": True, "code": "ok", "message": "calibration started"})

        def _stream(self):
            with board.lock:
                if board.streams >= MAX_STREAMS:
                    body = b"too many event streams"
                    self.send_response(503)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                board.streams += 1
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                if board.chunked:
                    self.send_header("Transfer-Encoding", "chunked")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True

                def send(data):
                    if board.chunked:
                        data = f"{len(data):x}\r\n".encode() + data + b"\r\n"
                    self.wfile.write(data)

                last_beat = time.time()
                was_calibrating = False
                while True:
                    readings, calibrating = board.next_readings()
                    if calibrating != was_calibrating:
                        s = dict(board.sensing, calibrating=calibrating, ready=not calibrating)
                        send(f"event: sensing\ndata: {json.dumps(s)}\n\n".encode())
                        was_calibrating = calibrating
                    for r in readings:
                        ev = {"timestamp_ms": int((r.t - board.t0) * 1000), "state": r.state,
                              "score": r.score}
                        send(f"event: motion\ndata: {json.dumps(ev)}\n\n".encode())
                    # a powered-off board sends nothing at all, not even heartbeats
                    if board.sim.kind_at(time.time()) != "loss" and time.time() - last_beat >= 10:
                        send(b": heartbeat\n\n")
                        last_beat = time.time()
                    self.wfile.flush()
                    time.sleep(0.1)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            finally:
                with board.lock:
                    board.streams -= 1
    return Handler


def serve(host="127.0.0.1", port=62587, scenario="demo", threshold=0.5, seed=None, chunked=True):
    """Start the fake board in a background thread (used by the tests). Returns the server."""
    board = FakeBoard(scenario, threshold, seed, chunked)
    server = ThreadingHTTPServer((host, port), make_handler(board))
    server.daemon_threads = True
    server.board = board
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    ap = argparse.ArgumentParser(description="Pretend to be an ESPectre board (simulated data).")
    ap.add_argument("--scenario", default="demo", choices=sorted(SCENARIOS))
    ap.add_argument("--host", default="127.0.0.1", help="127.0.0.1 = only this laptop (default)")
    ap.add_argument("--port", type=int, default=62587)
    args = ap.parse_args()
    server = serve(args.host, args.port, args.scenario)
    print(f"Fake ESPectre board running on http://{args.host}:{args.port}/espectre/v1 "
          f"(scenario '{args.scenario}', SIMULATED data)")
    print(f"Now, in another terminal:  python wifi_radar.py --host {args.host} --demo")
    print("Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    from portable import fix_console
    fix_console()
    main()
