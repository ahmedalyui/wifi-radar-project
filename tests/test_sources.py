"""
Tests for the data sources: the simulator, the SSE parser, and the real-board
client talking to fake_board.py over the network (like a real ESP32 would).
"""
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # noqa: E402

import fake_board  # noqa: E402
from espectre_client import EspectreSource, explain_error, parse_sse  # noqa: E402
from simulator import SimSource  # noqa: E402


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ------------------------------------------------------------------- simulator
def test_simulator_rate_and_states():
    sim = SimSource("walk", threshold=0.5, seed=1, start_time=0.0)
    rs = sim.poll(60.0)
    assert 235 <= len(rs) <= 241                        # 4 readings per second
    assert {r.state for r in rs} == {"idle", "motion"}
    assert all(0.0 <= r.score <= 1.0 for r in rs)


def test_simulator_empty_room_has_no_motion():
    sim = SimSource("empty", seed=2, start_time=0.0)
    assert all(r.state == "idle" for r in sim.poll(120.0))


def test_simulator_sensor_loss_leaves_a_gap():
    sim = SimSource("loss", seed=3, start_time=0.0)
    ts = [r.t for r in sim.poll(40.0)]
    assert not any(15.0 <= t < 27.0 for t in ts)        # the 'loss' segment
    assert any(t >= 27.0 for t in ts)


def test_scenario_arm_controls():
    sim = SimSource("intruder", seed=4, start_time=100.0)
    assert sim.take_controls(100.0) == ["arm"]
    assert sim.take_controls(101.0) == []


# ------------------------------------------------------------------ SSE parser
def test_parse_sse_events_and_heartbeat():
    lines = [b"event: motion", b'data: {"timestamp_ms":42000,"state":"motion","score":0.82}', b"",
             b": heartbeat", b"",
             b"event: sensing", b'data: {"threshold":0.4,', b'data: "ready":true}', b""]
    out = list(parse_sse(lines))
    assert out[0] == ("motion", {"timestamp_ms": 42000, "state": "motion", "score": 0.82})
    assert out[1] == ("heartbeat", {})
    assert out[2][0] == "sensing" and out[2][1]["threshold"] == 0.4


def test_friendly_error_messages():
    msg = explain_error(requests.ConnectTimeout("timed out"), "192.168.43.57", 62587)
    assert "2.4 GHz" in msg and "find_board.py" in msg
    msg = explain_error(requests.ConnectionError("[Errno 111] Connection refused"), "10.0.0.2", 62587)
    assert "isn't ESPectre" in msg


# ---------------------------------------------- real client <-> fake board (network)
def test_live_client_reads_motion_events_from_fake_board():
    port = free_port()
    server = fake_board.serve(port=port, scenario="walk", seed=5)
    try:
        src = EspectreSource("127.0.0.1", port, log=lambda m: None).start()
        deadline, readings = time.time() + 6, []
        while time.time() < deadline and len(readings) < 8:
            readings += src.poll()
            time.sleep(0.1)
        src.stop()
        assert len(readings) >= 8
        assert src.status()["detector"] == "high_accuracy"
        assert readings[0].threshold == 0.5
    finally:
        server.shutdown()


def test_unreachable_board_reports_disconnected():
    port = free_port()                                   # nothing listens here
    src = EspectreSource("127.0.0.1", port, timeout=0.5, log=lambda m: None).start()
    time.sleep(1.0)
    st = src.status()
    src.stop()
    assert st["sensor_status"] == "disconnected"
    assert "ESPectre" in st["message"] or "reach" in st["message"]
