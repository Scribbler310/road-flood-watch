"""Put the public water masks in one form (0 = not water, 255 = water) and list them in data/masks/index.csv.

WebCOOS is a fixed road camera, so it is kept for testing. Pictures that appear twice are used once.
"""

import collections
import csv
import io
import shutil
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

SRC, OUT = Path("data/public"), Path("data/masks")


def pairs():
    for name in ("WebCOOS", "Sazara", "Deepflood"):
        with zipfile.ZipFile(SRC / "urban_flood" / f"{name}.zip") as z:
            masks = {
                Path(n).stem.replace("label", "image"): n for n in z.namelist() if "/mask/" in n and n.endswith(".png")
            }
            for n in sorted(z.namelist()):
                if "/image/" in n and n.endswith(".jpg"):
                    m = masks.get(Path(n).stem)
                    yield name, Path(n).stem, z.read(n), z.read(m) if m else None
    for p in sorted((SRC / "roadway").glob("image_*.jpg")):
        m = p.with_name(p.stem.replace("image", "label") + ".png")
        yield "Roadway", p.stem, p.read_bytes(), m.read_bytes() if m.exists() else None


def fingerprint(im: Image.Image) -> np.ndarray:
    """256 bits: is each cell brighter than the one to its left. Survives resizing and recompression."""
    a = np.asarray(im.convert("L").resize((17, 16), Image.Resampling.LANCZOS), dtype=int)
    return (a[:, 1:] > a[:, :-1]).ravel()


if __name__ == "__main__":
    shutil.rmtree(OUT, ignore_errors=True)  # rebuilt from data/public every time
    rows, prints, count, values = [], [], collections.Counter(), collections.defaultdict(collections.Counter)
    for source, stem, image, mask in pairs():
        if mask is None:
            count[source, "no mask"] += 1
            continue
        im, m = Image.open(io.BytesIO(image)).convert("RGB"), np.asarray(Image.open(io.BytesIO(mask)))
        if m.ndim == 3:
            m = m[..., :3].max(axis=2)
        values[source].update(np.unique(m).tolist())
        if m.shape != (im.height, im.width):
            count[source, "size differs"] += 1
            continue
        fp = fingerprint(im)
        near = np.flatnonzero((np.array(prints) != fp).sum(axis=1) <= 12) if prints and source != "WebCOOS" else []
        same = next((rows[k] for k in near if rows[k]["source"] != "WebCOOS"), None)
        if same:
            count[source, f"same picture as {same['source']}"] += 1
            continue
        d = OUT / source
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{stem}.jpg").write_bytes(image)
        Image.fromarray(np.where(m > 0, 255, 0).astype("uint8")).save(d / f"{stem}.png")
        prints.append(fp)
        rows.append(
            {
                "source": source,
                "image": (d / f"{stem}.jpg").as_posix(),
                "mask": (d / f"{stem}.png").as_posix(),
                "water_share": round(float((m > 0).mean()), 4),
                "use": "test" if source == "WebCOOS" else "train",
            }
        )
        count[source, "kept"] += 1
    with open(OUT / "index.csv", "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    for k, v in count.items():
        print(*k, v)
    for k, v in values.items():
        print(k, "mask values", sorted(v)[:12], "different values:", len(v))
