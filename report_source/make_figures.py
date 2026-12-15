"""
make_figures.py - regenerates every chart and screenshot used in the report.

    python report_source/make_figures.py

1. csi_illustration.png  a SYNTHETIC CSI "image" (subcarriers x time) for empty / walking / still,
                         from a simple multipath model, plus the motion score it gives
2. session_*.png         the 4-minute SIMULATED demo story run through the real app code
3. dash_*.png            dashboard frames at three moments of that story
4. classifier_*.png      the classifier charts (SIMULATED unless you recorded real data)

After you record real data, run this again: it picks up charts/classifier/ (real) if present.
"""

import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "report_source", "figures")
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import config  # noqa: E402


def csi_illustration():
    """Toy multipath model: H_k(t) = static paths + one path reflected by the person."""
    rng = np.random.default_rng(3)
    fs, seconds, n_sc = 100, 10, 52
    t = np.arange(fs * seconds) / fs
    f_k = 2.412e9 + (np.arange(n_sc) - 26) * 312.5e3          # subcarrier frequencies (Hz)
    c = 3e8
    static_d = np.array([4.0, 6.3, 9.1, 12.4])                  # path lengths of walls/furniture (m)
    static_a = np.array([1.0, 0.55, 0.35, 0.25])
    H_static = (static_a[None, :] * np.exp(-2j * np.pi * f_k[:, None] * static_d[None, :] / c)).sum(1)

    def amp(person_d, person_a):
        H = H_static[:, None] + person_a * np.exp(-2j * np.pi * f_k[:, None] * person_d[None, :] / c)
        A = np.abs(H) * (1 + 0.012 * rng.standard_normal(H.shape))      # receiver noise
        return A

    empty = amp(np.full_like(t, 5.0), 0.0)
    walk_d = 18.0 + 0.6 * np.sin(2 * np.pi * t / 8.0) + 0.5 * t / seconds  # walking to and fro (path via a wall)
    walking = amp(walk_d, 0.45)
    still_d = 5.6 + 0.004 * np.sin(2 * np.pi * 0.25 * t)               # breathing: ~4 mm
    still = amp(still_d, 0.40)

    def motion_score(A, win=fs):
        sc = A[np.linspace(6, 45, 12).astype(int)]                     # 12 subcarriers, like ESPectre
        cv = sc.std(0) / sc.mean(0)                                     # spatial turbulence per packet
        out = np.array([cv[max(0, i - win):i + 1].std() for i in range(len(cv))])
        return out

    scores = [motion_score(x) for x in (empty, walking, still)]
    norm = max(s.max() for s in scores)
    fig = plt.figure(figsize=(11, 5.6))
    gs = fig.add_gridspec(2, 3, height_ratios=[2.2, 1], hspace=0.38, wspace=0.12)
    titles = ["Empty room", "Person walking", "Person sitting still (breathing)"]
    for i, (A, title) in enumerate(zip((empty, walking, still), titles)):
        ax = fig.add_subplot(gs[0, i])
        ax.imshow(A, aspect="auto", origin="lower", cmap="viridis", extent=[0, seconds, 0, n_sc],
                  vmin=np.percentile(empty, 1), vmax=np.percentile(walking, 99.5))
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel("time (s)")
        if i == 0:
            ax.set_ylabel("subcarrier (52 in a 20 MHz channel)")
        else:
            ax.set_yticks([])
        bx = fig.add_subplot(gs[1, i])
        bx.plot(t, scores[i] / norm, color="#0284c7", lw=1.2)
        bx.axhline(0.3, ls="--", color="#ea580c", lw=1.2)
        bx.set_ylim(0, 1.05)
        bx.set_xlabel("time (s)")
        if i == 0:
            bx.set_ylabel("motion score")
            bx.text(0.2, 0.34, "threshold", color="#ea580c", fontsize=8)
        else:
            bx.set_yticks([])
        bx.grid(alpha=0.3)
    fig.suptitle("ILLUSTRATION (synthetic, not measured): the CSI 'image' and the motion score it produces",
                 fontsize=11.5, color="#b91c1c", x=0.01, ha="left", fontweight="bold")
    fig.savefig(os.path.join(FIG, "csi_illustration.png"), dpi=160, bbox_inches="tight")
    plt.close(fig)


def demo_session():
    """Run the SIMULATED demo story through the real app (fast), then chart it."""
    import plot_session
    import wifi_radar
    from dashboard import Dashboard

    tmp = os.path.join(ROOT, "report_source", "_tmp_logs")
    shutil.rmtree(tmp, ignore_errors=True)
    config.LOG_FOLDER, config.CHARTS_FOLDER, config.USE_CLASSIFIER = tmp, tmp, True
    args = wifi_radar.parse_args(["--sim", "--scenario", "demo", "--demo", "--no-gui", "--seed", "7"])
    app, text, t0 = wifi_radar.build(args, log=lambda m: None)
    now = [t0]
    dash = Dashboard(app, lambda: now[0], text, app.notifier, tmp, is_sim=True)
    shots = {157: "dash_intruder", 75: "dash_stillness", 182: "dash_sensor_fault", 25: "dash_activity"}
    while now[0] - t0 < app.source.duration:
        now[0] += 0.25
        app.step(now[0])
        k = round(now[0] - t0, 2)
        if k in shots:
            dash.clock = lambda: now[0]
            p = dash.snapshot(tag=shots[k])
            shutil.copy(p, os.path.join(FIG, shots[k] + ".png"))
    app.logger.close()
    plt.close("all")
    p1, p2 = plot_session.main(app.logger.session_path)
    shutil.copy(p1, os.path.join(FIG, "session_overview.png"))
    shutil.copy(p2, os.path.join(FIG, "decision_time.png"))
    shutil.copy(app.logger.events_path, os.path.join(FIG, "demo_events.csv"))
    shutil.rmtree(tmp, ignore_errors=True)


def classifier_charts():
    real = os.path.join(config.CHARTS_FOLDER, "classifier")
    sim = os.path.join(config.CHARTS_FOLDER, "classifier_simulated")
    if not os.path.exists(os.path.join(sim, "confusion_matrix.png")):
        import train_classifier
        train_classifier.main(["--simulate"])
    for name in ("confusion_matrix", "feature_space", "feature_importance"):
        shutil.copy(os.path.join(sim, name + ".png"), os.path.join(FIG, f"classifier_{name}_sim.png"))
        if os.path.exists(os.path.join(real, name + ".png")):
            shutil.copy(os.path.join(real, name + ".png"), os.path.join(FIG, f"classifier_{name}_real.png"))
    shutil.copy(os.path.join(sim, "metrics.json"), os.path.join(FIG, "classifier_metrics_sim.json"))
    if os.path.exists(os.path.join(real, "metrics.json")):
        shutil.copy(os.path.join(real, "metrics.json"), os.path.join(FIG, "classifier_metrics_real.json"))


def real_session(path=None):
    """Chart a REAL session log (default: the newest live one) for the report."""
    import csv
    import glob
    import plot_session
    if path is None:
        live = [f for f in sorted(glob.glob(os.path.join(config.LOG_FOLDER, "session_*.csv")))
                if next(csv.DictReader(open(f)), {}).get("source") == "live"]
        if not live:
            print("no real session log yet")
            return
        path = live[-1]
    p1, p2 = plot_session.main(path)
    shutil.copy(p1, os.path.join(FIG, "session_overview_real.png"))
    shutil.copy(p2, os.path.join(FIG, "decision_time_real.png"))


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    jobs = {"csi": csi_illustration, "classifier": classifier_charts, "demo": demo_session, "real": real_session}
    for name in sys.argv[1:] or jobs:          # e.g.  python make_figures.py csi
        jobs[name]()
    print("figures written to", FIG)
