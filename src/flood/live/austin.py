"""The City of Austin's crossing cameras (ATXfloods) and nearby rain gauges (USGS).

The ATXfloods terms do not allow automatic use without written permission (docs/DATA.md). Pictures are only ever
held in memory.
"""

import datetime as dt
import math

import httpx

API = "https://api.atxfloods.com"
USGS = "https://api.waterdata.usgs.gov/ogcapi/v0/collections/continuous/items"
AREA = "-98.1,30.1,-97.5,30.6"
NEAR_KM = 0.15  # a camera belongs to a crossing within this distance


def client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": "road-flood-watch"}, timeout=25)


def km(lat1, lon1, lat2, lon2) -> float:
    return 111.2 * math.hypot(lat1 - lat2, (lon1 - lon2) * math.cos(math.radians(lat1)))


def when(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00"))


def _list(http, name) -> list[dict]:
    r = http.get(f"{API}/api/{name}")
    r.raise_for_status()
    return r.json()["attributes"]


def cameras(http) -> list[dict]:
    """Every camera shown to the public, with its newest picture's name and time."""
    out = []
    for c in _list(http, "cameras"):
        new = max(c["images"], key=lambda i: i["created_at"], default=None)
        if c["display_status"] and new:
            out.append(
                {
                    "id": str(c["id"]),
                    "name": c["name"].replace("\ufffd", "'"),
                    "lat": float(c["lat"]),
                    "lon": float(c["lon"]),
                    "picture": new["image_name"],
                    "time": when(new["created_at"]),
                }
            )
    return out


def picture(http, name: str) -> bytes:
    r = http.get(f"{API}/uploads/{name}")
    r.raise_for_status()
    return r.content


def crossings(http) -> list[dict]:
    out = []
    for c in _list(http, "crossings"):
        try:
            lat, lon = float(c["lat"]), float(c["lon"])
        except (TypeError, ValueError):
            continue
        out.append({"id": c["id"], "name": c["name"], "lat": lat, "lon": lon, "status": c["status"]})
    return out


def crossing_of(camera: dict, crossings: list[dict]) -> dict | None:
    if not crossings:
        return None
    c = min(crossings, key=lambda c: km(camera["lat"], camera["lon"], c["lat"], c["lon"]))
    return c if km(camera["lat"], camera["lon"], c["lat"], c["lon"]) <= NEAR_KM else None


def rain(http, hours=6, now=None) -> list[dict]:
    """Millimetres of rain at each gauge over the last hours. Gauges silent for 2 hours are left out."""
    now = now or dt.datetime.now(dt.UTC)
    start = f"{now - dt.timedelta(hours=hours):%Y-%m-%dT%H:%M:%SZ}/.."
    r = http.get(USGS, params={"f": "json", "parameter_code": "00045", "bbox": AREA, "datetime": start, "limit": 10000})
    r.raise_for_status()
    return total_rain(r.json()["features"], now)


def total_rain(features: list[dict], now) -> list[dict]:
    sites = {}
    for f in features:
        p = f["properties"]
        if not f.get("geometry") or p["value"] is None:
            continue
        lon, lat = f["geometry"]["coordinates"][:2]
        s = sites.setdefault(p["monitoring_location_id"], {"lat": lat, "lon": lon, "mm": 0.0, "last": when(p["time"])})
        s["mm"] += max(0.0, float(p["value"])) * 25.4
        s["last"] = max(s["last"], when(p["time"]))
    return [s for s in sites.values() if now - s["last"] < dt.timedelta(hours=2)]


def rain_near(camera: dict, gauges: list[dict], n=3) -> float | None:
    """The wettest of the nearest gauges, since storms here are small. None when no gauge is reporting."""
    near = sorted(gauges, key=lambda g: km(camera["lat"], camera["lon"], g["lat"], g["lon"]))[:n]
    return max((g["mm"] for g in near), default=None)
