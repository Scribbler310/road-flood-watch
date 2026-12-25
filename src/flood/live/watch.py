"""One camera: from a picture in memory to clear, water or not sure."""

import datetime as dt
import statistics
from collections import deque

import numpy as np

from flood.live import look
from flood.live.state import Camera
from flood.live.usual import SMALL, Usual
from flood.segment import resize
from flood.tinycam import sun_elevation
from flood.views import outlines

DRY_MM = 1.0  # less rain than this in 6 hours counts as no recent rain
REFERENCE_AFTER = 5  # trusted clear pictures in a row before one becomes the clear picture
REFERENCE_MAX = 0.30  # more water than this in view is never accepted as the clear picture
MOVED_AFTER = 3


class Watch:
    def __init__(self, info: dict):
        self.info = info
        self.state = Camera()
        self.reference: dict[bool, np.ndarray] = {}  # water map of the clear road, by night or not
        self.usual = Usual()
        self.view: np.ndarray | None = None  # small daytime picture, to notice a moved camera
        self.sharp = {False: deque(maxlen=100), True: deque(maxlen=100)}
        self.trusted = self.moved = 0
        self.alert = None  # started, peak, night, rain, crossing
        self.last = None

    def night(self, time: dt.datetime) -> bool:
        return sun_elevation(time, self.info["lat"], self.info["lon"]) < 0

    def score(self, water: np.ndarray, night: bool, usual: np.ndarray | None = None) -> float:
        """Mean chance of water on the wettest road in view, minus what the clear picture already showed.

        usual: what is normal at this time of day. The larger of the two is taken off.
        """
        refs = [r for r in (self.reference.get(night), usual) if r is not None]
        if refs:
            water = np.clip(water - np.maximum.reduce(refs), 0, 1)
        return max(float(water[m].mean()) for m in outlines(self.info["road"], *water.shape) if m.any())

    def look(self, im, water: np.ndarray, time: dt.datetime, crossing: str | None, rain_mm: float | None) -> dict:
        """water: the model's map for this picture. crossing and rain_mm come from the city and the gauges."""
        night, gray = self.night(time), look.small(im)
        road = np.any(outlines(self.info["road"], *water.shape), axis=0)
        usual = statistics.median(self.sharp[night]) if len(self.sharp[night]) >= 20 else None
        why = look.problem(gray, road, usual)
        if not why and not night and self.view is not None:
            s = look.shift(self.view, gray)
            if s is not None:
                self.moved = self.moved + 1 if s > look.MOVED else 0
        if self.moved >= MOVED_AFTER:
            why = "camera moved, needs a new road outline"
        had = night in self.reference
        clear_outside = crossing != "closed" and rain_mm is not None and rain_mm < DRY_MM
        raw = None if why else self.score(water, night)
        usual = self.usual.at(time)
        score = raw if raw is None or usual is None else self.score(water, night, resize(usual, *water.shape))
        state = self.state.see(score, trusted_clear=clear_outside, some_score=raw)
        if clear_outside and raw is not None and state != "water" and raw < REFERENCE_MAX:
            self.usual.learn(time, resize(water, *SMALL))
        if score is not None:
            self.sharp[night].append(look.sharpness(gray))
            if clear_outside and state != "water" and raw < REFERENCE_MAX:
                self.trusted += 1
            else:
                self.trusted = 0
            if not had and self.trusted >= REFERENCE_AFTER:
                self.reference[night] = water
                self.state.clear.clear()  # scores change once there is something to compare with
                if not night:
                    self.view = gray
        return {
            "score": score, "raw": raw, "cut": self.state.cut, "state": state, "note": why or "", "night": night,
            "had_reference": had, "crossing": crossing, "rain_mm": rain_mm,
        }  # fmt: skip

    def track_alert(self, r: dict, time) -> tuple | None:
        """The alert row to write, if this picture started, changed or ended one."""
        if r["state"] == "water":
            if not self.alert:
                self.alert = [time, r["score"] or 0.0, r["night"], r["rain_mm"], r["crossing"]]
            self.alert[1] = max(self.alert[1], r["score"] or 0.0)
            started, peak, night, rain, crossing = self.alert
            return started, None, peak, night, rain, crossing
        if self.alert:
            started, peak, night, rain, crossing = self.alert
            self.alert = None
            return started, time, peak, night, rain, crossing
        return None
