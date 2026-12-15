"""
environments.py - one trained "profile" per room (home, classroom, lab, corridor ...).

Why: Wi-Fi reflections depend on the walls, furniture and distances of each room, so the
motion-score levels of "empty", "still person" and "walking" are different in every room.
A model trained at home is weaker in a classroom. An environment profile stores, per room:

    environments/<name>/
        recordings/          labelled CSVs (empty_*.csv, still_*.csv, walking_*.csv)
        model.pkl            the empty/still/walking classifier trained on THIS room
        profile.json         measurements + tuned settings + accuracy (readable text)
        charts/              confusion matrix, features, tuning chart

What gets tuned automatically from the recordings:
    PRESENCE_MIN_RATIO   the R5 "still person" clue: the 10 s average score that best separates
                         a still person from the empty room (chosen by balanced accuracy)
    BOARD_THRESHOLD      only if the EMPTY room shows false motion (> 5 % of readings): the
                         lowest threshold that removes it while still detecting walking

train_environment.py creates profiles; wifi_radar.py --env NAME uses one.
"""

import datetime as _dt
import json
import os
import re

import numpy as np

NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
PROFILE_FILE = "profile.json"
MODEL_FILE = "model.pkl"


def _root(folder=None):
    if folder:
        return folder
    import config
    return config.ENVIRONMENTS_FOLDER


def valid_name(name):
    return bool(name and NAME_RE.match(name))


def env_dir(name, folder=None):
    return os.path.join(_root(folder), name)


def recordings_dir(name, folder=None):
    return os.path.join(env_dir(name, folder), "recordings")


def model_path(name, folder=None):
    return os.path.join(env_dir(name, folder), MODEL_FILE)


def list_envs(folder=None):
    root = _root(folder)
    if not os.path.isdir(root):
        return []
    return sorted(n for n in os.listdir(root)
                  if os.path.exists(os.path.join(root, n, PROFILE_FILE)))


def load_profile(name, folder=None):
    path = os.path.join(env_dir(name, folder), PROFILE_FILE)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_profile(profile, folder=None):
    path = os.path.join(env_dir(profile["name"], folder), PROFILE_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)
    return path


# ------------------------------------------------------------------ analysis
def rolling_means(t, s, window=10.0, step=1.0, min_fill=0.7):
    """Average score over every `window`-second slice (like rule R5 sees it)."""
    t, s = np.asarray(t, float), np.asarray(s, float)
    out, start = [], t[0] if len(t) else 0.0
    while len(t) and start + window <= t[-1] + 1e-9:
        m = (t >= start) & (t < start + window)
        if m.sum() >= min_fill * window / 0.25:
            out.append(float(s[m].mean()))
        start += step
    return out


def best_cut(negatives, positives, min_clean=0.8):
    """The cut c that best separates negatives (< c) from positives (>= c).

    Among the cuts that keep at least `min_clean` of the negatives (empty-room windows) below
    the cut, take the best balanced accuracy, so the empty-room rule R2 keeps working; if no cut
    is that clean, take the best balanced accuracy overall.
    Returns (c, balanced_accuracy, share_of_positives_caught, share_of_negatives_rejected)."""
    neg, pos = np.asarray(negatives, float), np.asarray(positives, float)
    values = np.unique(np.concatenate([neg, pos]))
    cands = (values[:-1] + values[1:]) / 2 if len(values) > 1 else values
    scored = []
    for c in cands:
        tpr, tnr = float(np.mean(pos >= c)), float(np.mean(neg < c))
        scored.append((float(c), (tpr + tnr) / 2, tpr, tnr))
    if not scored:
        return (0.0, 0.0, 0.0, 0.0)
    clean = [x for x in scored if x[3] >= min_clean]
    pool = clean or scored
    # best balanced accuracy; ties -> the cleaner empty room
    return max(pool, key=lambda x: (round(x[1], 9), x[3]))


def analyse(recs, presence_window=10.0, default_ratio=0.05):
    """Measure the room from its labelled recordings and suggest settings.

    recs: list of dicts like train_classifier.load_recordings() returns
          (label, t, score, state, thr). Returns (settings, measurements, notes, curves)."""
    by = {c: [r for r in recs if r["label"] == c] for c in ("empty", "still", "walking")}
    thr = float(np.median(np.concatenate([np.asarray(r["thr"], float) for r in recs])))

    def cat(label, key):
        rs = by[label]
        return np.concatenate([np.asarray(r[key]) for r in rs]) if rs else np.zeros(0)

    sc = {c: cat(c, "score").astype(float) for c in by}
    motion = {c: (cat(c, "state") == "motion") for c in by}
    means = {c: [m for r in by[c] for m in rolling_means(r["t"], r["score"], presence_window)] for c in by}
    seconds = {c: round(sum(r["t"][-1] - r["t"][0] for r in by[c]), 1) for c in by}

    meas = {
        "board_threshold": round(thr, 3),
        "seconds_recorded": seconds,
        "mean_score": {c: round(float(sc[c].mean()), 4) if len(sc[c]) else None for c in by},
        "motion_share": {c: round(float(motion[c].mean()), 3) if len(motion[c]) else None for c in by},
        "empty_false_motion": round(float(motion["empty"].mean()), 3) if len(motion["empty"]) else None,
        "walking_detected": round(float(motion["walking"].mean()), 3) if len(motion["walking"]) else None,
    }
    settings, notes = {"PRESENCE_MIN_RATIO": None, "BOARD_THRESHOLD": None}, []

    # 1) R5 presence clue: separate the 10 s averages of "still" from "empty"
    if means["empty"] and means["still"]:
        cut, bal, caught, clean = best_cut(means["empty"], means["still"])
        meas["presence"] = {"cut_score": round(cut, 4), "balanced_accuracy": round(bal, 3),
                            "still_windows_caught": round(caught, 3), "empty_windows_clean": round(clean, 3)}
        if bal >= 0.65:
            ratio = float(np.clip(cut / thr, 0.01, 0.95))
            settings["PRESENCE_MIN_RATIO"] = round(ratio, 3)
            notes.append(f"Still person vs empty room: a 10 s average >= {cut:.3f} separates them in "
                         f"{bal:.0%} of cases (balanced) -> PRESENCE_MIN_RATIO = {ratio:.3f}.")
        else:
            notes.append(f"A still person barely changes the signal here (best separation {bal:.0%}). "
                         f"Keeping PRESENCE_MIN_RATIO = {default_ratio}; R5 relies on the classifier.")
    else:
        notes.append("No 'empty' or 'still' recording: presence clue not tuned.")

    # 2) Board threshold: only when the EMPTY room shows false motion
    fm = meas["empty_false_motion"]
    if fm is not None and fm > 0.05 and len(sc["walking"]):
        det_now = float(motion["walking"].mean())
        pick = None
        for c in np.arange(round(thr + 0.05, 2), 0.951, 0.05):
            false_c, det_c = float(np.mean(sc["empty"] > c)), float(np.mean(sc["walking"] > c))
            if false_c <= 0.02 and det_c >= 0.8 * det_now:
                pick = (round(float(c), 2), false_c, det_c)
                break
        if pick:
            settings["BOARD_THRESHOLD"] = pick[0]
            notes.append(f"The EMPTY room showed motion in {fm:.0%} of readings. Threshold {pick[0]} "
                         f"cuts that to {pick[1]:.0%} and still sees walking ({pick[2]:.0%} of readings).")
        else:
            notes.append(f"The EMPTY room showed motion in {fm:.0%} of readings and no threshold fixes it "
                         "without missing people: move the board/phone link (e.g. to the corridor or doorway).")
    elif fm is not None:
        notes.append(f"Empty room is quiet (false motion {fm:.0%} of readings): board threshold kept.")

    curves = {"scores": {c: sc[c].tolist() for c in by}, "means": means, "threshold": thr,
              "cut": meas.get("presence", {}).get("cut_score")}
    return settings, meas, notes, curves


def plot_tuning(curves, path, tag):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"empty": "#94a3b8", "still": "#7c3aed", "walking": "#db2777"}
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
    bins = np.linspace(0, 1, 41)
    for c, vals in curves["scores"].items():
        if vals:
            a1.hist(vals, bins=bins, alpha=0.55, color=colors[c], label=c, density=True)
    a1.axvline(curves["threshold"], color="#ea580c", ls="--", label=f"board threshold {curves['threshold']:.2f}")
    a1.set_yscale("log")
    a1.set_xlabel("motion score (one reading)")
    a1.set_ylabel("share (log scale)")
    a1.set_title("Every reading, per class", loc="left", fontsize=10.5)
    a1.legend(fontsize=8)
    top = max([max(v) for v in curves["means"].values() if v] + [0.05])
    bins2 = np.linspace(0, top * 1.05, 40)
    for c in ("empty", "still"):
        if curves["means"][c]:
            a2.hist(curves["means"][c], bins=bins2, alpha=0.6, color=colors[c], label=c)
    if curves.get("cut") is not None:
        a2.axvline(curves["cut"], color="#16a34a", lw=2, label=f"chosen cut {curves['cut']:.3f}")
    a2.set_xlabel("average score over 10 s (what rule R5 looks at)")
    a2.set_ylabel("windows")
    a2.set_title("Still person vs empty room", loc="left", fontsize=10.5)
    a2.legend(fontsize=8)
    fig.suptitle(f"Room tuning  ·  {tag}", fontweight="bold", x=0.01, ha="left",
                 color="#b91c1c" if "SIMULATED" in tag else "#0f172a")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def new_profile(name, simulated):
    now = _dt.datetime.now().isoformat(timespec="seconds")
    return {"name": name, "created": now, "updated": now, "simulated": simulated,
            "settings": {}, "measurements": {}, "classifier": {}, "notes": []}
