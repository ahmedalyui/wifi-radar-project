"""
activity_classifier.py - the optional pattern-recognition extra (shared code).

ESPectre's detector answers only "motion" or "idle". This small classifier looks
at the LAST 3 SECONDS of motion scores and answers one of three classes:
    empty    nobody in the room
    still    a person sitting / standing still (breathing, small shifts)
    walking  a person moving around

Pipeline (classic pattern recognition):
    raw signal (score every 250 ms) -> sliding window (3 s) -> 10 features -> Random Forest -> class

train_classifier.py trains it from your labelled recordings; this file holds the
feature extraction (used for training AND live) and the live predictor.
"""

import os
import pickle
import warnings

import numpy as np

FEATURES = ["mean", "std", "min", "max", "median", "p90", "range",
            "mean_abs_diff", "motion_fraction", "mean_over_threshold"]


def window_features(scores, states, threshold):
    """10 numbers that describe one window of readings."""
    s = np.asarray(scores, dtype=float)
    motion = np.asarray([st == "motion" for st in states], dtype=float)
    thr = threshold if threshold > 0 else 0.5
    diffs = np.abs(np.diff(s)) if len(s) > 1 else np.zeros(1)
    return [s.mean(), s.std(), s.min(), s.max(), float(np.median(s)), float(np.percentile(s, 90)),
            s.max() - s.min(), diffs.mean(), motion.mean(), s.mean() / thr]


def sliding_windows(times, scores, states, thresholds, window_s=3.0, step_s=1.0, min_fill=0.7):
    """Cut one recording into overlapping windows. Returns (start_times, feature_rows)."""
    times = np.asarray(times, dtype=float)
    starts, rows = [], []
    if len(times) == 0:
        return starts, rows
    t, end = times[0], times[-1]
    expected = window_s / 0.25
    while t + window_s <= end + 1e-9:
        idx = np.where((times >= t) & (times < t + window_s))[0]
        if len(idx) >= min_fill * expected:          # skip windows with missing data
            rows.append(window_features([scores[i] for i in idx], [states[i] for i in idx],
                                        thresholds[idx[-1]]))
            starts.append(t)
        t += step_s
    return starts, rows


class ActivityClassifier:
    """Loads the trained model and classifies the latest window, live."""

    def __init__(self, model, classes, window_s=3.0, simulated=False):
        self.model, self.classes, self.window_s, self.simulated = model, classes, window_s, simulated
        self.last = (None, 0.0)

    @classmethod
    def load(cls, path, log=print):
        """The saved model, or None if there is none or it can't be read here.
        (A model saved with a very different scikit-learn version may not load on another PC:
        the recordings are kept, so the setup script simply retrains it.)"""
        if not os.path.exists(path):
            return None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")          # "trained with another sklearn version"
                with open(path, "rb") as f:              # only load model files you made yourself
                    blob = pickle.load(f)
            return cls(blob["model"], blob["classes"], blob.get("window_s", 3.0), blob.get("simulated", False))
        except Exception as e:                           # noqa: BLE001 - any unpickling problem
            log(f"Classifier {path} could not be loaded ({type(e).__name__}). Retrain it: "
                "python setup_env.py --retrain   (or train_classifier.py / train_environment.py ROOM --train-only)")
            return None

    def predict(self, history, now):
        """history: list of (t, score, threshold, state). Returns (label, probability)."""
        recent = [h for h in history if now - h[0] <= self.window_s]
        if len(recent) < 0.7 * self.window_s / 0.25:
            self.last = (None, 0.0)
            return self.last
        feats = window_features([h[1] for h in recent], [h[3] for h in recent], recent[-1][2])
        probs = self.model.predict_proba([feats])[0]
        i = int(np.argmax(probs))
        self.last = (self.model.classes_[i], float(probs[i]))
        return self.last
