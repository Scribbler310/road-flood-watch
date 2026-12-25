"""Build eval_v2: eval_v1, plus 60 more locked pictures, with the second-look answers replacing earlier ones."""

import collections
import csv
import hashlib
import json
from pathlib import Path

from freeze_eval import OUTPUT, latest

OUT = Path("labels/eval_v2.csv")


def answers(queue_file, label_file):
    """Each queued picture with its last answer. Fails if any picture has none."""
    queue = json.loads(Path(queue_file).read_text())
    with open(label_file, encoding="utf8", newline="") as f:
        last = latest(csv.DictReader(f))
    return [{**q, "label": last[n]["label"], "rain": last[n]["rain"]} for n, q in enumerate(queue)]


def merge(first, extra, review):
    """Later answers win. "origin" says which round the label in use came from."""
    rows = {r["path"]: {**r, "origin": "v1"} for r in first}
    rows |= {r["path"]: {**r, "origin": "extra"} for r in extra}
    for r in review:
        rows[r["path"]] |= {"label": r["label"], "rain": r["rain"], "origin": "review"}
    return [{**r, "output": OUTPUT[r["label"]]} for r in rows.values()]


if __name__ == "__main__":
    with open("labels/eval_v1.csv", encoding="utf8", newline="") as f:
        first = list(csv.DictReader(f))
    fields = [*first[0], "origin"]
    rows = merge(
        first,
        answers("labels/queue_v2.json", "labels/labels_v2.csv"),
        answers("labels/queue_review.json", "labels/labels_review.csv"),
    )
    for r in rows:
        r["sha256"] = hashlib.sha256(Path(r["path"]).read_bytes()).hexdigest()
    with open(OUT, "x", encoding="utf8", newline="") as f:  # "x" refuses to overwrite
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)
    for split in ("locked", "tune"):
        part = [r for r in rows if r["split"] == split]
        print(split, len(part), *(dict(collections.Counter(r[k] for r in part)) for k in ("output", "label", "night")))
    print("frozen:", OUT, len(rows), hashlib.sha256(OUT.read_bytes()).hexdigest())
