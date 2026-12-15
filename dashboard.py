"""
dashboard.py - the live window (matplotlib), made for a projector.

    left   : motion score graph (last 60 s) with the threshold and motion shading,
             the risk score bar (Weighted Sum Model) and the recent decisions
    right  : the current DSS decision, its reasons (explanation) and the key facts

Keys:  a = arm/disarm   s = snapshot (PNG)   t = Telegram test   c = recalibrate
       m = simulate a walk (simulator only)  q = quit
"""

import os
import textwrap
import time

import matplotlib
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

BG, PANEL, GRID = "#0b1220", "#111a2e", "#24314d"
TEXT, MUTED = "#e2e8f0", "#8da2c0"
CYAN, ORANGE = "#38bdf8", "#fb923c"
LEVEL_COLOR = {"OK": "#16a34a", "INFO": "#2563eb", "WARNING": "#d97706", "ALERT": "#dc2626"}
RISK_COLOR = {"armed": "#a78bfa", "intensity": "#f472b6", "persistence": "#fb923c",
              "night": "#64748b", "blind": "#facc15"}

# keys we use ourselves -> stop matplotlib's own shortcuts (s = save dialog, q = close, ...)
for _k in ("keymap.save", "keymap.quit", "keymap.back", "keymap.yscale", "keymap.xscale",
           "keymap.grid", "keymap.home", "keymap.fullscreen", "keymap.pan", "keymap.zoom",
           "keymap.forward", "keymap.copy"):
    if _k in matplotlib.rcParams:
        matplotlib.rcParams[_k] = []


def hhmmss(t):
    return time.strftime("%H:%M:%S", time.localtime(t))


class Dashboard:
    def __init__(self, app, clock, source_text, notifier, snapshot_folder="snapshots",
                 refresh_ms=250, graph_seconds=60, is_sim=False, on_quit=None):
        self.app, self.clock, self.source_text = app, clock, source_text
        self.notifier, self.snapshot_folder = notifier, snapshot_folder
        self.refresh_ms, self.graph_seconds, self.is_sim = refresh_ms, graph_seconds, is_sim
        self.on_quit = on_quit
        self.closed = False
        app.snapshot_fn = self.snapshot
        self._build()

    # ------------------------------------------------------------- layout
    def _build(self):
        plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
        self.fig = fig = plt.figure(figsize=(14, 8), facecolor=BG)
        try:
            fig.canvas.manager.set_window_title("WiFi Radar")
        except Exception:
            pass

        # header
        fig.text(0.025, 0.952, "WiFi Radar", color=TEXT, fontsize=22, fontweight="bold")
        fig.text(0.168, 0.957, "camera-free motion sensing  ·  ESP32 + ESPectre (Wi-Fi CSI)  ·  rule-based DSS",
                 color=MUTED, fontsize=10.5)
        self.t_source = fig.text(0.975, 0.962, "", color=MUTED, fontsize=10, ha="right")
        self.t_armed = fig.text(0.975, 0.928, "", fontsize=12, ha="right", fontweight="bold",
                                bbox=dict(boxstyle="round,pad=0.35", fc="#334155", ec="none"))

        # score graph
        ax = self.ax = fig.add_axes([0.055, 0.445, 0.58, 0.435], facecolor=PANEL)
        ax.set_xlim(-self.graph_seconds, 0)
        ax.set_ylim(0, 1.05)
        ax.set_xlabel("seconds ago", color=MUTED)
        ax.set_ylabel("motion score", color=MUTED)
        ax.set_title("Motion score from the Wi-Fi signal (CSI)", color=TEXT, loc="left", fontsize=12, pad=8)
        ax.tick_params(colors=MUTED)
        ax.grid(True, color=GRID, lw=0.6)
        for s in ax.spines.values():
            s.set_color(GRID)
        self.line, = ax.plot([], [], color=CYAN, lw=1.8, label="motion score")
        self.thr_line = ax.axhline(0.5, color=ORANGE, lw=1.5, ls="--", label="threshold")
        self.thr_text = ax.text(-self.graph_seconds + 0.8, 0.52, "", color=ORANGE, fontsize=9)
        self.spans = []
        self.score_text = ax.text(-0.8, 0.98, "", color=TEXT, fontsize=13, ha="right", va="top",
                                  fontweight="bold")
        self.nodata_text = ax.text(-self.graph_seconds / 2, 0.75, "", color="#facc15", fontsize=15,
                                   ha="center", va="center", fontweight="bold", zorder=6,
                                   bbox=dict(boxstyle="round,pad=0.4", fc=BG, ec="#facc15", alpha=0.9))
        ax.plot([], [], color="#ef4444", lw=8, alpha=0.35, label="board says MOTION")
        leg = ax.legend(loc="upper left", fontsize=8.5, facecolor=PANEL, edgecolor=GRID, labelcolor=TEXT)
        leg.set_zorder(5)

        # risk bar
        rx = self.rx = fig.add_axes([0.055, 0.285, 0.58, 0.045], facecolor=PANEL)
        rx.set_xlim(0, 100)
        rx.set_ylim(0, 1)
        rx.set_yticks([])
        rx.tick_params(colors=MUTED, labelsize=8)
        for s in rx.spines.values():
            s.set_color(GRID)
        for x0, x1, c in ((0, 40, "#14532d"), (40, 65, "#713f12"), (65, 100, "#7f1d1d")):
            rx.add_patch(Rectangle((x0, 0), x1 - x0, 1, color=c, alpha=0.35, lw=0))
        self.risk_bars = {}
        for name, color in RISK_COLOR.items():
            self.risk_bars[name] = rx.add_patch(Rectangle((0, 0.18), 0, 0.64, color=color, lw=0))
        self.t_risk = fig.text(0.055, 0.343, "", color=TEXT, fontsize=11.5, fontweight="bold")
        self.t_risk_parts = fig.text(0.635, 0.343, "", color=MUTED, fontsize=8.5, ha="right")

        # event log
        fig.text(0.055, 0.235, "Recent decisions", color=TEXT, fontsize=11, fontweight="bold")
        self.t_events = fig.text(0.055, 0.222, "", color=MUTED, fontsize=9.2, va="top",
                                 family="DejaVu Sans Mono", linespacing=1.45)

        # decision card (right)
        cx = self.cx = fig.add_axes([0.665, 0.405, 0.31, 0.475])
        cx.set_axis_off()
        cx.set_xlim(0, 1)
        cx.set_ylim(0, 1)
        self.card = cx.add_patch(FancyBboxPatch((0.0, 0.0), 1, 1, boxstyle="round,pad=0,rounding_size=0.04",
                                                fc=LEVEL_COLOR["OK"], ec="none", transform=cx.transAxes))
        self.t_level = cx.text(0.06, 0.92, "", color="white", fontsize=12, fontweight="bold", va="top", alpha=0.9)
        self.t_title = cx.text(0.06, 0.83, "", color="white", fontsize=24, fontweight="bold", va="top")
        self.t_advice = cx.text(0.06, 0.66, "", color="white", fontsize=12.5, va="top", linespacing=1.3)
        self.t_why_h = cx.text(0.06, 0.47, "Why (explanation):", color="white", fontsize=10.5,
                               fontweight="bold", va="top", alpha=0.9)
        self.t_why = cx.text(0.06, 0.40, "", color="white", fontsize=10, va="top", linespacing=1.35)

        # facts (right, below card)
        fig.text(0.665, 0.345, "Facts the rules use", color=TEXT, fontsize=11, fontweight="bold")
        self.t_facts = fig.text(0.665, 0.325, "", color=TEXT, fontsize=9.6, va="top",
                                family="DejaVu Sans Mono", linespacing=1.5)

        # footer
        keys = "a arm/disarm   s snapshot   t Telegram test   c recalibrate   " + \
               ("m simulate a walk   " if self.is_sim else "") + "q quit"
        fig.text(0.025, 0.018, keys, color=MUTED, fontsize=9.5,
                 bbox=dict(boxstyle="round,pad=0.4", fc=PANEL, ec=GRID))
        self.t_msg = fig.text(0.975, 0.018, "", color="#facc15", fontsize=9.5, ha="right")

        fig.canvas.mpl_connect("key_press_event", self._on_key)
        fig.canvas.mpl_connect("close_event", self._on_close)

    # ------------------------------------------------------------ drawing
    def render(self, now):
        app, st = self.app, self.app.state
        if st is None:
            return
        f = st.facts

        # header
        self.t_source.set_text(f"{self.source_text}   {hhmmss(now)}")
        if app.armed:
            self.t_armed.set_text("ARMED")
            self.t_armed.get_bbox_patch().set_facecolor("#b91c1c")
        else:
            self.t_armed.set_text("DISARMED")
            self.t_armed.get_bbox_patch().set_facecolor("#334155")
        self.t_armed.set_color("white")

        # graph: gaps > 1 s are drawn as breaks (no data)
        xs, ys, prev = [], [], None
        for t, s, thr, state in app.history:
            if prev is not None and t - prev > 1.0:
                xs.append(float("nan"))
                ys.append(float("nan"))
            xs.append(t - now)
            ys.append(s)
            prev = t
        self.line.set_data(xs, ys)
        thr = f["threshold"]
        self.thr_line.set_ydata([thr, thr])
        self.thr_text.set_position((-self.graph_seconds + 0.8, thr + 0.02))
        self.thr_text.set_text(f"threshold {thr:.2f}")
        for sp in self.spans:
            sp.remove()
        self.spans = []
        start = None
        hist = list(app.history)
        for i, (t, s, _, state) in enumerate(hist):
            gap = i > 0 and t - hist[i - 1][0] > 1.0
            if start is not None and (state != "motion" or gap):
                self.spans.append(self.ax.axvspan(start - now, hist[i - 1][0] - now, color="#ef4444", alpha=0.25, lw=0))
                start = None
            if state == "motion" and start is None:
                start = t
        if start is not None:
            self.spans.append(self.ax.axvspan(start - now, hist[-1][0] - now, color="#ef4444", alpha=0.25, lw=0))
        if f["sensor_ok"]:
            self.score_text.set_text(f"{f['score']:.2f}  {'MOTION' if f['motion_now'] else 'idle'}")
            self.score_text.set_color("#fca5a5" if f["motion_now"] else TEXT)
            self.nodata_text.set_text("")
            self.nodata_text.set_visible(False)
        else:
            self.score_text.set_text("")
            self.nodata_text.set_visible(True)
            self.nodata_text.set_text("calibrating..." if app.sensor == "calibrating"
                                      else f"NO DATA for {f['data_age']:.0f} s")

        # risk bar (stacked contributions of each criterion)
        x = 0.0
        for name, bar in self.risk_bars.items():
            w = st.risk_parts.get(name, 0.0)
            bar.set_x(x)
            bar.set_width(w)
            x += w
        self.t_risk.set_text(f"Risk {st.risk}/100  {st.risk_label}   (Weighted Sum Model)")
        self.t_risk.set_color({"LOW": "#86efac", "MEDIUM": "#fcd34d", "HIGH": "#fca5a5"}[st.risk_label])
        parts = [f"{k} {v:.0f}" for k, v in st.risk_parts.items() if v > 0.05]
        self.t_risk_parts.set_text("  +  ".join(parts) if parts else "all criteria 0")

        # recent decisions
        lines = [f"{hhmmss(t)}  {d.level:7} {d.rule:3} {d.title}  (risk {risk})"
                 for t, d, risk in list(app.events)[-6:]][::-1]
        self.t_events.set_text("\n".join(lines))

        # decision card
        d = st.decision
        self.card.set_facecolor(LEVEL_COLOR[d.level])
        self.t_level.set_text(f"{d.level}   ·   rule {d.rule}")
        self.t_title.set_text(d.title)
        self.t_advice.set_text("\n".join(textwrap.wrap("→ " + d.advice, 34)))
        why = []
        for r in d.reasons[:4]:
            why += textwrap.wrap("• " + r, 44, subsequent_indent="   ")
        self.t_why.set_text("\n".join(why[:9]))

        # facts
        status = self.app.source.status(now)
        label, prob = app.label
        facts = [
            f"connection   {status.get('message', '')[:38]}",
            f"detector     {status.get('detector', '?')}",
            f"motion for   {f['motion_s']:5.1f} s   (R1 after {app.engine.intruder_after} s)",
            f"quiet for    {f['quiet_s']:5.0f} s   (R2 after {app.engine.empty_after:.0f} s)",
            f"still clues  {f['still_s']:5.0f} s   (R5 after {app.engine.still_after:.0f} s)",
            f"avg score    {f['mean_score']:5.2f}   (last {app.engine.presence_window:.0f} s)",
        ]
        if app.classifier:
            sim = " SIM-trained" if app.classifier.simulated else ""
            facts.append(f"classifier   {label or '...'} ({prob:.0%}){sim}")
        self.t_facts.set_text("\n".join(facts))

        # last message
        if app.messages:
            t_msg, msg = app.messages[-1]
            self.t_msg.set_text(msg[:110] if now - t_msg < 12 else "")

    # ------------------------------------------------------------- actions
    def snapshot(self, tag="snapshot"):
        os.makedirs(self.snapshot_folder, exist_ok=True)
        path = os.path.join(self.snapshot_folder, f"{tag}_{time.strftime('%Y%m%d_%H%M%S')}.png")
        self.render(self.clock())
        self.fig.savefig(path, dpi=110, facecolor=self.fig.get_facecolor())
        return path

    def _on_key(self, event):
        now = self.clock()
        key = (event.key or "").lower()
        if key == "a":
            self.app.toggle_armed(now)
        elif key == "s":
            path = self.snapshot()
            self.app.logger.note(now, "snapshot " + path)
            self.app.say(f"snapshot saved: {path}", now)
        elif key == "t":
            why = self.notifier.problem()
            self.app.say("Telegram test sent..." if why is None else "Telegram: " + why, now)
            if why is None:
                self.notifier.test()
        elif key == "c":
            self.app.say(self.app.source.recalibrate(now), now)
        elif key == "m" and self.is_sim:
            self.app.source.inject(now, "walk", 6)
            self.app.say("simulator: someone walks through the room for 6 s", now)
        elif key == "q":
            plt.close(self.fig)

    def _on_close(self, event):
        if not self.closed:
            self.closed = True
            if self.on_quit:
                self.on_quit()

    def _tick(self):
        if self.closed:
            return
        now = self.clock()
        self.app.step(now)
        self.render(now)
        self.fig.canvas.draw_idle()

    def run(self):
        self.timer = self.fig.canvas.new_timer(interval=self.refresh_ms)
        self.timer.add_callback(self._tick)
        self.timer.start()
        plt.show()
