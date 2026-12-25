"""Scores used for every model. Water on the road is the positive class."""

import numpy as np


def overlap(pred: np.ndarray, true: np.ndarray) -> tuple[int, int, int]:
    """Pixels both call water, only the model does, only the label does."""
    return int((pred & true).sum()), int((pred & ~true).sum()), int((~pred & true).sum())


def iou_f1(counts) -> tuple[float, float]:
    tp, fp, fn = np.asarray(counts).reshape(-1, 3).sum(axis=0)
    return tp / max(tp + fp + fn, 1), 2 * tp / max(2 * tp + fp + fn, 1)


def auroc(score, water) -> float:
    """Chance that a random water picture scores above a random clear one. Ties count half."""
    score, water = np.asarray(score, float), np.asarray(water, bool)
    a, b = score[water], score[~water]
    if not len(a) or not len(b):
        return float("nan")
    d = a[:, None] - b[None]
    return float(((d > 0) + 0.5 * (d == 0)).mean())


def share(flag, among) -> float:
    among = np.asarray(among, bool)
    return float(np.asarray(flag, bool)[among].mean()) if among.any() else float("nan")


def best_threshold(score, water) -> float:
    """Threshold with the highest recall minus false alarm rate. Between equals, the lower one: misses cost more."""
    score, water = np.asarray(score, float), np.asarray(water, bool)
    v = np.unique(score)
    cuts = np.concatenate([[v[0]], (v[1:] + v[:-1]) / 2])
    gain = [share(score >= c, water) - share(score >= c, ~water) for c in cuts]
    return float(cuts[int(np.argmax(np.round(gain, 9)))])


def interval(stat, groups, n=2000, seed=0) -> tuple[float, float]:
    """95% bootstrap interval that redraws whole groups (camera-days), because pictures from one day are alike.

    stat takes picture indices and returns a number.
    """
    groups = np.asarray(groups)
    rows = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    rng = np.random.default_rng(seed)
    out = [stat(np.concatenate([rows[k] for k in rng.integers(len(rows), size=len(rows))])) for _ in range(n)]
    lo, hi = np.nanpercentile(out, [2.5, 97.5])
    return float(lo), float(hi)
