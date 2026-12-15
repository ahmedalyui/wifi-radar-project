"""
simulator.py - a fake ESP32 board, so the whole app runs WITHOUT hardware.

    python wifi_radar.py --sim                    (the scripted "demo" story)
    python wifi_radar.py --sim --scenario still   (one situation)

It produces what ESPectre sends: about 4 readings per second, each with a motion
score (0..1), the threshold, and the state "motion"/"idle" after the same
"hit filter" the firmware uses (4 readings above the threshold in a row start
motion, 3 below in a row stop it).

The numbers are MADE UP to look like ESPectre's output. Everything recorded
from the simulator is marked "sim" in the logs and "SIMULATED" in charts.
"""

import math
import random

from decision_engine import Reading

STEP_S = 0.25          # ESPectre evaluates every 250 ms
ON_HITS, OFF_HITS = 4, 3

# What each kind of segment means (also the ground-truth label in the logs)
KINDS = {
    "empty": "nobody in the room",
    "walk": "a person walking",
    "still": "a person sitting still",
    "fidget": "a room full of fidgeting people",
    "loss": "the sensor stops sending (power / Wi-Fi lost)",
}
TRUTH_LABEL = {"empty": "empty", "walk": "walking", "still": "still",
               "fidget": "walking", "loss": ""}

# A scenario is a list of (kind, seconds). seconds=None means "until the end".
# ("arm", 0) / ("disarm", 0) press the arm button at that moment.
SCENARIOS = {
    # a 3.5-minute story that triggers every rule (use with --demo timers)
    "demo": [("empty", 20), ("walk", 10), ("still", 50), ("walk", 6), ("empty", 44),
             ("arm", 0), ("empty", 20), ("walk", 10), ("empty", 15), ("loss", 12),
             ("empty", 23), ("disarm", 0), ("empty", 20)],
    "empty": [("empty", None)],
    "walk": [("empty", 15), ("walk", 6)],               # repeats: someone walks past
    "still": [("empty", 8), ("walk", 5), ("still", None)],
    "loss": [("empty", 15), ("loss", 12), ("empty", None)],
    "intruder": [("arm", 0), ("empty", 20), ("walk", 10), ("empty", None)],
    "classroom": [("fidget", None)],
}
REPEATING = {"walk"}


class SimSource:
    """Same interface as espectre_client.EspectreSource, but with fake data."""

    label = "SIMULATOR"

    def __init__(self, scenario="demo", threshold=0.5, seed=None, start_time=0.0):
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario '{scenario}'. Choose one of: {', '.join(SCENARIOS)}")
        self.scenario = scenario
        self.threshold = threshold
        self.rng = random.Random(seed)
        self.start_time = start_time
        self.next_t = start_time
        self.timeline = []          # (start, end, kind); end=None means forever
        self.controls = []          # (t, "arm"/"disarm")
        self._build(start_time)
        self.injected = None        # (start, end, kind) set by inject()
        self.calibrating_until = None
        self.above = self.below = 0
        self.state = "idle"
        self.burst_left = 0         # readings left in a small fidget of a still person
        self.gain = 1.0             # signal strength multiplier (see steady())
        self.hard = False           # add hard cases (see steady())
        self.mode, self.mode_until = "normal", 0.0

    @classmethod
    def steady(cls, kind, threshold=0.5, seed=None, start_time=0.0, gain=1.0, hard=True):
        """A source that shows only one situation forever (for classifier recordings).
        gain < 1 = weaker signal (person further away), gain > 1 = stronger.
        hard=True mixes in the cases that fool a classifier in real rooms: a still person
        who barely changes the signal, slow walking, and someone passing in the corridor."""
        src = cls("empty", threshold, seed, start_time)
        src.timeline = [(start_time, None, kind)]
        src.gain, src.hard = gain, hard
        return src

    def _hard_mode(self, kind, t):
        """Switch between 'normal' and a 'hard' behaviour every few seconds."""
        if t >= self.mode_until:
            u = self.rng.uniform
            hard_p = {"still": 0.30, "walk": 0.25, "empty": 0.06}.get(kind, 0.0)
            if self.rng.random() < hard_p:
                self.mode, self.mode_until = "hard", t + u(3, 9)
            else:
                self.mode, self.mode_until = "normal", t + u(6, 15)
        return self.mode == "hard"

    # ---------------------------------------------------------- scenario plan
    def _build(self, t0):
        t = t0
        for kind, seconds in SCENARIOS[self.scenario]:
            if kind in ("arm", "disarm"):
                self.controls.append((t, kind))
                continue
            end = None if seconds is None else t + seconds
            self.timeline.append((t, end, kind))
            if end is None:
                break
            t = end
        self.plan_end = t if self.timeline and self.timeline[-1][1] is not None else None

    @property
    def duration(self):
        """Length of the scripted part (None if it never ends)."""
        if self.scenario in REPEATING or self.plan_end is None:
            return None
        return self.plan_end - self.start_time

    def kind_at(self, t):
        """What is 'really' happening in the room at time t (ground truth)."""
        if self.injected and self.injected[0] <= t < self.injected[1]:
            return self.injected[2]
        if self.scenario in REPEATING and self.plan_end is not None:
            cycle = self.plan_end - self.start_time
            t = self.start_time + (t - self.start_time) % cycle
        for start, end, kind in self.timeline:
            if start <= t and (end is None or t < end):
                return kind
        return self.timeline[-1][2] if self.timeline else "empty"

    # -------------------------------------------------------- user controls
    def inject(self, now, kind="walk", seconds=6):
        """Pretend someone walks through the room now (key 'm' in the dashboard)."""
        self.injected = (now, now + seconds, kind)

    def recalibrate(self, now=None):
        self.calibrating_until = (now or self.next_t) + 3.0
        return "simulator: calibrating for 3 s (keep still)"

    def take_controls(self, now):
        """Arm/disarm button presses that are part of the scenario and are due."""
        due = [c for (t, c) in self.controls if t <= now]
        self.controls = [(t, c) for (t, c) in self.controls if t > now]
        return due

    def stop(self):
        pass

    def status(self, now):
        if self.calibrating_until and now < self.calibrating_until:
            return {"connected": True, "sensor_status": "calibrating", "host": "simulator",
                    "detector": "simulated", "message": "calibrating"}
        return {"connected": True, "sensor_status": "ok", "host": "simulator",
                "detector": "simulated", "message": f"scenario '{self.scenario}'"}

    # ------------------------------------------------------------ the data
    def _raw_score(self, kind, t):
        thr, g, u = self.threshold, self.rng.gauss, self.rng.uniform
        if self.hard and self._hard_mode(kind, t):
            if kind == "still":                           # barely visible: looks like an empty room
                return abs(g(thr * 0.075, thr * 0.045))
            if kind == "walk":                            # slow walking, mostly below threshold
                return thr * min(1.2, max(0.2, g(0.6, 0.2)))
            if kind == "empty":                           # someone passing in the corridor
                return thr * max(0.05, g(0.4, 0.12))
        if kind == "empty":
            if self.rng.random() < 0.01:                  # rare single spike (filtered out)
                return thr * u(0.6, 1.1)
            return abs(g(0.0, thr * 0.01))          # the real High Accuracy detector gives ~0.00
        if kind == "walk":
            if self.rng.random() < 0.06:                  # walking has short calm moments
                return thr * u(0.5, 0.95)
            return thr * min(2.0, max(0.6, g(1.7, 0.35)))
        if kind == "still":                               # breathing + small shifts
            if self.burst_left > 0:
                self.burst_left -= 1
                return thr * u(1.05, 1.4)
            if self.rng.random() < 0.004:
                self.burst_left = self.rng.choice([2, 3, 3, 4])
            breathing = 0.05 * math.sin(2 * math.pi * t / 4.0)
            return thr * max(0.12, min(0.85, g(0.42, 0.08) + breathing))
        if kind == "fidget":
            return thr * min(2.0, max(0.2, g(1.1, 0.4)))
        return 0.0

    def _hit_filter(self, score):
        """Same idea as the firmware: N readings in a row to change state."""
        if score > self.threshold:
            self.above, self.below = self.above + 1, 0
            if self.state == "idle" and self.above >= ON_HITS:
                self.state = "motion"
        else:
            self.below, self.above = self.below + 1, 0
            if self.state == "motion" and self.below >= OFF_HITS:
                self.state = "idle"
        return self.state

    def poll(self, now):
        """All readings produced up to time `now`."""
        out = []
        while self.next_t <= now:
            t = self.next_t
            self.next_t += STEP_S
            kind = self.kind_at(t)
            if kind == "loss":
                continue
            if self.calibrating_until and t < self.calibrating_until:
                continue
            score = min(1.0, max(0.0, self._raw_score(kind, t) * self.gain))
            state = self._hit_filter(score)
            out.append(Reading(t=t, state=state, score=round(score, 4), threshold=self.threshold))
        return out
