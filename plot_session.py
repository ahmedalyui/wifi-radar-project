"""
plot_session.py - charts for the report from one session log.

    python plot_session.py                         the newest logs/session_*.csv
    python plot_session.py logs/session_X.csv      a specific session

Writes into charts/<session name>/:
    session_overview.png   motion score + threshold, DSS decisions, risk score over time
    decision_time.png      how long each decision was shown, and how often it started
and prints a short summary. Simulated sessions are stamped "SIMULATED DATA".
"""

import csv
import glob
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import config  # noqa: E402

LEVEL_COLOR = {"OK": "#16a34a", "INFO": "#2563eb", "WARNING": "#d97706", "ALERT": "#dc2626"}
TRUTH_COLOR = {"empty": "#cbd5e1", "walk": "#f472b6", "still": "#a78bfa", "fidget": "#fb923c",
               "loss": "#facc15"}


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        sys.exit(f"{path} is empty (did the session run for a few seconds?)")
    t0 = float(rows[0]["t"])
    for r in rows:
        r["x"] = float(r["t"]) - t0
    return rows


def spans(rows, key, value_fn):
    """Group consecutive rows with the same value: [(x0, x1, value), ...]."""
    out, start, cur = [], None, None
    for r in rows:
        v = value_fn(r)
        if v != cur:
            if cur is not None:
                out.append((start, r["x"], cur))
            start, cur = r["x"], v
    if cur is not None:
        out.append((start, rows[-1]["x"], cur))
    return out


def main(path=None):
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    if path is None:
        files = sorted(glob.glob(os.path.join(config.LOG_FOLDER, "session_*.csv")))
        if not files:
            sys.exit("No session logs yet. Run  python wifi_radar.py --sim  first.")
        path = files[-1]
    rows = load(path)
    name = os.path.splitext(os.path.basename(path))[0]
    out_dir = os.path.join(config.CHARTS_FOLDER, name)
    os.makedirs(out_dir, exist_ok=True)
    simulated = rows[0]["source"] == "sim"
    tag = "SIMULATED DATA" if simulated else "real ESP32 data"

    data = [r for r in rows if r["score"] != ""]
    xs = [r["x"] for r in data]
    ys = [float(r["score"]) for r in data]
    # break the line where data is missing
    lx, ly = [], []
    for i, (x, y) in enumerate(zip(xs, ys)):
        if i and x - xs[i - 1] > 1.0:
            lx.append(float("nan"))
            ly.append(float("nan"))
        lx.append(x)
        ly.append(y)
    duration = rows[-1]["x"]

    fig, (a1, a2, a3) = plt.subplots(3, 1, figsize=(12, 7.2), sharex=True,
                                     gridspec_kw={"height_ratios": [3.2, 0.9, 1.6]})
    fig.suptitle(f"WiFi Radar session {name.replace('session_', '')}  ·  {tag}",
                 fontsize=13, fontweight="bold", x=0.01, ha="left",
                 color="#b91c1c" if simulated else "#0f172a")

    # 1) score, threshold, motion and armed periods
    for x0, x1, v in spans(data, "state", lambda r: r["state"]):
        if v == "motion":
            a1.axvspan(x0, x1, color="#ef4444", alpha=0.18, lw=0)
    for x0, x1, v in spans(rows, "armed", lambda r: r["armed"]):
        if v == "1":
            a1.axvspan(x0, x1, ymin=0.965, ymax=1.0, color="#7c3aed", lw=0)
    a1.plot(lx, ly, color="#0284c7", lw=1.1, label="motion score")
    a1.plot([r["x"] for r in rows], [float(r["threshold"]) for r in rows], "--", color="#ea580c",
            lw=1.3, label="threshold")
    if simulated and rows[0]["truth"]:
        for x0, x1, v in spans(rows, "truth", lambda r: r["truth"]):
            a1.axvspan(x0, x1, ymin=0, ymax=0.035, color=TRUTH_COLOR.get(v, "#94a3b8"), lw=0)
    a1.set_ylim(0, 1.05)
    a1.set_ylabel("motion score")
    handles = a1.get_legend_handles_labels()[0] + [
        Patch(color="#ef4444", alpha=0.25, label="board says MOTION"),
        Patch(color="#7c3aed", label="ARMED (top strip)")]
    if simulated:
        handles += [Patch(color=TRUTH_COLOR[k], label=f"truth: {k}") for k in ("empty", "walk", "still", "loss")]
    a1.legend(handles=handles, loc="upper left", fontsize=7.5, ncol=4, framealpha=0.9)
    a1.grid(alpha=0.3)

    # 2) DSS decision strip
    for x0, x1, (lvl, rule) in spans(rows, "level", lambda r: (r["level"], r["rule"])):
        a2.axvspan(x0, x1, fc=LEVEL_COLOR.get(lvl, "#94a3b8"), alpha=0.85, ec="white", lw=1.2)
        if x1 - x0 > duration * 0.025 and rule != "--":
            a2.text((x0 + x1) / 2, 0.5, rule, ha="center", va="center", color="white",
                    fontsize=8.5, fontweight="bold")
    a2.set_yticks([])
    a2.set_ylabel("DSS", rotation=0, labelpad=18, va="center")
    a2.legend(handles=[Patch(color=c, label=k) for k, c in LEVEL_COLOR.items()], loc="lower right",
              fontsize=7.5, ncol=4, bbox_to_anchor=(1.0, 1.0), frameon=False, borderaxespad=0.2)

    # 3) risk
    rx = [r["x"] for r in rows]
    ry = [int(r["risk"]) for r in rows]
    a3.axhspan(0, config.RISK_MEDIUM_FROM, color="#16a34a", alpha=0.08)
    a3.axhspan(config.RISK_MEDIUM_FROM, config.RISK_HIGH_FROM, color="#d97706", alpha=0.1)
    a3.axhspan(config.RISK_HIGH_FROM, 100, color="#dc2626", alpha=0.1)
    a3.step(rx, ry, where="post", color="#0f172a", lw=1.2)
    a3.set_ylim(0, 100)
    a3.set_ylabel("risk (WSM)")
    a3.set_xlabel("seconds since start")
    a3.grid(alpha=0.3)
    a3.set_xlim(0, duration)
    fig.tight_layout()
    p1 = os.path.join(out_dir, "session_overview.png")
    fig.savefig(p1, dpi=150)
    plt.close(fig)

    # time spent in each decision
    spent, starts = {}, {}
    for x0, x1, (lvl, rule, title) in spans(rows, "title", lambda r: (r["level"], r["rule"], r["title"])):
        key = f"{rule} {title}" if rule != "--" else title
        spent[key] = spent.get(key, 0) + (x1 - x0)
        starts[key] = starts.get(key, 0) + 1
        LEVEL_COLOR.setdefault(key, LEVEL_COLOR.get(lvl))
    keys = sorted(spent, key=lambda k: -spent[k])
    fig, ax = plt.subplots(figsize=(8, 0.5 + 0.42 * len(keys)))
    ax.barh(keys[::-1], [spent[k] for k in keys[::-1]], color=[LEVEL_COLOR[k] for k in keys[::-1]])
    for i, k in enumerate(keys[::-1]):
        ax.text(spent[k], i, f"  {spent[k]:.0f} s, started {starts[k]}x", va="center", fontsize=8.5)
    ax.set_xlabel("seconds shown on the dashboard")
    ax.set_title(f"Time spent in each DSS decision  ·  {tag}", fontsize=10.5, loc="left",
                 color="#b91c1c" if simulated else "#0f172a")
    ax.set_xlim(0, max(spent.values()) * 1.35)
    fig.tight_layout()
    p2 = os.path.join(out_dir, "decision_time.png")
    fig.savefig(p2, dpi=150)
    plt.close(fig)

    motion_share = sum(1 for r in data if r["state"] == "motion") / max(1, len(data))
    print(f"{path}: {duration:.0f} s, {len(data)} readings ({tag})")
    print(f"  motion {motion_share:.0%} of readings, max risk {max(ry)}")
    for k in keys:
        print(f"  {k:24} {spent[k]:6.0f} s   started {starts[k]}x")
    print(f"Charts: {p1}\n        {p2}")
    return p1, p2


if __name__ == "__main__":
    from portable import fix_console
    fix_console()
    main(sys.argv[1] if len(sys.argv) > 1 else None)
