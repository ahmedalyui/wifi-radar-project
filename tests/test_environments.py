"""
Tests for room profiles (train_environment.py / environments.py / wifi_radar.py --env).
No hardware: the rooms are SIMULATED.
"""
import csv
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
import environments as envs  # noqa: E402
import train_environment  # noqa: E402
import wifi_radar  # noqa: E402


@pytest.fixture
def rooms(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENVIRONMENTS_FOLDER", str(tmp_path / "environments"))
    monkeypatch.setattr(config, "LOG_FOLDER", str(tmp_path / "logs"))
    monkeypatch.setattr(config, "ACTIVE_ENVIRONMENT", None)
    return tmp_path


def test_best_cut_separates_two_groups():
    cut, bal, caught, clean = envs.best_cut([0.0, 0.01, 0.02, 0.03], [0.2, 0.25, 0.3, 0.05])
    assert 0.03 < cut <= 0.05 and bal == 1.0 and caught == 1.0 and clean == 1.0


def test_names_are_checked():
    assert envs.valid_name("classroom_B12") and envs.valid_name("lab-2")
    assert not envs.valid_name("../etc") and not envs.valid_name("my room") and not envs.valid_name("")


def test_board_threshold_suggested_only_for_a_noisy_empty_room():
    t = np.arange(0, 120, 0.25)
    rng = np.random.default_rng(0)

    def rec(label, scores):
        states = np.where(scores > 0.5, "motion", "idle")
        return dict(label=label, t=t, score=scores, state=states, thr=np.full(len(t), 0.5))

    noisy_empty = np.where(rng.random(len(t)) < 0.2, 0.6, 0.02)       # 20 % false motion at 0.6
    walking = np.where(rng.random(len(t)) < 0.6, 0.95, 0.1)
    still = np.full(len(t), 0.12)
    settings, meas, notes, _ = envs.analyse([rec("empty", noisy_empty), rec("still", still),
                                             rec("walking", walking)])
    assert meas["empty_false_motion"] > 0.15
    assert settings["BOARD_THRESHOLD"] is not None and 0.6 <= settings["BOARD_THRESHOLD"] <= 0.9

    quiet_empty = np.full(len(t), 0.02)
    settings, _, _, _ = envs.analyse([rec("empty", quiet_empty), rec("still", still), rec("walking", walking)])
    assert settings["BOARD_THRESHOLD"] is None
    assert settings["PRESENCE_MIN_RATIO"] is not None        # 0.12 vs 0.02 is easy to separate


def test_simulated_room_trains_and_is_used_by_the_app(rooms, capsys):
    profile = train_environment.main(["room1", "--sim", "--seconds", "90"])
    assert profile["simulated"] is True
    assert os.path.exists(envs.model_path("room1"))
    assert os.path.exists(os.path.join(envs.env_dir("room1"), "charts", "tuning.png"))
    assert profile["classifier"]["accuracy"] > 0.7
    assert envs.list_envs() == ["room1"]

    wifi_radar.main(["--sim", "--env", "room1", "--no-gui", "--fast", "--duration", "30", "--seed", "1"])
    out = capsys.readouterr().out
    assert "room 'room1'" in out and "Classifier loaded" in out
    events = [f for f in os.listdir(rooms / "logs") if f.startswith("events_")][0]
    with open(rooms / "logs" / events, encoding="utf-8") as f:
        notes = [r["title"] for r in csv.DictReader(f) if r["level"] == "NOTE"]
    assert any("room 'room1'" in n for n in notes)


def test_second_round_adds_data(rooms):
    train_environment.main(["room2", "--sim", "--seconds", "60"])
    p = train_environment.main(["room2", "--sim", "--seconds", "60"])
    assert p["recordings"] == 6


def test_recording_with_env_goes_into_the_room_folder(rooms):
    wifi_radar.main(["--sim", "--scenario", "still", "--env", "room3", "--record", "still",
                     "--fast", "--duration", "20", "--seed", "2"])
    files = os.listdir(envs.recordings_dir("room3"))
    assert len(files) == 1 and files[0].startswith("still_")


def test_unknown_room_explains_what_to_do(rooms, capsys):
    with pytest.raises(SystemExit) as e:
        wifi_radar.main(["--sim", "--env", "nowhere", "--no-gui", "--fast", "--duration", "5"])
    assert "train_environment.py nowhere" in str(e.value)
