from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from collect import DATA, RAW, arm_files, code_block, load_items, run_python
from scoring import extract


def main():
    items = load_items(DATA / "items.jsonl")
    recs = []
    for p in arm_files("pot"):
        if p.name.endswith("__reexec.jsonl"):
            continue
        for l in open(p, encoding="utf-8"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r.get("text") and r["qid"] in items and (r.get("final") == "__exec_fail__" or r.get("ans") is None):
                recs.append(r)
    print(f"re-executing {len(recs)} PoT programs")

    def one(r):
        code = code_block(r["text"])
        out = run_python(code) if code else None
        it = items[r["qid"]]
        n = dict(r)
        n["exec_out"] = out
        n["ans"] = extract(it, f"Answer: {out}") if out else None
        n["final"] = None if out is not None else "__exec_fail__"
        n["reexec"] = True
        return n

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, recs))
    with open(RAW / "pot__reexec.jsonl", "w", encoding="utf-8") as f:
        for n in res:
            f.write(json.dumps(n, ensure_ascii=False) + "\n")
    fails = sum(n["final"] == "__exec_fail__" for n in res)
    print(f"done; exec failures now {fails}/{len(res)} ({fails/len(res)*100:.1f}%)")


if __name__ == "__main__":
    main()
