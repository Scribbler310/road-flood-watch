import datetime as dt

import numpy as np
import psycopg
from PIL import Image

from flood.live import austin, look
from flood.live.store import Store
from flood.live.watch import REFERENCE_AFTER, Watch

NOW = dt.datetime(2026, 12, 25, 18, tzinfo=dt.UTC)  # noon in Austin
ROAD = [[[0, 0.5], [1, 0.5], [1, 1], [0, 1]]]
INFO = {"id": "1", "name": "x", "lat": 30.3, "lon": -97.8, "road": ROAD, "crossing_id": None}


def scene(seed=0, blank=False):
    a = np.full((200, 300, 3), 5, "uint8") if blank else np.random.default_rng(seed).integers(60, 200, (200, 300, 3))
    return Image.fromarray(a.astype("uint8"))


def water(share):
    m = np.zeros((100, 150), "float32")
    m[50:] = share
    return m


def test_nearest_crossing_only_when_close():
    c = {"lat": 30.0, "lon": -97.0}
    far, near = (
        {"id": 1, "lat": 30.01, "lon": -97.0, "status": "closed"},
        {"id": 2, "lat": 30.001, "lon": -97.0, "status": "open"},
    )
    assert austin.crossing_of(c, [far, near])["id"] == 2
    assert austin.crossing_of(c, [far]) is None and austin.crossing_of(c, []) is None


def test_rain_adds_up_and_silent_gauges_are_left_out():
    def f(site, minutes, inches):
        p = {"monitoring_location_id": site, "time": (NOW - dt.timedelta(minutes=minutes)).isoformat(), "value": inches}
        return {"properties": p, "geometry": {"coordinates": [-97.8, 30.3]}}

    g = austin.total_rain([f("a", 60, "0.10"), f("a", 15, "0.10"), f("b", 300, "2")], NOW)
    assert len(g) == 1 and abs(g[0]["mm"] - 5.08) < 1e-6
    assert austin.rain_near(INFO, []) is None


def test_reference_needs_trusted_clear_pictures():
    dry, rainy, blind = Watch(INFO), Watch(INFO), Watch(INFO)
    for k in range(REFERENCE_AFTER):
        t = NOW + dt.timedelta(minutes=3 * k)
        dry.look(scene(), water(0.05), t, "open", 0.0)
        rainy.look(scene(), water(0.05), t, "open", 12.0)
        blind.look(scene(), water(0.05), t, "open", None)  # no gauge data is not the same as no rain
    assert dry.reference and not rainy.reference and not blind.reference
    assert dry.look(scene(), water(0.05), NOW, "open", 0.0)["score"] == 0


def test_flood_at_start_never_becomes_the_reference():
    w = Watch(INFO)
    states = [w.look(scene(), water(0.9), NOW, "open", 0.0)["state"] for _ in range(10)]
    assert states[-1] == "water" and not w.reference


def test_black_picture_is_not_sure():
    r = Watch(INFO).look(scene(blank=True), water(0.0), NOW, None, 0.0)
    assert r["state"] == "not sure" and r["score"] is None and "dark" in r["note"]


def test_alert_row_opens_and_closes():
    w, rows = Watch(INFO), []
    for k, s in enumerate([0.9] * 3 + [0.0] * 5):
        t = NOW + dt.timedelta(minutes=3 * k)
        rows.append(w.track_alert(w.look(scene(), water(s), t, "open", 9.0), t))
    assert rows[1] is None and rows[2][1] is None and rows[-1][1] is not None and abs(rows[-1][2] - 0.9) < 1e-3


def test_shift_sees_a_turned_camera():
    big = np.asarray(Image.fromarray(np.random.default_rng(1).integers(0, 255, (60, 80), "uint8")).resize((800, 600)))
    a, b = big[100:460, 100:580], big[100:460, 160:640]
    assert look.shift(a, a) < 0.01 and look.shift(a, b) > look.MOVED


def test_rows_wait_while_the_database_is_away(monkeypatch):
    def down(*_, **__):
        raise psycopg.OperationalError

    monkeypatch.setattr(psycopg, "connect", down)
    s = Store("x")
    s.state("1", "clear", "", None)
    assert not s.flush() and len(s.waiting) == 1
