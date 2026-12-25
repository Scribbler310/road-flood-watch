"""Where the road is in each camera view, and the clear picture each view is compared with.

A camera gets a new view when someone moves it. Outlines are fractions of the picture's width and height.
"""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

VIEWS = json.loads(Path("config/views.json").read_text())


def view_of(camera: str, time_utc: str) -> str:
    """The latest view of this camera that had started by then. Pictures with no usable time get the first view."""
    names = sorted((v["from"], k) for k, v in VIEWS.items() if k.startswith(camera + "/"))
    started = [k for start, k in names if time_utc and start <= time_utc]
    return started[-1] if started else names[0][1]


def roads(view: str, height: int, width: int) -> list[np.ndarray]:
    return outlines(VIEWS[view]["road"], height, width)


def outlines(parts, height: int, width: int) -> list[np.ndarray]:
    """One mask per road in the view, so a flooded side street is not averaged away by a dry main road."""
    out = []
    for part in parts:
        im = Image.new("1", (width, height))
        ImageDraw.Draw(im).polygon([(x * width, y * height) for x, y in part], fill=1)
        out.append(np.array(im))
    return out


def clear_picture(view: str, night: str) -> str | None:
    """The picture of this view with no water, night with night where there is one."""
    clear = VIEWS[view].get("clear", {})
    return clear.get("night" if night == "1" else "day") or clear.get("day")
