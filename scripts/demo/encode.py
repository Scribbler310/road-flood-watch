"""Put the drawn screens together as MP4 files, and write the captions as a subtitle file. Needs PyAV."""

import json
from pathlib import Path

import av
import numpy as np
from PIL import Image

IN, OUT, FADE = Path("runs/demo/frames"), Path("runs/demo"), 6


def video(name: str, shots: list[dict], fps: int, crf: int, fade: bool) -> None:
    pics = [np.asarray(Image.open(IN / s["file"]).convert("RGB")) for s in shots]
    h, w = pics[0].shape[:2]
    with av.open(str(OUT / name), "w", options={"movflags": "+faststart"}) as f:
        v = f.add_stream("libx264", rate=fps)
        c = v.codec_context
        c.width, c.height, c.pix_fmt = w, h, "yuv420p"
        c.options = {"crf": str(crf), "preset": "slow"}
        for k, (s, now) in enumerate(zip(shots, pics, strict=True)):
            for j in range(s["frames"]):
                a = now
                if fade and k and j < FADE and s["scene"] != shots[k - 1]["scene"]:
                    t = (j + 1) / (FADE + 1)
                    a = (pics[k - 1] * (1 - t) + now * t).astype("uint8")
                f.mux(v.encode(av.VideoFrame.from_ndarray(a, format="rgb24")))
        f.mux(v.encode())
    print(name, f"{sum(s['frames'] for s in shots) / fps:.1f} s, {(OUT / name).stat().st_size / 1e6:.2f} MB")


def stamp(t: float) -> str:
    return f"00:{int(t // 60):02}:{int(t % 60):02},{round(t % 1 * 1000):03}"


d = json.loads((IN / "list.json").read_text(encoding="utf8"))
video("road-flood-watch-demo.mp4", d["demo"], d["fps"], 18, True)
video("road-flood-watch-clip.mp4", d["clip"], d["fps"], 25, False)
Image.open(IN / "c36.png").convert("RGB").save(OUT / "road-flood-watch-poster.jpg", quality=82)
t, lines = 0.0, []
for seconds, text in d["beats"]:
    if text:
        lines.append(f"{len(lines) + 1}\n{stamp(t)} --> {stamp(t + seconds)}\n{text}\n")
    t += seconds
(OUT / "road-flood-watch-demo.srt").write_text("\n".join(lines), encoding="utf8")
