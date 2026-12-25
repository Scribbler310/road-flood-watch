"""API over the stored numbers. The only thing it can change is a person's verdict on an alert."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException, Query, Response
from psycopg.rows import dict_row
from pydantic import BaseModel

app = FastAPI(title="Road flood watch")
REPLAYS = Path(os.environ.get("REPLAY_DIR", "data/replay"))
# Time watched: from one picture to the next, but a gap over 10 minutes means nobody was watching.
WATCHED = """
    SELECT camera_id, sum(CASE WHEN gap <= interval '10 minutes' AND state <> 'not sure'
        THEN extract(epoch FROM gap) ELSE 0 END) / 3600 AS hours,
        count(*) AS pictures, count(*) FILTER (WHERE state = 'not sure') AS not_sure
    FROM (SELECT camera_id, state, lead(time) OVER (PARTITION BY camera_id ORDER BY time) - time AS gap FROM reading
          WHERE time > now() - make_interval(days => %s)) r GROUP BY camera_id"""


class CameraOut(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    road: list[list[tuple[float, float]]]
    state: str
    note: str
    seen: datetime | None
    updated: datetime
    score: float | None
    cut: float | None
    crossing: str | None
    rain_mm: float | None
    hours: float
    pictures: int
    not_sure: int


class ReadingOut(BaseModel):
    time: datetime
    score: float | None
    cut: float
    state: str
    note: str


class AlertOut(BaseModel):
    id: int
    camera_id: str
    name: str
    started: datetime
    ended: datetime | None
    peak: float
    night: bool
    rain_mm: float | None
    crossing: str | None
    verdict: str | None


class Verdict(BaseModel):
    verdict: Literal["water", "false alarm"] | None


class ClosureOut(BaseModel):
    crossing_id: int
    name: str
    lat: float
    lon: float
    status: str
    first_seen: bool
    time: datetime


class Summary(BaseModel):
    cameras: int
    hours: float
    pictures: int
    not_sure: int
    alerts: int
    confirmed: int
    false_alarms: int
    unreviewed: int
    false_alarms_per_camera_week: float | None  # null until one camera-week has been watched


def query(sql: str, args: tuple = ()) -> list[dict]:
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3, row_factory=dict_row) as db:
            return db.execute(sql, args).fetchall()
    except psycopg.Error as e:
        raise HTTPException(503, "database not available") from e


@app.get("/healthz")
def healthz() -> dict:
    query("SELECT 1")
    return {"status": "ok"}


@app.get("/cameras")
def cameras() -> list[CameraOut]:
    return query(
        f"""SELECT c.*, r.score, r.cut, r.crossing, r.rain_mm, COALESCE(w.hours, 0) AS hours,
                   COALESCE(w.pictures, 0) AS pictures, COALESCE(w.not_sure, 0) AS not_sure
            FROM camera c
            LEFT JOIN LATERAL (SELECT * FROM reading WHERE camera_id = c.id ORDER BY time DESC LIMIT 1) r ON true
            LEFT JOIN ({WATCHED}) w ON w.camera_id = c.id
            ORDER BY c.name""",
        (7,),
    )


@app.get("/cameras/{camera_id}/readings")
def readings(camera_id: str, hours: int = Query(12, ge=1, le=168)) -> list[ReadingOut]:
    if not query("SELECT 1 FROM camera WHERE id = %s", (camera_id,)):
        raise HTTPException(404, "no such camera")
    return query(
        "SELECT time, score, cut, state, note FROM reading"
        " WHERE camera_id = %s AND time > now() - make_interval(hours => %s) ORDER BY time",
        (camera_id, hours),
    )


@app.get("/alerts")
def alerts(days: int = Query(7, ge=1, le=90)) -> list[AlertOut]:
    """Open alerts first, then the newest."""
    return query(
        """SELECT a.*, c.name FROM alert a JOIN camera c ON c.id = a.camera_id
           WHERE a.started > now() - make_interval(days => %s) OR a.ended IS NULL
           ORDER BY a.ended IS NOT NULL, a.started DESC LIMIT 500""",
        (days,),
    )


@app.post("/alerts/{alert_id}/verdict")
def verdict(alert_id: int, v: Verdict) -> dict:
    if not query("UPDATE alert SET verdict = %s WHERE id = %s RETURNING id", (v.verdict, alert_id)):
        raise HTTPException(404, "no such alert")
    return {"id": alert_id, "verdict": v.verdict}


@app.get("/closures")
def closures(days: int = Query(30, ge=1, le=365)) -> list[ClosureOut]:
    return query(
        "SELECT * FROM closure WHERE time > now() - make_interval(days => %s) ORDER BY time DESC LIMIT 1000", (days,)
    )


@app.get("/summary")
def summary(days: int = Query(30, ge=1, le=365)) -> Summary:
    w = query(
        "SELECT count(*) FILTER (WHERE pictures > 0) AS cameras, COALESCE(sum(hours), 0) AS hours,"
        f" COALESCE(sum(pictures), 0) AS pictures, COALESCE(sum(not_sure), 0) AS not_sure FROM ({WATCHED}) w",
        (days,),
    )[0]
    a = query(
        """SELECT count(*) AS alerts, count(*) FILTER (WHERE verdict = 'water') AS confirmed,
                  count(*) FILTER (WHERE verdict = 'false alarm') AS false_alarms,
                  count(*) FILTER (WHERE verdict IS NULL) AS unreviewed
           FROM alert WHERE started > now() - make_interval(days => %s)""",
        (days,),
    )[0]
    weeks = float(w["hours"]) / 168
    return Summary(**w, **a, false_alarms_per_camera_week=a["false_alarms"] / weeks if weeks >= 1 else None)


@app.get("/metrics")
def metrics() -> Response:
    """Prometheus text."""
    lines = ["# TYPE flood_cameras gauge"]
    for r in query("SELECT state, count(*) AS n FROM camera GROUP BY state"):
        lines.append(f'flood_cameras{{state="{r["state"]}"}} {r["n"]}')
    r = query(
        "SELECT (SELECT count(*) FROM alert WHERE ended IS NULL) AS open, (SELECT count(*) FROM reading) AS pictures,"
        " (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY ms) FROM reading"
        "  WHERE time > now() - interval '1 hour') AS ms"
    )[0]
    lines += ["# TYPE flood_open_alerts gauge", f"flood_open_alerts {r['open']}"]
    lines += ["# TYPE flood_pictures_total counter", f"flood_pictures_total {r['pictures']}"]
    if r["ms"] is not None:
        lines += ["# TYPE flood_model_ms gauge", f"flood_model_ms {r['ms']:.1f}"]
    return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/replays")
def replays() -> list[dict]:
    """Recorded floods that can be played back. The pictures are served by nginx."""
    out = []
    for f in sorted(REPLAYS.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf8"))
        out.append({"id": f.stem, "title": d["title"], "steps": len(d["steps"])})
    return out


@app.get("/replays/{name}")
def replay(name: str) -> dict:
    found = {f.stem: f for f in REPLAYS.glob("*.json")}  # only names that exist, never a path from outside
    if name not in found:
        raise HTTPException(404, "no such replay")
    return json.loads(found[name].read_text(encoding="utf8"))
