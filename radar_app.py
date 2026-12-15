"""
radar_app.py - the heart of the laptop app: it connects the pieces.

    source (real ESP32 or simulator) --readings--> DSS (decision_engine)
        --> log (CSV) --> dashboard --> Telegram

step(now) is called 4 times a second by the dashboard (or by the console loop).
"""

import time
from collections import deque

from decision_engine import LEVEL_RANK
from telegram_alert import format_decision


class RadarApp:
    def __init__(self, source, engine, logger, notifier, classifier=None, graph_seconds=60,
                 log=print, snapshot_on_alert=True):
        self.source, self.engine, self.logger, self.notifier = source, engine, logger, notifier
        self.classifier = classifier
        self.log = log
        self.snapshot_on_alert = snapshot_on_alert
        self.snapshot_fn = None              # set by the dashboard: saves a PNG, returns its path
        self.history = deque()               # (t, score, threshold, state) for the graph
        self.graph_seconds = graph_seconds
        self.events = deque(maxlen=8)        # recent decision changes, for the dashboard
        self.messages = deque(maxlen=4)      # recent system messages (connection, Telegram, ...)
        self.state = None
        self.sensor = "ok"
        self.label = (None, 0.0)
        self._last_label_t = -1e9
        self._last_tick_log = -1e9
        self.counts = {}                     # rule -> how many times it became the headline

    # -------------------------------------------------------------- helpers
    @property
    def armed(self):
        return self.engine.armed

    def say(self, text, now=None):
        self.messages.append((now or time.time(), text))
        self.log(text)

    def set_armed(self, armed, now):
        self.engine.set_armed(armed, now)
        self.logger.note(now, "ARMED" if armed else "DISARMED")
        self.say("System ARMED: motion will raise an INTRUDER alert" if armed
                 else "System DISARMED: motion = normal room use", now)

    def toggle_armed(self, now):
        self.set_armed(not self.armed, now)

    def truth(self, t):
        kind_at = getattr(self.source, "kind_at", None)
        return kind_at(t) if kind_at else ""

    # ----------------------------------------------------------------- step
    def step(self, now):
        for control in self.source.take_controls(now):
            self.set_armed(control == "arm", now)

        status = self.source.status(now)
        self.sensor = status["sensor_status"]
        readings = self.source.poll(now)

        if readings:
            for r in readings:
                self.history.append((r.t, r.score, r.threshold, r.state))
                self._classify(r.t)
                st = self.engine.update(r.t, r, self.sensor, self.label[0])
                self.logger.row(st, r, self.truth(r.t), self.sensor)
                self._after_update(st)
        else:
            st = self.engine.update(now, None, self.sensor, self.label[0])
            if now - self._last_tick_log >= 1.0:          # log a "no data" row every second
                self.logger.row(st, None, self.truth(now), self.sensor)
                self._last_tick_log = now
            self._after_update(st)

        while self.history and now - self.history[0][0] > self.graph_seconds + 5:
            self.history.popleft()
        return self.state

    def _classify(self, t):
        if self.classifier and t - self._last_label_t >= 1.0:
            self.label = self.classifier.predict(self.history, t)
            self._last_label_t = t

    def _after_update(self, st):
        self.state = st
        if st.changed:
            self.events.append((st.t, st.decision, st.risk))
            self.logger.event(st)
            self.counts[st.decision.rule] = self.counts.get(st.decision.rule, 0) + 1
        for d in st.new_alerts:
            photo = None
            if (self.snapshot_fn and self.snapshot_on_alert and
                    LEVEL_RANK[d.level] >= LEVEL_RANK["ALERT"]):
                photo = self.snapshot_fn(tag=d.title.lower().replace(" ", "_"))
            if self.notifier.problem() is None:
                self.notifier.send(format_decision(d, st.risk, st.risk_label, st.t), photo)
