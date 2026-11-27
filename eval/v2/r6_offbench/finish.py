from __future__ import annotations

import asyncio
import hashlib
import json
from datetime import datetime, timezone

import analyze
import decon
import judge
from common import D, RAW, build, jl, load_decon


def snapshot():
    done = {r["key"]: r["text"] for r in jl(RAW) if r.get("text")}
    return done, build(done, load_decon())


def main():
    done, state = snapshot()
    if any(row["key"].startswith("pv|") for row in jl(RAW)):
        raise RuntimeError("Panel measurement already exists; use explicit cached analysis instead of refreezing selection")
    decon.check(state[0])
    asyncio.run(judge.main("g4", None))
    done, state = snapshot()
    H, funnel = state[3], state[4]
    if len(H) < 130:
        print("Harvest below the registered 130-item target; stopping before panel measurement for bounded next-batch assessment:", dict(funnel), flush=True)
        return
    frozen = {"time_utc": datetime.now(timezone.utc).isoformat(), "funnel": dict(funnel), "harvest_qids": [c["qid"] for c in H], "raw_sha256_before_panel": hashlib.sha256(RAW.read_bytes()).hexdigest(), "decon_sha256": hashlib.sha256((D / "decon.json").read_bytes()).hexdigest()}
    (D / "selection_before_panel.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")
    asyncio.run(judge.main("freeze", None))
    print("Selection frozen before panel:", dict(funnel), flush=True)
    asyncio.run(judge.main("all", None))
    analyze.main()


if __name__ == "__main__":
    main()
