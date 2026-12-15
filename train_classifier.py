"""
train_classifier.py - the optional pattern-recognition extra: empty / still / walking.

1) Record about 2 minutes of each class with the real board (one command each):
       python wifi_radar.py --record empty   --duration 120     (leave the room)
       python wifi_radar.py --record still   --duration 120     (sit still, breathe normally)
       python wifi_radar.py --record walking --duration 120     (walk around)
   Repeat on another day or in another room if you can: more variety = more honest results.
2) Train and evaluate:
       python train_classifier.py
3) Restart wifi_radar.py: the dashboard shows the classifier's answer and R5 uses "still".

No board yet?  python train_classifier.py --simulate   does the same with SIMULATED
recordings (results are marked SIMULATED; never present them as real).

Method (classic pattern recognition):
    signal (score every 250 ms) -> 3 s sliding windows (step 1 s) -> 10 features
    -> Random Forest (200 small decision trees that vote) -> class
Evaluation: each recording is split IN TIME - the first 70% trains, the last 30% tests -
so the test windows never overlap the training windows. We compare with what
ESPectre alone can say (motion -> "walking", idle -> "empty"; it has no "still").
"""

import argparse
import csv
import glob
import json
import os
import pickle
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix  # noqa: E402

import config  # noqa: E402
from activity_classifier import FEATURES, sliding_windows  # noqa: E402
from portable import fix_console  # noqa: E402

CLASSES = ["empty", "still", "walking"]
SIM_FOLDER = os.path.join(config.RECORDINGS_FOLDER, "simulated")
TRAIN_SHARE = 0.7


def make_simulated_recordings(seconds=180):
    """Three SIMULATED recordings per class, with different signal strengths."""
    from simulator import STEP_S, SimSource
    os.makedirs(SIM_FOLDER, exist_ok=True)
    kinds = {"empty": "empty", "still": "still", "walking": "walk"}
    for label, kind in kinds.items():
        for i, gain in enumerate((0.8, 1.0, 1.2)):
            src = SimSource.steady(kind, threshold=config.SIM_THRESHOLD, seed=100 + 10 * i + len(label),
                                   start_time=0.0, gain=gain)
            path = os.path.join(SIM_FOLDER, f"{label}_sim{i + 1}.csv")
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["t", "source", "label", "state", "score", "threshold"])
                for r in src.poll(seconds - STEP_S):
                    w.writerow([f"{r.t:.3f}", "sim", label, r.state, r.score, r.threshold])
    print(f"Wrote SIMULATED recordings to {SIM_FOLDER}")


def load_recordings(folder):
    files = sorted(glob.glob(os.path.join(folder, "*.csv")))
    recs = []
    for path in files:
        with open(path, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r.get("score")]
        if not rows:
            continue
        label = rows[0].get("label") or os.path.basename(path).split("_")[0]
        if label not in CLASSES:
            print(f"  skipping {path}: label '{label}' is not one of {CLASSES}")
            continue
        recs.append(dict(path=path, label=label, simulated=rows[0].get("source") == "sim",
                         t=[float(r["t"]) for r in rows], score=[float(r["score"]) for r in rows],
                         state=[r["state"] for r in rows], thr=np.array([float(r["threshold"]) for r in rows])))
    return recs


def build_dataset(recs, window_s):
    X_tr, y_tr, X_te, y_te = [], [], [], []
    for rec in recs:
        starts, rows = sliding_windows(rec["t"], rec["score"], rec["state"], rec["thr"], window_s)
        if not rows:
            continue
        split = rec["t"][0] + TRAIN_SHARE * (rec["t"][-1] - rec["t"][0])
        for s, row in zip(starts, rows):
            if s + window_s <= split:
                X_tr.append(row)
                y_tr.append(rec["label"])
            elif s >= split:                      # windows across the split are dropped
                X_te.append(row)
                y_te.append(rec["label"])
    return np.array(X_tr), np.array(y_tr), np.array(X_te), np.array(y_te)


def espectre_only(X):
    """What the board alone tells us: motion -> walking, idle -> empty (no 'still' class)."""
    i = FEATURES.index("motion_fraction")
    return np.where(X[:, i] >= 0.5, "walking", "empty")


def plot_confusions(y_true, preds, titles, path, tag):
    fig, axes = plt.subplots(1, len(preds), figsize=(5.2 * len(preds), 4.6))
    for ax, pred, title in zip(np.atleast_1d(axes), preds, titles):
        cm = confusion_matrix(y_true, pred, labels=CLASSES)
        share = cm / np.maximum(cm.sum(axis=1, keepdims=True), 1)
        ax.imshow(share, cmap="Blues", vmin=0, vmax=1)
        for i in range(len(CLASSES)):
            for j in range(len(CLASSES)):
                ax.text(j, i, f"{cm[i, j]}\n{share[i, j]:.0%}", ha="center", va="center",
                        color="white" if share[i, j] > 0.55 else "#0f172a", fontsize=11)
        ax.set_xticks(range(3), CLASSES)
        ax.set_yticks(range(3), CLASSES)
        ax.set_xlabel("predicted")
        ax.set_ylabel("true")
        ax.set_title(f"{title}\naccuracy {accuracy_score(y_true, pred):.0%}", fontsize=11)
    fig.suptitle(f"Confusion matrices on the test windows  ·  {tag}", fontweight="bold",
                 color="#b91c1c" if "SIMULATED" in tag else "#0f172a")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_features(X, y, model, out_dir, tag):
    order = np.argsort(model.feature_importances_)
    fig, ax = plt.subplots(figsize=(6.4, 4))
    ax.barh([FEATURES[i] for i in order], model.feature_importances_[order], color="#0284c7")
    ax.set_xlabel("importance (how much the forest relies on it)")
    ax.set_title(f"Which features matter  ·  {tag}", fontsize=10.5, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "feature_importance.png"), dpi=150)
    plt.close(fig)

    colors = {"empty": "#94a3b8", "still": "#7c3aed", "walking": "#db2777"}
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    a, b = FEATURES.index("mean"), FEATURES.index("std")
    for c in CLASSES:
        m = y == c
        ax.scatter(X[m, a], X[m, b], s=12, alpha=0.6, color=colors[c], label=c)
    ax.set_xlabel("mean score in the window")
    ax.set_ylabel("std of the score in the window")
    ax.set_title(f"Each dot = one 3 s window  ·  {tag}", fontsize=10.5, loc="left")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "feature_space.png"), dpi=150)
    plt.close(fig)


def train_and_save(recs, out_dir, model_file, window_s=None, extra=None, verbose=True):
    """Train the Random Forest on `recs`, write charts + metrics.json to out_dir and the model
    to model_file. Used by this script AND by train_environment.py. Returns the metrics dict."""
    window_s = window_s or config.CLASSIFIER_WINDOW_S
    simulated = all(r["simulated"] for r in recs)
    tag = "SIMULATED DATA" if simulated else "real recordings"
    X_tr, y_tr, X_te, y_te = build_dataset(recs, window_s)
    if verbose:
        print(f"{len(recs)} recordings ({tag}): {len(X_tr)} training windows, {len(X_te)} test windows")
    if len(X_tr) == 0 or len(X_te) == 0 or len(set(y_tr)) < len(CLASSES):
        raise ValueError("not enough data: record at least ~60 s of each class (empty, still, walking)")

    model = RandomForestClassifier(n_estimators=200, max_depth=8, class_weight="balanced", random_state=0)
    model.fit(X_tr, y_tr)
    pred = model.predict(X_te)
    base = espectre_only(X_te)

    os.makedirs(out_dir, exist_ok=True)
    plot_confusions(y_te, [base, pred], ["ESPectre alone (motion/idle)", "Our Random Forest (3 classes)"],
                    os.path.join(out_dir, "confusion_matrix.png"), tag)
    plot_features(np.vstack([X_tr, X_te]), np.concatenate([y_tr, y_te]), model, out_dir, tag)

    report = classification_report(y_te, pred, labels=CLASSES, zero_division=0, output_dict=True)
    metrics = {"data": tag, "recordings": [os.path.relpath(r["path"]).replace(os.sep, "/") for r in recs],
               "window_s": window_s, "train_windows": len(X_tr), "test_windows": len(X_te),
               "accuracy_random_forest": accuracy_score(y_te, pred),
               "accuracy_espectre_alone": accuracy_score(y_te, base),
               "per_class": {c: {k: round(report[c][k], 3) for k in ("precision", "recall", "f1-score")}
                             for c in CLASSES}}
    metrics.update(extra or {})
    with open(os.path.join(out_dir, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    folder = os.path.dirname(model_file)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(model_file, "wb") as f:
        pickle.dump({"model": model, "classes": CLASSES, "window_s": window_s, "features": FEATURES,
                     "simulated": simulated, "trained_on": metrics["recordings"]}, f)

    if verbose:
        print(classification_report(y_te, pred, labels=CLASSES, zero_division=0))
        print(f"Accuracy: Random Forest {metrics['accuracy_random_forest']:.1%}  vs  "
              f"ESPectre alone {metrics['accuracy_espectre_alone']:.1%}   ({tag})")
        print(f"Charts in {out_dir}   model saved to {model_file}")
    return metrics


def main(argv=None):
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    fix_console()
    ap = argparse.ArgumentParser(description="Train the empty/still/walking classifier")
    ap.add_argument("--simulate", action="store_true", help="use SIMULATED recordings (no board needed)")
    args = ap.parse_args(argv)

    folder = SIM_FOLDER if args.simulate else config.RECORDINGS_FOLDER
    if args.simulate and not glob.glob(os.path.join(SIM_FOLDER, "*.csv")):
        make_simulated_recordings()
    recs = load_recordings(folder)
    have = sorted({r["label"] for r in recs})
    if have != CLASSES:
        sys.exit(f"Need recordings of all three classes {CLASSES} in {folder}, found {have or 'none'}.\n"
                 "Record them with:  python record_all.py   (or: python wifi_radar.py --record empty --duration 120)\n"
                 "or try the simulated version:  python train_classifier.py --simulate\n"
                 "For a NEW room use:  python train_environment.py ROOM_NAME")
    simulated = all(r["simulated"] for r in recs)
    out_dir = os.path.join(config.CHARTS_FOLDER, "classifier" + ("_simulated" if simulated else ""))
    model_file = config.SIM_CLASSIFIER_FILE if simulated else config.CLASSIFIER_FILE   # never overwrite a real model
    try:
        train_and_save(recs, out_dir, model_file)
    except ValueError as e:
        sys.exit(str(e))
    if simulated:
        print("NOTE: trained on SIMULATED data. The live app ignores this model with the real board;\n"
              "      record real data and run  python train_classifier.py  again.")


if __name__ == "__main__":
    main()
