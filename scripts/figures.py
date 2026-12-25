"""The README pictures: water found on river pictures, three hard views, and water against gauge height."""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from flood.segment import Trained, load, resize

OUT = Path("docs/img")
BLUE, INK, MUTED, GRID = "#2a78d6", "#1a1a19", "#6b6a64", "#e4e3dd"
W, H, GAP = 196, 150, 24


FOUND = [f"tests/frames/{n}.jpg" for n in ("french_broad", "manasquan", "skagit")]
# A fogged lens, a barge in the way, and plants in front of the river. Not in git (scripts/fetch_hivis.py).
HARD = [
    "data/hivis/IL_Illinois_River_at_Florence/2026-10-16.jpg",
    "data/hivis/NE_Missouri_River_at_Decatur/2026-10-24.jpg",
    "data/hivis/IN_St_Marys_River_near_Fort_Wayne/2026-09-02.jpg",
]


def outlines_picture(paths: list[str], out: str) -> None:
    model, tiles = Trained("runs/masks_only/weights.pt"), []
    for path in paths:
        im = load(path)
        w = resize(model(im), im.height, im.width)[..., None]
        a = np.asarray(im, "float32")
        tiles.append(Image.fromarray((a * (1 - 0.55 * w) + np.array([30, 110, 235]) * 0.55 * w).astype("uint8")))
    tiles = [t.resize((480, round(480 * t.height / t.width))) for t in tiles]
    h = min(t.height for t in tiles)
    sheet = Image.new("RGB", (480 * 3 + 20, h), "white")
    for k, t in enumerate(tiles):
        sheet.paste(t.crop((0, 0, 480, h)), (490 * k, 0))
    sheet.save(OUT / out, quality=85)


def gauge_plot() -> None:
    got = json.loads(Path("results/gauge.json").read_text())["models"]["masks_only"]
    cams = sorted(got["cameras"].items(), key=lambda c: -c[1]["spearman"])
    width, height = 5 * (W + GAP) + 40, 2 * (H + 66) + 58
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" font-family="system-ui, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#fcfcfb"/>',
        f'<text x="24" y="24" font-size="15" font-weight="600" fill="{INK}">'
        "Share of the picture seen as water, against river gauge height</text>",
    ]
    for k, (name, c) in enumerate(cams):
        x0, y0 = 36 + (k % 5) * (W + GAP), 66 + (k // 5) * (H + 66)
        place = re.split("_near_|_at_|_AT_", name.split("_", 1)[1])[0].replace("_", " ").title()
        h, w = np.array(c["height_ft"]), np.array(c["water"]) * 100
        lo, hi = w.min(), max(w.max(), w.min() + 1)
        s.append(f'<text x="{x0}" y="{y0 - 20}" font-size="11.5" font-weight="600" fill="{INK}">{place}</text>')
        s.append(f'<text x="{x0}" y="{y0 - 6}" font-size="11" fill="{MUTED}">correlation {c["spearman"]:.2f}</text>')
        s.append(f'<path d="M{x0} {y0}V{y0 + H}H{x0 + W - 12}" fill="none" stroke="{GRID}"/>')
        for a, b in zip(h, w, strict=True):
            x = x0 + 8 + (a - h.min()) / (h.max() - h.min()) * (W - 28)
            y = y0 + H - 8 - (b - lo) / (hi - lo) * (H - 16)
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{BLUE}" stroke="#fcfcfb" stroke-width="1.5"/>')
        label = f"{h.min():.0f} to {h.max():.0f} ft, water {w.min():.0f}% to {w.max():.0f}%"
        s.append(f'<text x="{x0}" y="{y0 + H + 16}" font-size="11" fill="{MUTED}">{label}</text>')
    s.append(
        f'<text x="24" y="{height - 12}" font-size="11" fill="{MUTED}">Across: gauge height. Up: water in the picture. '
        "Each panel has its own scale. Pictures and gauges: U.S. Geological Survey.</text></svg>"
    )
    (OUT / "gauge.svg").write_text("\n".join(s), encoding="utf8", newline="\n")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    outlines_picture(FOUND, "water_found.jpg")
    outlines_picture(HARD, "hard_views.jpg")
    gauge_plot()
