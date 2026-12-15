"""
decision_engine.py - the Decision Support System (DSS) of WiFi Radar.

The ESP32 (ESPectre) only tells us WHAT the Wi-Fi signal shows: "motion" or "idle",
plus a motion score (perception). This file decides WHAT IT MEANS and WHAT THE
HUMAN SHOULD DO (decision support).

It is a classic rule-based DSS with three parts:
    knowledge base   = the rules R1..R5 in DecisionEngine.update()
    inference engine = update() checks every rule on every reading, with
                       persistence timers, a grace period and an alert cool-down
    explanation      = every Decision carries the "reasons" (with the numbers) behind it

It also computes one RISK score (0..100) with a Weighted Sum Model (WSM), the
simplest multi-criteria decision-analysis (MCDA) method:
    risk = w_armed*armed + w_intensity*intensity + w_persistence*persistence
         + w_night*night + w_blind*blind          (every criterion scaled to 0..1)

There is no machine learning in this file on purpose: anyone can read every rule.
It never touches the network or the screen, so it can be unit-tested with fake data.
"""

import time
from collections import deque
from dataclasses import dataclass, field

# Severity levels, from calm to urgent
OK, INFO, WARNING, ALERT = "OK", "INFO", "WARNING", "ALERT"
LEVEL_RANK = {OK: 0, INFO: 1, WARNING: 2, ALERT: 3}


@dataclass
class Reading:
    """One evaluation from the ESP32 detector (ESPectre sends ~4 per second)."""
    t: float            # time in seconds (like time.time())
    state: str          # "motion" or "idle" (after the board's own hit filter)
    score: float        # detector output, 0..1
    threshold: float    # score above this = motion


@dataclass
class Decision:
    """One conclusion of the DSS, shown to the human."""
    level: str          # OK / INFO / WARNING / ALERT
    rule: str           # "R1".."R5", or "--" for the default
    title: str          # short headline, e.g. "INTRUDER"
    advice: str         # recommended action
    reasons: list       # WHY the rule fired (explanation facility)


@dataclass
class RadarState:
    """Everything the DSS concluded at one moment."""
    t: float
    decision: Decision              # the most severe decision (shown big)
    decisions: list                 # all decisions that fired, most severe first
    risk: int                       # 0..100
    risk_label: str                 # LOW / MEDIUM / HIGH
    risk_parts: dict                # contribution of each criterion (points)
    facts: dict                     # the numbers the rules used (for the dashboard / log)
    new_alerts: list = field(default_factory=list)  # decisions to notify about NOW
    changed: bool = False           # True if the headline decision changed this step


class Timer:
    """How long has a condition been (almost) continuously true?

    The grace period stops one noisy reading from resetting the timer:
    the condition must be false for longer than `grace` seconds to reset it.
    """

    def __init__(self, grace=2.0):
        self.grace = grace
        self.since = None       # moment the condition became true
        self.last_true = None   # last moment we saw it true

    def update(self, is_true, now):
        if is_true:
            if self.since is None:
                self.since = now
            self.last_true = now
        elif self.since is not None and now - self.last_true > self.grace:
            self.since = None   # it has really gone -> reset
        return self.held(now)

    def held(self, now):
        """Seconds the condition has been true (0.0 if it is not true)."""
        return 0.0 if self.since is None else now - self.since

    def reset(self):
        self.since = self.last_true = None


def risk_label(risk, medium_from=40, high_from=65):
    if risk >= high_from:
        return "HIGH"
    if risk >= medium_from:
        return "MEDIUM"
    return "LOW"


def is_night(t, night_hours=(22, 6)):
    hour = time.localtime(t).tm_hour
    start, end = night_hours
    return hour >= start or hour < end if start > end else start <= hour < end


def fmt_s(seconds):
    """12.3 -> '12 s', 135 -> '2 min 15 s' (for explanations)."""
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds} s"
    return f"{seconds // 60} min {seconds % 60:02d} s"


class DecisionEngine:
    def __init__(self, intruder_after=3, empty_after=300, sensor_timeout=5,
                 still_after=600, grace=2.0, cooldown=60, alert_hold=10, notify_level=WARNING,
                 enable_stillness=True, presence_window=10, presence_min_ratio=0.30,
                 presence_confirm=5,
                 weights=None, night_hours=(22, 6), medium_from=40, high_from=65,
                 armed=False, start_time=None):
        self.intruder_after = intruder_after
        self.empty_after = empty_after
        self.sensor_timeout = sensor_timeout
        self.still_after = still_after
        self.cooldown = cooldown
        self.alert_hold = alert_hold
        self.notify_level = notify_level
        self.enable_stillness = enable_stillness
        self.presence_window = presence_window
        self.presence_min_ratio = presence_min_ratio
        self.presence_confirm = presence_confirm
        self.weights = weights or {"armed": 35, "intensity": 20, "persistence": 15,
                                   "night": 10, "blind": 20}
        self.night_hours = night_hours
        self.medium_from, self.high_from = medium_from, high_from
        self.armed = armed

        self.t_motion = Timer(grace)        # the board says "motion"
        self.t_still = Timer(grace)         # clues of a still person (R5)
        self.start_time = start_time        # first moment we were asked to decide
        self.last_data_t = None             # last reading from the board
        self.last_reading = None
        self.quiet_since = None             # last motion, or when the sensor came back
        self.sensor_was_ok = True
        self.recent = deque()               # (t, score, threshold) for the last few seconds
        self.last_notified = {}             # (rule, level) -> time of last notification
        self.last_headline = None
        self.intruder_until = None          # R1 "latches": stays on alert_hold s after the motion
        self.r1_memory = None               # (score, threshold, motion_s, peak) when R1 last held

    @classmethod
    def from_config(cls, cfg, demo=False, start_time=None):
        """Build the engine from config.py (with --demo, use the short demo timers)."""
        timers = dict(EMPTY_AFTER_S=cfg.EMPTY_AFTER_S, STILL_AFTER_S=cfg.STILL_AFTER_S)
        if demo:
            timers.update(cfg.DEMO_TIMERS)
        return cls(intruder_after=cfg.INTRUDER_AFTER_S, empty_after=timers["EMPTY_AFTER_S"],
                   sensor_timeout=cfg.SENSOR_TIMEOUT_S, still_after=timers["STILL_AFTER_S"],
                   grace=cfg.GRACE_PERIOD_S, cooldown=cfg.ALERT_COOLDOWN_S,
                   alert_hold=cfg.ALERT_HOLD_S,
                   notify_level=cfg.NOTIFY_LEVEL, enable_stillness=cfg.ENABLE_STILLNESS_RULE,
                   presence_window=cfg.PRESENCE_WINDOW_S,
                   presence_min_ratio=cfg.PRESENCE_MIN_RATIO,
                   presence_confirm=cfg.PRESENCE_CONFIRM_S, weights=cfg.RISK_WEIGHTS,
                   night_hours=cfg.NIGHT_HOURS, medium_from=cfg.RISK_MEDIUM_FROM,
                   high_from=cfg.RISK_HIGH_FROM, armed=cfg.START_ARMED, start_time=start_time)

    # ------------------------------------------------------------- controls
    def set_armed(self, armed, now=None):
        self.armed = bool(armed)
        # a fresh start for the intruder rule, so arming during motion still waits N s
        self.t_motion.reset()
        self.intruder_until = self.r1_memory = None

    # ---------------------------------------------------------------- rules
    def update(self, now=None, reading=None, sensor_status="ok", classifier_label=None):
        """Run every rule.

        now              current time in seconds (the reading's time when there is one)
        reading          a new Reading from the board, or None if nothing arrived
        sensor_status    what the connection code knows: "ok", "calibrating", "disconnected"
        classifier_label optional answer of the trained classifier: "empty"/"still"/"walking"
        """
        now = time.time() if now is None else now
        if self.start_time is None:
            self.start_time = now
        if self.quiet_since is None:
            self.quiet_since = now

        # ---- 1. Facts from the newest reading ------------------------------
        if reading is not None:
            self.last_data_t = reading.t
            self.last_reading = reading
            self.recent.append((reading.t, reading.score, reading.threshold))
        keep = max(self.presence_window, 2.0)
        while self.recent and now - self.recent[0][0] > keep:
            self.recent.popleft()

        ref = self.last_data_t if self.last_data_t is not None else self.start_time
        data_age = now - ref
        sensor_ok = data_age < self.sensor_timeout
        r = self.last_reading
        threshold = r.threshold if r else 0.5
        score = r.score if (r and sensor_ok) else 0.0
        motion_now = bool(r and sensor_ok and r.state == "motion")

        # The sensor just came back: we don't know what happened while it was blind,
        # so the "room has been quiet for ..." clock starts again from now.
        if sensor_ok and not self.sensor_was_ok:
            self.quiet_since = now
        self.sensor_was_ok = sensor_ok

        # ---- 2. Facts over time --------------------------------------------
        motion_s = self.t_motion.update(motion_now, now)
        if motion_now:
            self.quiet_since = now
        quiet_s = now - self.quiet_since if sensor_ok else 0.0

        window = [(t, s, thr) for (t, s, thr) in self.recent if now - t <= self.presence_window]
        mean_score = sum(s for _, s, _ in window) / len(window) if window else 0.0
        peak_2s = max((s for t, s, _ in self.recent if now - t <= 2.0), default=0.0)
        # need most of the window filled before trusting the average
        window_full = bool(window) and (now - window[0][0]) >= 0.7 * self.presence_window
        score_clue = window_full and mean_score >= self.presence_min_ratio * threshold
        presence_clue = (self.enable_stillness and sensor_ok and not motion_now and
                         (score_clue or classifier_label == "still"))
        still_s = self.t_still.update(presence_clue, now)

        facts = {
            "score": score, "threshold": threshold, "motion_now": motion_now,
            "motion_s": motion_s, "quiet_s": quiet_s, "still_s": still_s,
            "mean_score": mean_score, "peak_2s": peak_2s, "data_age": data_age,
            "sensor_ok": sensor_ok, "sensor_status": sensor_status, "armed": self.armed,
            "classifier": classifier_label,
        }

        decisions = []

        # R4 - SENSOR FAULT: no data from the board -> we are blind
        if not sensor_ok:
            if sensor_status == "calibrating":
                decisions.append(Decision(
                    INFO, "R4", "SENSOR CALIBRATING", "Keep the room still for ~10 s",
                    ["the board is connected but calibrating (no motion data yet)",
                     f"waiting {fmt_s(data_age)}"]))
            else:
                why = [f"no data from the ESP32 for {fmt_s(data_age)} (limit {fmt_s(self.sensor_timeout)})"]
                if sensor_status == "disconnected":
                    why.append("the laptop cannot reach the board")
                if self.armed:
                    why.append("system is ARMED but currently blind")
                decisions.append(Decision(
                    WARNING, "R4", "SENSOR FAULT",
                    "Check the board's power and that it is on the hotspot", why))

        # R1 - INTRUDER: armed, and motion lasts at least N seconds.
        # Like a real alarm panel it "latches": it stays on for alert_hold seconds after
        # the movement stops, so a short pause in walking doesn't hide the alarm.
        if sensor_ok and self.armed and motion_s >= self.intruder_after:
            self.intruder_until = now + self.alert_hold
            self.r1_memory = (max(score, peak_2s), threshold, motion_s)
            decisions.append(Decision(
                ALERT, "R1", "INTRUDER", "Check the room now (alert sent)",
                ["system is ARMED (nobody should be here)",
                 f"motion score {max(score, peak_2s):.2f} > threshold {threshold:.2f}",
                 f"motion for {motion_s:.1f} s (rule needs {self.intruder_after} s)"]))
        elif self.armed and self.intruder_until is not None and now < self.intruder_until:
            peak, thr_then, lasted = self.r1_memory
            decisions.append(Decision(
                ALERT, "R1", "INTRUDER", "Check the room now (alert sent)",
                ["system is ARMED (nobody should be here)",
                 f"motion score {peak:.2f} > threshold {thr_then:.2f} for {lasted:.1f} s",
                 f"alert held {self.intruder_until - now:.0f} s more after the movement stopped"]))

        # R5 - LONG STILLNESS: signs of a still person for a long time (experimental)
        if sensor_ok and self.enable_stillness and still_s >= self.still_after:
            why = [f"no movement, but signs of a still person for {fmt_s(still_s)} "
                   f"(limit {fmt_s(self.still_after)})"]
            if classifier_label == "still":
                why.append("classifier says: still person")
            else:
                why.append(f"average score {mean_score:.2f} >= {self.presence_min_ratio:.2f} x "
                           f"threshold ({self.presence_min_ratio * threshold:.2f}): a breathing person, not an empty room")
            decisions.append(Decision(
                WARNING, "R5", "LONG STILLNESS", "Check on the person (are they OK?)", why))

        # R2 - ROOM EMPTY: no motion, and no CONFIRMED sign of a still person, for M seconds
        # (a presence clue must last presence_confirm seconds, so one odd reading can't cancel R2)
        if sensor_ok and quiet_s >= self.empty_after and still_s < self.presence_confirm:
            decisions.append(Decision(
                INFO, "R2", "ROOM EMPTY", "Switch off lights and AC to save energy",
                [f"no motion for {fmt_s(quiet_s)} (limit {fmt_s(self.empty_after)})",
                 f"average score {mean_score:.2f} is at the empty-room level"]))

        # R3 - ACTIVITY: motion while disarmed = the room is in normal use
        if sensor_ok and not self.armed and motion_s > 0:
            decisions.append(Decision(
                OK, "R3", "ROOM IN USE", "Nothing to do (occupancy logged)",
                ["system is DISARMED (normal use)",
                 f"motion score {score:.2f} vs threshold {threshold:.2f}, for {motion_s:.1f} s"]))

        # Default - nothing to report
        if not decisions:
            if self.armed and motion_s > 0:
                why = [f"motion for {motion_s:.1f} s while ARMED, alert after {self.intruder_after} s"]
                decisions.append(Decision(OK, "--", "CHECKING MOTION", "Watching...", why))
            else:
                why = [f"no motion for {fmt_s(quiet_s)}; 'room empty' after {fmt_s(self.empty_after)}"]
                if still_s > 0:
                    why.append(f"signs of a still person for {fmt_s(still_s)}")
                decisions.append(Decision(OK, "--", "MONITORING", "No action needed", why))

        decisions.sort(key=lambda d: LEVEL_RANK[d.level], reverse=True)

        # ---- 3. Risk score with the Weighted Sum Model -----------------------
        # while R1 is latched, use the numbers from the moment of the alarm
        holding = self.armed and self.intruder_until is not None and now < self.intruder_until
        r_peak, r_motion = (peak_2s, motion_s)
        if holding and motion_s < self.intruder_after:
            r_peak, _, r_motion = self.r1_memory
        criteria = {
            "armed": 1.0 if self.armed else 0.0,
            "intensity": min(1.0, r_peak / (2 * threshold)) if (sensor_ok and r_motion > 0) else 0.0,
            "persistence": min(1.0, r_motion / self.intruder_after) if sensor_ok else 0.0,
            "night": 1.0 if is_night(now, self.night_hours) else 0.0,
            "blind": 0.0 if sensor_ok else 1.0,
        }
        total_w = sum(self.weights.values()) or 1
        parts = {k: 100.0 * self.weights.get(k, 0) * v / total_w for k, v in criteria.items()}
        risk = int(round(min(100, sum(parts.values()))))
        facts["criteria"] = criteria

        # ---- 4. Which decisions deserve a notification now? -------------------
        # (rule, level) is the key, so an escalation is notified again, but the same
        # alert is not repeated more often than the cool-down.
        new_alerts = []
        for d in decisions:
            if LEVEL_RANK[d.level] < LEVEL_RANK[self.notify_level]:
                continue
            key = (d.rule, d.level)
            last = self.last_notified.get(key)
            if last is None or now - last >= self.cooldown:
                self.last_notified[key] = now
                new_alerts.append(d)

        top = decisions[0]
        headline = (top.rule, top.level, top.title)
        changed = headline != self.last_headline
        self.last_headline = headline

        return RadarState(now, top, decisions, risk,
                          risk_label(risk, self.medium_from, self.high_from),
                          parts, facts, new_alerts, changed)
