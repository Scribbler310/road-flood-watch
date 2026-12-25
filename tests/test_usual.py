import datetime as dt

import numpy as np

from flood.live.state import Camera
from flood.live.usual import SMALL, Usual

TEN = dt.datetime(2026, 12, 20, 10, tzinfo=dt.UTC)


def glare():
    w = np.zeros(SMALL, "float32")
    w[:, :40] = 0.8
    return w


def test_glare_at_the_same_hour_becomes_usual():
    u = Usual()
    for day in range(5):
        u.learn(TEN + dt.timedelta(days=day), glare())
    assert abs(u.at(TEN + dt.timedelta(days=6, minutes=30))[0, 0] - 0.8) < 0.01
    assert u.at(TEN + dt.timedelta(days=6, hours=5)) is None  # another time of day


def test_a_few_pictures_are_not_enough_and_close_ones_count_once():
    u = Usual()
    for minute in range(10):
        u.learn(TEN + dt.timedelta(minutes=minute), glare())
    assert len(u.maps) == 1 and u.at(TEN) is None


def test_window_works_across_midnight():
    u = Usual()
    for day in range(5):
        u.learn(TEN.replace(hour=23, minute=50) + dt.timedelta(days=day), glare())
    assert u.at(TEN.replace(hour=0, minute=10)) is not None


def test_some_water_still_uses_the_raw_score():
    c = Camera()
    states = [c.see(0.01, some_score=0.15) for _ in range(3)]
    assert states[-1] == "some water"
