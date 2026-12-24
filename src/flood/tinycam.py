"""Take single pictures out of the 13 GB TinyCamML zip on Zenodo without downloading all of it."""

import datetime as dt
import json
import math
import re
import urllib.request
import zipfile
import zlib
from io import BufferedReader, RawIOBase
from pathlib import Path

URL = "https://zenodo.org/api/records/16740295/files/TinyCamML_paperData.zip/content"
AGENT = {"User-Agent": "road-flood-watch"}
LAT, LON = 34.0, -77.9  # coastal North Carolina, only used to tell day from night

# CAM_CB_01 and the files named by timestamp show the same street, so they share one place.
PLACES = {
    "CAM_BF_01": "BF",
    "CAM_CB_01": "CB-street",
    "TIMESTAMP": "CB-street",
    "CAM_CB_03": "CB-corner",
    "I2024": "dry",
}


class _Remote(RawIOBase):
    """Read-only file over HTTP range requests, enough for zipfile to read the file list."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        with self._get(0, 0) as r:
            self.size = int(r.headers["Content-Range"].split("/")[1])

    def _get(self, a, b):
        return urllib.request.urlopen(
            urllib.request.Request(self.url, headers={**AGENT, "Range": f"bytes={a}-{b}"}), timeout=40
        )

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0:
            return 0
        with self._get(self.pos, self.pos + n - 1) as r:
            data = r.read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def index(cache: Path) -> list[dict]:
    """File list of the zip: name, where it starts, sizes and checksum. Saved after the first read."""
    if not cache.exists():
        with zipfile.ZipFile(BufferedReader(_Remote(URL), 1 << 22)) as z:
            rows = [
                {
                    "name": i.filename,
                    "offset": i.header_offset,
                    "packed": i.compress_size,
                    "size": i.file_size,
                    "method": i.compress_type,
                    "crc": i.CRC,
                }
                for i in z.infolist()
                if not i.is_dir()
            ]
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(rows))
    return json.loads(cache.read_text())


def parse(name: str) -> dict | None:
    """Camera, UTC time and published label. None for painted floods, web pictures and altered copies."""
    label, file = name.split("/")[1:3]
    if "_flood_640" in file:
        return None  # painted by a computer, not a real flood
    if m := re.fullmatch(r"(CAM_\w\w_\d\d)_(\d{14})\.jpg", file):
        cam, t = m[1], dt.datetime.strptime(m[2], "%Y%m%d%H%M%S").replace(tzinfo=dt.UTC)
    elif m := re.fullmatch(r"(\d{10})(?:No)?Flood\.jpg", file):
        cam, t = "TIMESTAMP", dt.datetime.fromtimestamp(int(m[1]), dt.UTC)
    elif m := re.fullmatch(r"I(\d{8})_(\d{6})_(?:NO)?FLOOD_\d+\.bmp", file):
        cam, t = "I2024", dt.datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S").replace(tzinfo=dt.UTC)
    else:
        return None
    return {"camera": cam, "place": PLACES[cam], "time": t, "published": label}


def sun_elevation(t: dt.datetime, lat=LAT, lon=LON) -> float:
    """Approximate height of the sun in degrees. Good to about a degree."""
    day = t.timetuple().tm_yday
    hour = t.hour + t.minute / 60 + t.second / 3600
    b = math.radians(360 / 365 * (day - 81))
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    decl = math.radians(23.45 * math.sin(b))
    ha = math.radians(15 * (hour + lon / 15 + eot / 60 - 12))
    la = math.radians(lat)
    return math.degrees(math.asin(math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)))


def fetch(row: dict, out: Path) -> Path:
    """Download one file from inside the zip and check it. Skips files already there."""
    if out.exists() and out.stat().st_size == row["size"]:
        return out
    end = row["offset"] + 30 + len(row["name"].encode()) + 200 + row["packed"]
    req = urllib.request.Request(URL, headers={**AGENT, "Range": f"bytes={row['offset']}-{end}"})
    with urllib.request.urlopen(req, timeout=40) as r:
        b = r.read()
    start = 30 + int.from_bytes(b[26:28], "little") + int.from_bytes(b[28:30], "little")
    raw = b[start : start + row["packed"]]
    if row["method"] == 8:
        raw = zlib.decompress(raw, -15)
    if zlib.crc32(raw) != row["crc"]:
        raise OSError(f"checksum mismatch: {row['name']}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    tmp.write_bytes(raw)
    tmp.replace(out)
    return out
