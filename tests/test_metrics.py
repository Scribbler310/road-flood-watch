import numpy as np
import pytest

from flood.metrics import auroc, best_threshold, interval, iou_f1, overlap


def test_overlap_and_iou():
    a, b = np.array([1, 1, 0, 0], bool), np.array([1, 0, 1, 0], bool)
    assert overlap(a, b) == (1, 1, 1)
    assert iou_f1([overlap(a, b)]) == pytest.approx((1 / 3, 1 / 2))


def test_auroc_counts_ties_as_half():
    assert auroc([1, 2, 3, 4], [0, 0, 1, 1]) == 1
    assert auroc([1, 1], [0, 1]) == 0.5


def test_threshold_separates_and_prefers_recall():
    assert 2 < best_threshold([1, 2, 3, 4], [0, 0, 1, 1]) <= 3
    # cutting at 0.5 or 2.5 is equally good, so the lower one wins
    assert best_threshold([0, 1, 2, 3], [0, 1, 0, 1]) == 0.5


def test_interval_is_wider_when_a_day_moves_together():
    x = np.repeat([0, 1] * 5, 10)
    wide = interval(lambda i: x[i].mean(), np.repeat(np.arange(10), 10))
    thin = interval(lambda i: x[i].mean(), np.arange(100))
    assert wide[1] - wide[0] > 2 * (thin[1] - thin[0])
