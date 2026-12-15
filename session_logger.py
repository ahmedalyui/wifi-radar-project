"""
session_logger.py - writes everything that happens to CSV files (open them in Excel).

    logs/session_20261210_143005.csv   one row per reading (about 4 per second)
    logs/events_20261210_143005.csv    one row each time the DSS decision changes

With --record LABEL the session file goes to recordings/LABEL_<time>.csv instead,
for training the optional classifier.
"""

import csv
import os
import time

SESSION_COLUMNS = ["time", "t", "source", "truth", "label", "state", "score", "threshold",
                   "armed", "sensor", "level", "rule", "title", "risk", "risk_label",
                   "motion_s", "quiet_s", "still_s", "mean_score", "classifier"]
EVENT_COLUMNS = ["time", "t", "level", "rule", "title", "advice", "reasons", "risk", "armed"]


def stamp(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + f".{int((t % 1) * 1000):03d}"


class SessionLogger:
    def __init__(self, folder="logs", source="live", label="", record_folder=None, enabled=True):
        self.source, self.label, self.enabled = source, label, enabled
        self.session_path = self.events_path = None
        if not enabled:
            return
        name = time.strftime("%Y%m%d_%H%M%S")
        if label:
            os.makedirs(record_folder or "recordings", exist_ok=True)
            self.session_path = os.path.join(record_folder or "recordings", f"{label}_{name}.csv")
        else:
            os.makedirs(folder, exist_ok=True)
            self.session_path = os.path.join(folder, f"session_{name}.csv")
        os.makedirs(folder, exist_ok=True)
        self.events_path = os.path.join(folder, f"events_{name}.csv")
        self._s = open(self.session_path, "w", newline="", encoding="utf-8")
        self._e = open(self.events_path, "w", newline="", encoding="utf-8")
        self.sw = csv.writer(self._s)
        self.ew = csv.writer(self._e)
        self.sw.writerow(SESSION_COLUMNS)
        self.ew.writerow(EVENT_COLUMNS)
        self._last_flush = 0.0

    def row(self, state, reading=None, truth="", sensor="ok"):
        if not self.enabled:
            return
        f, d = state.facts, state.decision
        self.sw.writerow([
            stamp(state.t), f"{state.t:.3f}", self.source, truth, self.label,
            reading.state if reading else "", f"{reading.score:.4f}" if reading else "",
            f"{f['threshold']:.3f}", int(f["armed"]), sensor, d.level, d.rule, d.title,
            state.risk, state.risk_label, f"{f['motion_s']:.2f}", f"{f['quiet_s']:.1f}",
            f"{f['still_s']:.1f}", f"{f['mean_score']:.4f}", f["classifier"] or ""])
        self._maybe_flush(state.t)

    def event(self, state):
        if not self.enabled:
            return
        d = state.decision
        self.ew.writerow([stamp(state.t), f"{state.t:.3f}", d.level, d.rule, d.title, d.advice,
                          " | ".join(d.reasons), state.risk, int(state.facts["armed"])])
        self._e.flush()

    def note(self, t, text):
        """A free-text line in the events file (arm/disarm, snapshots, ...)."""
        if self.enabled:
            self.ew.writerow([stamp(t), f"{t:.3f}", "NOTE", "", text, "", "", "", ""])
            self._e.flush()

    def _maybe_flush(self, t):
        if abs(t - self._last_flush) >= 2:        # flush every ~2 s: safe if the app crashes
            self._s.flush()
            self._last_flush = t

    def close(self):
        if self.enabled:
            self._s.close()
            self._e.close()
