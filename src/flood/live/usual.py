"""What the model usually calls water at this time of day while the road is clear: sun glare, a lamp, pale ground.

Only small water maps are kept, never pictures, and only in memory.
"""

import datetime as dt
from collections import deque

import numpy as np

SMALL = (90, 120)
WINDOW = 60  # minutes either side of the same time of day
NEED = 5  # maps before it is used
EVERY = dt.timedelta(minutes=14)
KEEP = 480  # about 5 days
HIGH = 90  # percentile


class Usual:
    def __init__(self):
        self.maps: deque = deque(maxlen=KEEP)
        self.last: dt.datetime | None = None

    def learn(self, time: dt.datetime, water: np.ndarray) -> None:
        """water: a small map from a picture whose road is trusted to be clear."""
        if self.last is None or time - self.last >= EVERY:
            self.maps.append((time.hour * 60 + time.minute, np.round(water * 255).astype("uint8")))
            self.last = time

    def at(self, time: dt.datetime) -> np.ndarray | None:
        now = time.hour * 60 + time.minute
        near = [m for t, m in self.maps if abs((t - now + 720) % 1440 - 720) <= WINDOW]
        if len(near) < NEED:
            return None
        return (np.percentile(near, HIGH, axis=0) / 255).astype("float32")
