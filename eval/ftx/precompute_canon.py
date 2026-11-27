from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import analyze
from analyze import Votes
from collect import DATA, STRATEGIES, load_items

ARMS = ["cot", "pot", "perm", "debate", "moa"] + [f"strat_{s}" for s in STRATEGIES]


def main():
    items = load_items(DATA / "items.jsonl")
    V = Votes(items)
    t0 = time.time()
    for a in ARMS:
        V.arm(a)
        print(f"{a} loaded ({len(V.arm(a))} records) {time.time()-t0:.0f}s", flush=True)
        analyze.CANON.save()
    print(f"memo entries {len(analyze.CANON.memo)}", flush=True)


if __name__ == "__main__":
    main()
