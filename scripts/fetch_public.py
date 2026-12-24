"""Download the training sets with water masks: Urban Flood Image Dataset (109 MB) and Roadway Flooding (17 MB)."""

import hashlib
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path("data/public")
HYDRO = "https://www.hydroshare.org/resource/24866122a6ee456c8f7c80aa87a9abcb/data/contents/"


def get(url):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": "road-flood-watch"}), timeout=60
    ).read()


def hydro(name):
    p = OUT / "urban_flood" / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(get(HYDRO + name))


def roadway(f):
    p, info = OUT / "roadway" / Path(f["filename"]).name, f["content_details"]
    if not p.exists():
        b = get(info["download_url"])
        if hashlib.sha256(b).hexdigest() != info["sha256_hash"]:
            raise OSError(f"checksum mismatch: {f['filename']}")
        p.write_bytes(b)


if __name__ == "__main__":
    (OUT / "roadway").mkdir(parents=True, exist_ok=True)
    files = json.loads(get("https://data.mendeley.com/public-api/datasets/t395bwcvbw"))["files"]
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(hydro, ["WebCOOS.zip", "Sazara.zip", "Deepflood.zip"]))
        list(ex.map(roadway, files))
    print("roadway files:", len(list((OUT / "roadway").iterdir())))
