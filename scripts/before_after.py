"""Tagged failures from the recordings: how many still raise an alert when the live rules run over all of it."""

import json
from collections import defaultdict
from pathlib import Path

from evaluate import commit
from play import facts, play, rows

from flood import data
from flood.live.state import Rules

if __name__ == "__main__":
    fails = {r["path"]: r for r in data.read("labels/failures.csv") if r["source"] == "recording"}
    out = defaultdict(lambda: {"kind": "", "single_picture": 0, "alert_level": 0, "alert_level_by_time": 0})
    for cam in ("TIMESTAMP", "CAM_CB_03", "CAM_BF_01"):
        todo = rows(cam)
        got = facts(cam, todo)
        for name, by_time in (("alert_level", False), ("alert_level_by_time", True)):
            for s in play(cam, todo, got, Rules(), True, by_time):
                f = fails.get(s["picture"])
                if not f or f["cause"] in ("dataset label", "unclear"):
                    continue
                o = out[f["cause"]]
                o["kind"] = f["kind"]
                o["single_picture"] += by_time
                o[name] += (s["state"] == "water") == (f["kind"] == "false alarm")
    for k, v in sorted(out.items(), key=lambda x: -x[1]["single_picture"]):
        print(k, v)
    Path("results/before_after.json").write_text(json.dumps({"commit": commit(), "still_wrong": out}, indent=1) + "\n")
