"""PostgreSQL: numbers and text only, never pictures. Rows wait in memory while the database is away.

The waiting-queue idea comes from highway-monitor's store.py.
"""

import psycopg
from psycopg.types.json import Jsonb

SCHEMA = """
CREATE TABLE IF NOT EXISTS camera (
    id text PRIMARY KEY, name text NOT NULL, lat double precision NOT NULL, lon double precision NOT NULL,
    crossing_id integer, road jsonb NOT NULL, state text NOT NULL DEFAULT 'starting', note text NOT NULL DEFAULT '',
    seen timestamptz, updated timestamptz NOT NULL DEFAULT now()
);
-- One row per picture looked at. score is null when the road could not be seen.
CREATE TABLE IF NOT EXISTS reading (
    camera_id text REFERENCES camera, time timestamptz, score real, cut real NOT NULL, state text NOT NULL,
    note text NOT NULL, night boolean NOT NULL, had_reference boolean NOT NULL, crossing text, rain_mm real,
    ms real NOT NULL, model text NOT NULL, PRIMARY KEY (camera_id, time)
);
-- score is what the alert line is applied to. raw is the same without the usual water for this time of day.
ALTER TABLE reading ADD COLUMN IF NOT EXISTS raw real;
-- verdict is what the person at the screen said: water or false alarm.
CREATE TABLE IF NOT EXISTS alert (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, camera_id text REFERENCES camera, started timestamptz NOT NULL,
    ended timestamptz, peak real NOT NULL, night boolean NOT NULL, rain_mm real, crossing text,
    verdict text CHECK (verdict IN ('water', 'false alarm')), UNIQUE (camera_id, started)
);
-- Every change the city makes to a crossing, plus the first status seen after a start.
CREATE TABLE IF NOT EXISTS closure (
    crossing_id integer, name text NOT NULL, lat double precision NOT NULL, lon double precision NOT NULL,
    status text NOT NULL, first_seen boolean NOT NULL, time timestamptz, PRIMARY KEY (crossing_id, time)
);
"""


class Store:
    def __init__(self, url: str):
        self.url, self.waiting = url, []

    def statuses(self) -> dict[int, str]:
        """The last logged status of each crossing, so a restart does not log the same closure again."""
        with psycopg.connect(self.url, connect_timeout=5) as db:
            db.execute(SCHEMA)
            return dict(
                db.execute(
                    "SELECT DISTINCT ON (crossing_id) crossing_id, status FROM closure ORDER BY crossing_id, time DESC"
                )
            )

    def setup(self, cams: list[dict]) -> None:
        with psycopg.connect(self.url, connect_timeout=5) as db:
            db.execute(SCHEMA)
            db.execute("UPDATE camera SET state = 'stopped'")
            # An alert left open by a stop ends at that camera's last picture. Water still there starts a new one.
            db.execute(
                "UPDATE alert SET ended = COALESCE((SELECT max(time) FROM reading r"
                " WHERE r.camera_id = alert.camera_id), started) WHERE ended IS NULL"
            )
            for c in cams:
                db.execute(
                    "INSERT INTO camera (id, name, lat, lon, crossing_id, road) VALUES (%s, %s, %s, %s, %s, %s)"
                    " ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, lat = EXCLUDED.lat, lon = EXCLUDED.lon,"
                    " crossing_id = EXCLUDED.crossing_id, road = EXCLUDED.road, state = 'starting', updated = now()",
                    (c["id"], c["name"], c["lat"], c["lon"], c["crossing_id"], Jsonb(c["road"])),
                )

    def add(self, sql: str, args: tuple) -> None:
        self.waiting.append((sql, args))

    def state(self, camera: str, state: str, note: str, seen) -> None:
        self.add(
            "UPDATE camera SET state = %s, note = %s, seen = COALESCE(%s, seen), updated = now() WHERE id = %s",
            (state, note, seen, camera),
        )

    def reading(self, camera, time, **r) -> None:
        cols = ("score", "raw", "cut", "state", "note", "night", "had_reference", "crossing", "rain_mm", "ms", "model")
        self.add(
            f"INSERT INTO reading (camera_id, time, {', '.join(cols)}) VALUES ({', '.join(['%s'] * 13)})"
            " ON CONFLICT DO NOTHING",
            (camera, time, *(r[c] for c in cols)),
        )

    def alert(self, camera, started, ended, peak, night, rain_mm, crossing) -> None:
        self.add(
            "INSERT INTO alert (camera_id, started, ended, peak, night, rain_mm, crossing)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s)"
            " ON CONFLICT (camera_id, started) DO UPDATE SET ended = EXCLUDED.ended, peak = EXCLUDED.peak",
            (camera, started, ended, peak, night, rain_mm, crossing),
        )

    def closure(self, c: dict, first: bool, time) -> None:
        self.add(
            "INSERT INTO closure VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (c["id"], c["name"], c["lat"], c["lon"], c["status"], first, time),
        )

    def flush(self) -> bool:
        """Write everything in one go. If the database is away, all of it stays for the next try."""
        if not self.waiting:
            return True
        try:
            with psycopg.connect(self.url, connect_timeout=3) as db:
                for sql, args in self.waiting:
                    db.execute(sql, args)
        except psycopg.OperationalError:
            return False
        self.waiting.clear()
        return True
