"""Collect the files of the Hugging Face page in runs/space. Publishes nothing.

Usage: python scripts/make_space.py, then: space/.venv/Scripts/python runs/space/app.py
"""

import shutil
from pathlib import Path

OUT = Path("runs/space")
STREET = Path("data/stream/TIMESTAMP")
FILES = {
    "app.py": "space/app.py",
    "README.md": "space/README.md",
    "requirements.txt": "space/requirements.txt",
    "segment.py": "src/flood/segment.py",
    "water.pt": "models/water.pt",
    "samples/street_1000.jpg": STREET / "20240821_140007.jpg",
    "samples/street_1008.jpg": STREET / "20240821_140853.jpg",
    "samples/street_1018.jpg": STREET / "20240821_141807.jpg",
    "samples/skagit.jpg": "tests/frames/skagit.jpg",
}

if __name__ == "__main__":
    for name, source in FILES.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, OUT / name)
    print(f"{len(FILES)} files in {OUT}, {sum(f.stat().st_size for f in OUT.rglob('*') if f.is_file()) / 1e6:.0f} MB")
