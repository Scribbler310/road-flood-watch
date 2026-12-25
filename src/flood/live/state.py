"""Turns one score per picture into a steady camera state and alerts. Plain Python, no pictures, easy to test.

Each camera has its own alarm line, learned from what it usually scores while its road is clear.
An alert needs several high pictures in a row and ends only after several low ones (hysteresis).
"""

from collections import deque
from dataclasses import dataclass, field

BASE_CUT = 0.074  # from the Phase 2 tuning cameras: no camera is ever more sensitive than this
MAX_CUT = 0.30  # and none may talk itself into ignoring a flood
MARGIN = 0.03  # above the camera's usual high score


@dataclass
class Rules:
    up: int = 3  # high pictures in a row before an alert
    down: int = 5  # low pictures in a row before it ends
    low: float = 0.5  # "low" is under this share of the alarm line
    usual: int = 200  # clear scores remembered
    need: int = 20  # clear scores before the camera's own line is used


@dataclass
class Camera:
    rules: Rules = field(default_factory=Rules)
    clear: deque = None
    high_run: int = 0
    low_run: int = 0
    alert: bool = False

    def __post_init__(self):
        self.clear = self.clear or deque(maxlen=self.rules.usual)

    @property
    def cut(self) -> float:
        """The camera's own line: a little above the 95th percentile of its clear scores."""
        if len(self.clear) < self.rules.need:
            return BASE_CUT
        s = sorted(self.clear)
        return min(MAX_CUT, max(BASE_CUT, s[int(0.95 * (len(s) - 1))] + MARGIN))

    def see(self, score: float | None, trusted_clear: bool = False) -> str:
        """Take the next picture's score, None when the road cannot be seen. Returns clear, water or not sure.

        trusted_clear: something other than the camera says the road is clear (no rain, crossing listed as open).
        Only then does the score teach the camera what clear looks like, so a slow flood cannot become normal.
        """
        if score is None:  # keeps an alert open, but never starts or ends one
            return "water" if self.alert else "not sure"
        if score >= self.cut:
            self.high_run, self.low_run = self.high_run + 1, 0
        else:
            self.high_run = 0
            self.low_run = self.low_run + 1 if score < self.cut * self.rules.low else 0
        if not self.alert and self.high_run >= self.rules.up:
            self.alert = True
        elif self.alert and self.low_run >= self.rules.down:
            self.alert = False
        if trusted_clear and not self.alert:
            self.clear.append(score)
        return "water" if self.alert else "clear"
