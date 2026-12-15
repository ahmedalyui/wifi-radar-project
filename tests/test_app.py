"""
End-to-end test: simulator -> DSS -> CSV logs -> charts, with no window and no hardware.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import plot_session  # noqa: E402
import wifi_radar  # noqa: E402
from decision_engine import ALERT, Decision  # noqa: E402
from telegram_alert import TelegramNotifier, format_decision  # noqa: E402


def test_demo_story_fires_every_rule(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(config, "LOG_FOLDER", str(tmp_path / "logs"))
    monkeypatch.setattr(config, "CHARTS_FOLDER", str(tmp_path / "charts"))
    monkeypatch.setattr(config, "USE_CLASSIFIER", False)
    wifi_radar.main(["--sim", "--scenario", "demo", "--demo", "--no-gui", "--fast", "--seed", "7"])

    logs = sorted(os.listdir(tmp_path / "logs"))
    session = [f for f in logs if f.startswith("session_")][0]
    events = [f for f in logs if f.startswith("events_")][0]
    with open(tmp_path / "logs" / session, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) > 800                                  # ~4 readings/s for ~230 s
    assert rows[0]["source"] == "sim"
    with open(tmp_path / "logs" / events, encoding="utf-8") as f:
        rules = {r["rule"] for r in csv.DictReader(f)}
    assert {"R1", "R2", "R3", "R4", "R5"} <= rules           # the story triggers every rule

    p1, p2 = plot_session.main(str(tmp_path / "logs" / session))
    assert os.path.getsize(p1) > 10_000 and os.path.getsize(p2) > 5_000


def test_telegram_message_and_missing_settings():
    d = Decision(ALERT, "R1", "INTRUDER", "Check the room now",
                 ["system is ARMED", "motion score 0.82 > threshold 0.50"])
    text = format_decision(d, 72, "HIGH", 1_800_000_000)
    assert "INTRUDER" in text and "Risk: 72/100 (HIGH)" in text and "0.82 > threshold" in text
    assert "OFF" in TelegramNotifier(False, "x", "y").problem()
    assert "token" in TelegramNotifier(True, "", "1").problem()
    assert "chat id" in TelegramNotifier(True, "123:abc", "").problem()
    assert TelegramNotifier(True, "123:abc", "42").problem() is None
