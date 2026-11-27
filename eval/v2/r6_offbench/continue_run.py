from __future__ import annotations

import asyncio
import json
import sys

import finish
import gen
from common import D, RAW, build, jl, load_decon, passages


def main():
    if (D / "H.json").exists() or any(row["key"].startswith("pv|") for row in jl(RAW)):
        raise RuntimeError("Selection is already frozen; do not resume generation. Use offline analysis after the writer exits, or explicitly coordinated panel recovery within the original clock.")
    limit = int(sys.argv[1])
    transcript = D / f"continue_{limit}.log"
    print(f"Continuation transcript: {transcript}", flush=True)
    sys.stdout = transcript.open("a", encoding="utf-8", buffering=1)
    sys.stderr = sys.stdout
    if len(passages()) < limit:
        raise RuntimeError("Sourcing is not complete for the requested candidate limit")
    records = list(jl(RAW))
    seen = {r["key"] for r in records}
    with RAW.open("a", encoding="utf-8") as stream:
        for row in jl(D / "pilot_g4_raw.jsonl"):
            if row["key"] not in seen:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                seen.add(row["key"])
    asyncio.run(gen.main(limit))
    done = {r["key"]: r["text"] for r in jl(RAW) if r.get("text")}
    state = build(done, load_decon(), 300)
    (D / "pilot_summary.json").write_text(json.dumps({"funnel": dict(state[-1]), "pilot_harvest": len(state[3]), "original_pilot_attempts": 300, "valid_pilot_sources": 222, "harvest_qids": [c["qid"] for c in state[3]]}, indent=2), encoding="utf-8")
    finish.main()


if __name__ == "__main__":
    main()
