from __future__ import annotations

import asyncio
import sys

from common import CHECK1, OBOOK, PROXIES, WRITE, Runner, candidates, mt_proxy, obook_letter, passages, qtext, render, source_valid, writer_for


async def main(limit):
    ps = passages()[:limit]
    async with Runner(48) as R:
        jobs = []
        for idx, p in enumerate(ps):
            if not source_valid(p):
                continue
            w = writer_for(idx)
            jobs.append(R.call(f"write|{p['pid']}|{w}", w, WRITE.format(title=p["title"], text=p["text"]), 8000))
        await R.run(jobs, "write")
        cands, funnel = candidates(R.done)
        cands = [c for c in cands if c["idx"] < limit]
        print("funnel", dict(funnel), "g1 pass", len(cands), flush=True)
        byid = {p["pid"]: p for p in ps}
        jobs = [R.call(f"ob1|{c['qid']}", CHECK1, OBOOK.format(title=c["title"], text=byid[c["qid"]]["text"], q=qtext(c)), 8000) for c in cands]
        await R.run(jobs, "g2")
        g2 = [c for c in cands if obook_letter(R.done.get(f"ob1|{c['qid']}")) == c["key"]]
        print("g2 pass", len(g2), flush=True)
        jobs = [R.call(f"proxy|{c['qid']}|{m}", m, render(c), mt_proxy(m)) for c in g2 for m in PROXIES]
        await R.run(jobs, "proxy")
    print("DONE", flush=True)


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1])))
