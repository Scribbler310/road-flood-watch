"""Check the finished labels, then freeze them as eval_v1. A frozen set is never changed; fixes go into eval_v2."""

import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

OUTPUT = {"dry": "clear", "wet": "clear", "puddle": "clear", "part": "water", "covered": "water", "unsure": "not sure"}
OUT = Path("labels/eval_v1.csv")


def latest(rows) -> dict[int, dict]:
    """The last answer for each picture is the one that counts."""
    return {int(r["n"]): r for r in rows}


def agreement(queue, answers) -> list[tuple[str, str]]:
    """First and second answer for each picture shown twice."""
    first = {q["path"]: answers[n]["label"] for n, q in enumerate(queue) if not q.get("repeat") and not q.get("skip")}
    return [(first[q["path"]], answers[n]["label"]) for n, q in enumerate(queue) if q.get("repeat")]


if __name__ == "__main__":
    queue = json.loads(Path("labels/queue.json").read_text())
    with open("labels/labels.csv", encoding="utf8", newline="") as f:
        answers = latest(csv.DictReader(f))
    missing = [n for n in range(len(queue)) if n not in answers and not queue[n].get("skip")]
    if missing:
        raise SystemExit(f"{len(missing)} pictures still have no label")
    twice = agreement(queue, answers)
    print(
        f"repeats: same label {sum(a == b for a, b in twice)} of {len(twice)},",
        f"same output {sum(OUTPUT[a] == OUTPUT[b] for a, b in twice)} of {len(twice)}",
    )
    rows = []
    for n, q in enumerate(queue):
        if q.get("repeat") or q.get("skip"):
            continue
        a = answers[n]
        rows.append(
            {
                **{k: q[k] for k in ("path", "camera", "place", "split", "time_utc", "night", "published")},
                "label": a["label"],
                "output": OUTPUT[a["label"]],
                "rain": a["rain"],
                "sha256": hashlib.sha256(Path(q["path"]).read_bytes()).hexdigest(),
            }
        )
    for key in ("label", "output"):
        for split in ("tune", "locked"):
            print(split, key, dict(collections.Counter(r[key] for r in rows if r["split"] == split)))
    print("worth a second look (dataset and label disagree strongly):")
    for r in rows:
        if (r["published"], r["label"]) in {("not_flooded", "covered"), ("not_flooded", "part"), ("flooded", "dry")}:
            print(" ", r["published"], "->", r["label"], r["path"])
    if "--freeze" in sys.argv:
        with open(OUT, "x", encoding="utf8", newline="") as f:  # "x" refuses to overwrite
            w = csv.DictWriter(f, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        print("frozen:", OUT, len(rows))
