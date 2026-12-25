"""Choose 60 more pictures from the locked camera for eval_v2: ones the dataset calls flooded, spread over days."""

import collections
import csv
import json
import random
from pathlib import Path

DST = Path("labels/queue_v2.json")
COUNT = 60
KEEP = ("path", "camera", "place", "time_utc", "night", "published")


def pick(rows, n, rng):
    """Take one picture per day in turn, so long floods do not crowd out short ones."""
    days = collections.defaultdict(list)
    for r in rows:
        days[r["time_utc"][:10]].append(r)
    queues = [rng.sample(days[d], len(days[d])) for d in sorted(days)]
    out = []
    while len(out) < n and any(queues):
        for q in queues:
            if q and len(out) < n:
                out.append(q.pop())
    return rng.sample(out, len(out))


if __name__ == "__main__":
    if DST.exists():
        raise SystemExit(f"{DST} exists. Changing it would orphan labels already made.")
    used = {r["path"] for r in csv.DictReader(open("labels/eval_v1.csv", encoding="utf8"))}
    pool = [r for r in csv.DictReader(open("data/tinycam/pool.csv", encoding="utf8")) if Path(r["path"]).exists()]
    rows = [r for r in pool if r["place"] == "BF" and r["published"] == "flooded" and r["path"] not in used]
    chosen = pick(rows, COUNT, random.Random(1))
    DST.write_text(json.dumps([{k: r[k] for k in KEEP} | {"split": "locked"} for r in chosen], indent=0))
    print(len(chosen), "of", len(rows), dict(collections.Counter(r["time_utc"][:10] for r in chosen)))
    print("night", dict(collections.Counter(r["night"] for r in chosen)))
