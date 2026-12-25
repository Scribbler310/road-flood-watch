"""Queue a second look at locked pictures whose labels may clash, in time order so similar ones sit together.

Takes every "part" picture, and both pictures of any pair within 30 minutes whose outputs differ.
"""

import csv
import json
from datetime import datetime
from pathlib import Path

from freeze_eval import OUTPUT, latest

DST = Path("labels/queue_review.json")
KEEP = ("path", "camera", "place", "split", "time_utc", "night", "published")


def clashes(rows, minutes=30) -> set[str]:
    """Paths of neighbours in time whose outputs differ. Rows must be sorted by time."""
    out = set()
    for a, b in zip(rows, rows[1:], strict=False):
        gap = datetime.fromisoformat(b["time_utc"]) - datetime.fromisoformat(a["time_utc"])
        if gap.total_seconds() <= minutes * 60 and OUTPUT[a["label"]] != OUTPUT[b["label"]]:
            out |= {a["path"], b["path"]}
    return out


if __name__ == "__main__":
    if DST.exists():
        raise SystemExit(f"{DST} exists. Changing it would orphan labels already made.")
    rows = [r for r in csv.DictReader(open("labels/eval_v1.csv", encoding="utf8")) if r["split"] == "locked"]
    queue = json.loads(Path("labels/queue_v2.json").read_text())
    extra = latest(csv.DictReader(open("labels/labels_v2.csv", encoding="utf8")))
    rows += [{**q, "label": extra[n]["label"]} for n, q in enumerate(queue)]
    rows.sort(key=lambda r: r["time_utc"])
    bad = clashes(rows)
    todo = [r for r in rows if r["path"] in bad or r["label"] == "part"]
    DST.write_text(json.dumps([{k: r[k] for k in KEEP} for r in todo], indent=0))
    print(len(rows), "locked pictures,", len(bad), "clash,", len(todo), "to look at again")
