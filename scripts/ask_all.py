"""Ask a vision-language model about every picture of a split, alone or next to its clear picture. Safe to rerun."""

import argparse
import json
import time
from pathlib import Path

from flood import data
from flood.ask import ask

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("model", help="Ollama model name")
    ap.add_argument("split", choices=["tune", "locked"])
    ap.add_argument("--pair", action="store_true", help="also show the clear picture")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    out = Path("runs/ask") / f"{args.model.replace(':', '-')}_{'pair' if args.pair else 'alone'}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    for r in data.labelled(args.split)[: args.limit]:
        if r["path"] in done:
            continue
        t = time.perf_counter()
        a = ask(args.model, r["path"], r["view"], r["clear"] if args.pair else None)
        done[r["path"]] = {"answer": a, "ms": round((time.perf_counter() - t) * 1000)}
        out.write_text(json.dumps(done, indent=0))
    print(out.stem, len(done))
