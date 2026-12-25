"""Turns one score per picture into a steady camera state. Plain Python, no pictures, easy to test.

Two levels: "some water" is shown quietly, "water" is an alert for a person to look at.
Each camera has its own alert line, learned from what it usually scores while its road is clear.
A level needs several high pictures in a row and ends only after several low ones (hysteresis).
"""

from collections import deque
from dataclasses import dataclass, field

SOME = 0.074  # line for "some water", the Phase 2 cut. Fixed: this level is the safety net, so it never learns
ALERT = (0.20, 0.50)  # lowest and highest line for an alert, chosen on the TIMESTAMP recording (DECISIONS 47)
MARGIN = 0.03  # above the camera's usual high score


@dataclass
class Rules:
    up: int = 3  # high pictures in a row before a level starts
    down: int = 5  # low pictures in a row before it ends
    low: float = 0.5  # "low" is under this share of the line
    usual: int = 200  # clear scores remembered
    need: int = 20  # clear scores before the camera's own line is used
    some: tuple = (SOME, SOME)
    alert: tuple = ALERT


@dataclass
class Level:
    rules: Rules
    limits: tuple
    high_run: int = 0
    low_run: int = 0
    on: bool = False

    def line(self, clear) -> float:
        if len(clear) < self.rules.need:
            return self.limits[0]
        s = sorted(clear)
        return min(self.limits[1], max(self.limits[0], s[int(0.95 * (len(s) - 1))] + MARGIN))

    def see(self, score: float, line: float) -> None:
        if score >= line:
            self.high_run, self.low_run = self.high_run + 1, 0
        else:
            self.high_run = 0
            self.low_run = self.low_run + 1 if score < line * self.rules.low else 0
        if self.high_run >= self.rules.up:
            self.on = True
        elif self.low_run >= self.rules.down:
            self.on = False


@dataclass
class Camera:
    rules: Rules = field(default_factory=Rules)

    def __post_init__(self):
        self.clear: deque = deque(maxlen=self.rules.usual)
        self.some, self.alert = Level(self.rules, self.rules.some), Level(self.rules, self.rules.alert)

    @property
    def cut(self) -> float:
        return self.alert.line(self.clear)

    def state(self) -> str:
        return "water" if self.alert.on else "some water" if self.some.on else "clear"

    def see(self, score: float | None, trusted_clear: bool = False, some_score: float | None = None) -> str:
        """Take the next score, None when the road cannot be seen. Returns clear, some water, water or not sure.

        trusted_clear: something other than the camera says the road is clear (no rain, crossing not closed).
        some_score: used for "some water" when it differs, because less was taken off it (see usual.py).
        Only a trusted clear score may teach the camera what clear looks like, so a slow flood cannot become normal.
        """
        if score is None:  # keeps an alert open, but never starts or ends one
            return "water" if self.alert.on else "not sure"
        self.some.see(score if some_score is None else some_score, self.some.line(self.clear))
        self.alert.see(score, self.alert.line(self.clear))
        if trusted_clear and not self.alert.on:
            self.clear.append(score)
        return self.state()
