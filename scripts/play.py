"""Run the live rules over an unbroken recording, as if it were happening, and score the alerts.

The recording has no rain gauge and no city crossing status. Its published flooded or not flooded label stands in
for the crossing status, which only decides when the camera may learn its own alarm line (--learn).
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

import numpy as np

from flood.live import look
from flood.live.state import Camera, Rules
from flood.live.usual import Usual
from flood.live.watch import REFERENCE_MAX
from flood.segment import Trained, load, resize
from flood.tinycam import sun_elevation
from flood.views import VIEWS, clear_picture, outlines, view_of

CACHE = Path("runs/stream")
SMALL = (90, 120)  # water maps are kept this small, enough for a mean over the road


def rows(camera: str) -> list[dict]:
    out = []
    for f in sorted(Path(f"data/stream/{camera}").glob("*.csv")):
        with open(f, encoding="utf8", newline="") as h:
            out += list(csv.DictReader(h))
    return sorted(out, key=lambda r: r["time_utc"])


def facts(camera: str, todo: list[dict]) -> dict:
    """Per picture: small water map, sharpness and black share. Kept, so rules can be changed without the GPU."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{camera}.npz"
    have = dict(np.load(f)) if f.exists() else {}
    clear = {clear_picture(view_of(camera, r["time_utc"]), n) for r in todo[:: max(1, len(todo) // 50)] for n in "01"}
    want = [
        p
        for p in [*(r["path"] for r in todo), *filter(None, clear)]
        if hashlib.sha1(p.encode()).hexdigest() not in have
    ]
    model = Trained("runs/masks_only/weights.pt") if want else None
    for p in want:
        im = load(p)
        w = resize(model(im), *SMALL).astype("float16")
        g = look.small(im)
        have[hashlib.sha1(p.encode()).hexdigest()] = np.concatenate([w.ravel(), [look.sharpness(g), (g < 20).mean()]])
    if want:
        np.savez_compressed(f, **have)
    return have


def play(camera: str, todo: list[dict], got: dict, rules: Rules, learn: bool, by_time: bool = False) -> list[dict]:
    cam, out, sharp, view, usual = Camera(rules), [], {}, None, Usual()
    of = lambda p: got[hashlib.sha1(p.encode()).hexdigest()]  # noqa: E731
    for r in todo:
        t = dt.datetime.fromisoformat(r["time_utc"])
        night = sun_elevation(t) < 0
        v = view_of(camera, r["time_utc"])
        if v != view:  # a new view starts from nothing, as it would live
            view, sharp = v, {False: [], True: []}
            cam.clear.clear()
            usual = Usual()
        x, c = of(r["path"]), clear_picture(v, str(int(night)))
        full = x[:-2].reshape(SMALL)
        clear = of(c)[:-2].reshape(SMALL) if c else np.zeros(SMALL)
        normal = np.median(sharp[night][-100:]) if len(sharp[night]) >= 20 else None
        why = (
            "too dark"
            if x[-1] > look.BLACK
            else "blurred or blocked lens"
            if normal and x[-2] < look.SHARP * normal
            else ""
        )
        wettest = lambda w: max(float(w[m].mean()) for m in outlines(VIEWS[v]["road"], *SMALL))  # noqa: B023, E731
        raw = score = None if why else wettest(np.clip(full - clear, 0, 1))
        if by_time and not why and (u := usual.at(t)) is not None:
            score = wettest(np.clip(full - np.maximum(clear, u), 0, 1))
        if not why:
            sharp[night].append(float(x[-2]))
        cut = cam.cut
        trusted = learn and r["published"] == "not_flooded"
        state = cam.see(score, trusted_clear=trusted, some_score=raw)
        if by_time and trusted and raw is not None and state != "water" and raw < REFERENCE_MAX:
            usual.learn(t, full)
        step = {
            "time": r["time_utc"],
            "picture": r["path"],
            "score": score,
            "raw": raw,
            "cut": cut,
            "state": state,
            "note": why,
        }
        out.append(step | {"published": r["published"], "night": night})
    return out


def runs(flags, times, gap=dt.timedelta(minutes=60)) -> list[tuple]:
    """Stretches where the flag is on. Shorter breaks than the gap count as the same event."""
    out = []
    for on, t in zip(flags, times, strict=True):
        if on and out and t - out[-1][1] <= gap:
            out[-1][1] = t
        elif on:
            out.append([t, t])
    return [tuple(x) for x in out]


def events(steps: list[dict]) -> dict:
    """Published flood events against alerts. Lead is how long after the first flooded label the alert came."""
    t = [dt.datetime.fromisoformat(s["time"]) for s in steps]
    truth = runs([s["published"] == "flooded" for s in steps], t)
    said = runs([s["state"] == "water" for s in steps], t, gap=dt.timedelta(minutes=13))
    slack = dt.timedelta(minutes=30)
    meet = lambda a, b: a[0] <= b[1] + slack and b[0] <= a[1] + slack  # noqa: E731
    hours = sum(min((b - a).total_seconds(), 900) for a, b in zip(t, t[1:], strict=False)) / 3600
    hit = [e for e in truth if any(meet(e, a) for a in said)]
    false = [a for a in said if not any(meet(e, a) for e in truth)]
    return {
        "hours": round(hours, 1), "flood_events": len(truth), "found": len(hit), "alerts": len(said),
        "false_alerts": len(false), "false_per_week": round(len(false) / hours * 168, 1),
        "missed": [f"{a:%m-%d %H:%M} to {b:%H:%M}" for a, b in truth if (a, b) not in hit],
        "false": [f"{a:%m-%d %H:%M} to {b:%H:%M}" for a, b in false],
        "not_sure": sum(s["state"] == "not sure" for s in steps),
    }  # fmt: skip


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("camera")
    ap.add_argument("--up", type=int, default=Rules.up)
    ap.add_argument("--down", type=int, default=Rules.down)
    ap.add_argument("--learn", action="store_true")
    ap.add_argument("--by-time", action="store_true", help="take off what is usual at this time of day")
    args = ap.parse_args()
    todo = rows(args.camera)
    steps = play(
        args.camera, todo, facts(args.camera, todo), Rules(up=args.up, down=args.down), args.learn, args.by_time
    )
    print(json.dumps(events(steps), indent=1))
