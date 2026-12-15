"""
Unit tests for the DSS rules. No hardware needed: every input is simulated.

    python -m pytest -q
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from decision_engine import ALERT, INFO, OK, WARNING, DecisionEngine, Reading, Timer  # noqa: E402

THR = 0.5
T0 = 1_800_000_000.0     # a fixed daytime timestamp is not needed: night is switched off below


def engine(**kw):
    defaults = dict(intruder_after=3, empty_after=30, sensor_timeout=5, still_after=40,
                    grace=2.0, cooldown=60, alert_hold=10, presence_window=10,
                    presence_min_ratio=0.30, night_hours=(0, 0))   # (0, 0) = never night
    defaults.update(kw)
    return DecisionEngine(start_time=T0, **defaults)


def feed(e, start, seconds, state="idle", score=0.03, step=0.25, **kw):
    """Send readings every 250 ms like ESPectre does; return the last RadarState."""
    st, t = None, start
    while t < start + seconds - 1e-9:
        st = e.update(t, Reading(t, state, score, THR), **kw)
        t += step
    return st, t


def titles(st):
    return [d.title for d in st.decisions]


# ------------------------------------------------------------------- the Timer
def test_timer_grace_period_ignores_one_missing_reading():
    tm = Timer(grace=2.0)
    tm.update(True, 0)
    tm.update(False, 1.0)            # one blip: shorter than the grace period
    assert tm.update(True, 2.0) == 2.0
    tm.update(False, 3.0)
    assert tm.update(False, 4.5) == 0.0   # gone for 2.5 s > grace -> reset


# ----------------------------------------------------------------- R1 INTRUDER
def test_r1_needs_n_seconds_of_motion_while_armed():
    e = engine()
    e.set_armed(True)
    st, t = feed(e, T0, 2.5, "motion", 0.9)
    assert "INTRUDER" not in titles(st)          # only 2.25 s so far
    st, t = feed(e, t, 1.0, "motion", 0.9)
    assert st.decision.title == "INTRUDER" and st.decision.level == ALERT
    assert any("ARMED" in r for r in st.decision.reasons)
    assert any("0.90 > threshold 0.50" in r for r in st.decision.reasons)


def test_r1_grace_period_one_idle_reading_does_not_reset():
    e = engine()
    e.set_armed(True)
    st, t = feed(e, T0, 2.0, "motion", 0.9)
    st, t = feed(e, t, 0.5, "idle", 0.3)          # short pause (< 2 s grace)
    st, t = feed(e, t, 1.0, "motion", 0.9)
    assert st.decision.title == "INTRUDER"


def test_r1_latches_for_alert_hold_then_clears():
    e = engine(alert_hold=10)
    e.set_armed(True)
    st, t = feed(e, T0, 4, "motion", 0.9)
    assert st.decision.title == "INTRUDER"
    st, t = feed(e, t, 8, "idle", 0.03)           # movement stopped 8 s ago: still held
    assert st.decision.title == "INTRUDER"
    st, t = feed(e, t, 4, "idle", 0.03)           # 12 s > hold: cleared
    assert st.decision.title != "INTRUDER"


def test_no_intruder_when_disarmed_but_activity_r3():
    e = engine()
    st, _ = feed(e, T0, 6, "motion", 0.9)
    assert "INTRUDER" not in titles(st)
    assert st.decision.title == "ROOM IN USE" and st.decision.level == OK


def test_disarming_clears_the_alarm():
    e = engine()
    e.set_armed(True)
    st, t = feed(e, T0, 4, "motion", 0.9)
    assert st.decision.title == "INTRUDER"
    e.set_armed(False)
    st = e.update(t, Reading(t, "idle", 0.03, THR))
    assert st.decision.title != "INTRUDER"


# ---------------------------------------------------------------- R2 EMPTY ROOM
def test_r2_room_empty_after_m_seconds_of_quiet():
    e = engine(empty_after=30)
    st, t = feed(e, T0, 29, "idle", 0.02)
    assert "ROOM EMPTY" not in titles(st)
    st, t = feed(e, t, 2, "idle", 0.02)
    assert st.decision.title == "ROOM EMPTY" and st.decision.level == INFO


def test_motion_restarts_the_empty_room_clock():
    e = engine(empty_after=30)
    st, t = feed(e, T0, 25, "idle", 0.02)
    st, t = feed(e, t, 2, "motion", 0.9)
    st, t = feed(e, t, 25, "idle", 0.02)
    assert "ROOM EMPTY" not in titles(st)


# ------------------------------------------------------------ R5 LONG STILLNESS
def test_still_person_is_not_called_empty_and_triggers_r5():
    e = engine(empty_after=30, still_after=40)
    # score 0.20 = 0.4 x threshold: above the presence clue (0.3 x threshold), below threshold
    st, t = feed(e, T0, 35, "idle", 0.20)
    assert "ROOM EMPTY" not in titles(st)
    st, t = feed(e, t, 20, "idle", 0.20)
    assert st.decision.title == "LONG STILLNESS" and st.decision.level == WARNING


def test_classifier_still_label_also_counts_as_presence():
    e = engine(still_after=40)
    st, _ = feed(e, T0, 45, "idle", 0.02, classifier_label="still")
    assert "LONG STILLNESS" in titles(st)


def test_r5_can_be_switched_off():
    e = engine(enable_stillness=False, empty_after=30)
    st, _ = feed(e, T0, 45, "idle", 0.20)
    assert "LONG STILLNESS" not in titles(st)
    assert "ROOM EMPTY" in titles(st)


# -------------------------------------------------------------- R4 SENSOR FAULT
def test_r4_sensor_fault_after_k_seconds_without_data():
    e = engine(sensor_timeout=5)
    st, t = feed(e, T0, 3, "idle", 0.02)
    st = e.update(t + 4.0)                 # 4.25 s since the last reading
    assert "SENSOR FAULT" not in titles(st)
    st = e.update(t + 6.0)
    assert st.decision.title == "SENSOR FAULT" and st.decision.level == WARNING


def test_calibrating_board_is_info_not_fault():
    e = engine(sensor_timeout=5)
    st = e.update(T0 + 8, None, sensor_status="calibrating")
    assert st.decision.title == "SENSOR CALIBRATING" and st.decision.level == INFO


def test_sensor_recovery_restarts_the_quiet_clock():
    e = engine(empty_after=30)
    st, t = feed(e, T0, 25, "idle", 0.02)
    st = e.update(t + 10)                   # 10 s blind
    assert st.decision.title == "SENSOR FAULT"
    st, t = feed(e, t + 10, 10, "idle", 0.02)
    # 45 s since the start, but only 10 s since the sensor came back -> not "empty" yet
    assert "ROOM EMPTY" not in titles(st)


# ----------------------------------------------------- cool-down and notifications
def test_alert_is_notified_once_per_cooldown():
    e = engine(cooldown=60, alert_hold=0)
    e.set_armed(True)
    notified, t = [], T0

    def run(seconds, state, score):
        nonlocal t
        end = t + seconds
        while t < end - 1e-9:
            st = e.update(t, Reading(t, state, score, THR))
            notified.extend(d.title for d in st.new_alerts)
            t += 0.25

    for _ in range(3):                      # three intrusions, 20 s apart
        run(4, "motion", 0.9)
        run(16, "idle", 0.03)
    assert notified.count("INTRUDER") == 1
    t += 60                                 # after the cool-down
    run(4, "motion", 0.9)
    assert notified.count("INTRUDER") == 2


def test_ok_and_info_are_not_notified():
    e = engine(empty_after=30)
    st, _ = feed(e, T0, 40, "idle", 0.02)
    assert st.decision.title == "ROOM EMPTY" and st.new_alerts == []


# ------------------------------------------------------------------ risk score
def test_risk_weights_and_levels():
    e = engine()
    st, _ = feed(e, T0, 10, "idle", 0.02)
    assert st.risk == 0 and st.risk_label == "LOW"

    e = engine()
    st, _ = feed(e, T0, 6, "motion", 0.9)               # disarmed walking
    disarmed = st.risk
    assert disarmed < 40

    e = engine()
    e.set_armed(True)
    st, _ = feed(e, T0, 6, "motion", 0.9)               # intruder
    assert st.risk >= 65 and st.risk_label == "HIGH"
    assert st.risk > disarmed
    assert abs(sum(st.risk_parts.values()) - st.risk) <= 1
    assert st.risk <= 100


def test_risk_counts_a_blind_sensor_while_armed():
    e = engine()
    e.set_armed(True)
    st, t = feed(e, T0, 2, "idle", 0.02)
    st = e.update(t + 10)
    assert st.risk_parts["blind"] > 0 and st.risk_label == "MEDIUM"


def test_night_criterion():
    e = engine(night_hours=(0, 24))                     # always night
    st, _ = feed(e, T0, 2, "idle", 0.02)
    assert st.risk_parts["night"] > 0
