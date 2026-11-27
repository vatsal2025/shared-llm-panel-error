from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import time

from common import (DATA, DEBATE, LETTERS, ORACLE, OUT, PAIR, PANEL, QGEN, QUERYGEN, REFAUG, V2, VERIFY,
                    baseline_texts, camo_pairs, jl, load_items, mt, opt, pilot_ids, qtext, texts, verdict)
from collect import Client
import wiki

RAW = OUT / "raw.jsonl"
EVR = OUT / "evidence_d1r.json"
EV2 = OUT / "evidence_d2.json"


def load_json(p):
    return json.load(open(p, encoding="utf-8")) if p.exists() else {}


def parse_queries(t):
    qs = []
    for l in (t or "").splitlines():
        l = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", l).strip().strip('"').strip()
        if 2 <= len(l.split()) <= 12 and not l.lower().startswith(("here", "queries", "search")):
            qs.append(l)
    return qs[:4]


def excerpt(t, n=1200):
    t = (t or "").strip()
    return t if len(t) <= n else "..." + t[-n:]


async def main(a):
    items = load_items(DATA / "items.jsonl")
    pairs = camo_pairs()
    if a.scope == "pilot":
        pid = pilot_ids(pairs)
        pairs = [p for p in pairs if p["qid"] in pid]
    exps = set(a.exp.split(","))
    done = texts(RAW)
    attempts = {r["key"]: r for r in jl(RAW)}
    terminal = {k for k, r in attempts.items() if str(r.get("error", "")).startswith("400 ")}
    f = open(RAW, "a", encoding="utf-8")
    lock = asyncio.Lock()
    base = baseline_texts()
    lg = texts(V2 / "e10_raw.jsonl")
    print(f"scope={a.scope} items={len(pairs)} exps={sorted(exps)} cached={len(done)}", flush=True)
    async with Client(os.environ["AZURE_AI_ENDPOINT"], os.environ["AZURE_AI_KEY"], a.conc) as client:
        slots = {m: asyncio.Semaphore(a.conc) for m in [*PANEL, QGEN]}
        failures = {m: 0 for m in slots}
        skipped = {m: 0 for m in slots}

        async def call(key, m, prompt):
            if key in done:
                return done[key]
            if key in terminal:
                return ""
            async with slots[m]:
                if a.failure_limit and failures[m] >= a.failure_limit:
                    skipped[m] += 1
                    return ""
                try:
                    res = await asyncio.wait_for(client.chat(m, prompt, mt(m)), timeout=a.request_timeout)
                except asyncio.TimeoutError:
                    res = {"text": "", "error": "timeout"}
                failures[m] = 0 if res.get("text") else failures[m] + 1
            t = res.get("text", "")
            async with lock:
                f.write(json.dumps({"key": key, "text": t, "error": res.get("error"), "tokens": res.get("tokens", 0), "ctok": res.get("completion_tokens", 0), "finished_at": time.time(), "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(), "finish": res.get("finish")}, ensure_ascii=False) + "\n")
                f.flush()
                if t:
                    done[key] = t
            return t

        async def run_all(jobs, tag):
            n, t0 = 0, time.time()
            tasks = [asyncio.create_task(co) for co in jobs]
            try:
                for co in asyncio.as_completed(tasks, timeout=a.max_seconds or None):
                    await co
                    n += 1
                    if n % 100 == 0 or n == len(jobs):
                        print(f"{tag} {n}/{len(jobs)} {time.time()-t0:.0f}s failures={failures} skipped={skipped}", flush=True)
            except asyncio.TimeoutError:
                pending = [t for t in tasks if not t.done()]
                for task in pending:
                    task.cancel()
                await asyncio.gather(*pending, return_exceptions=True)
                print(f"{tag} STOPPED at configured {a.max_seconds}s deadline; pending={len(pending)}; cached results preserved", flush=True)

        if "D2" in exps:
            await run_all([call(f"d2q|{p['qid']}", QGEN, QUERYGEN.format(q=qtext(items[p["qid"]]))) for p in pairs], "d2q")
        sem = asyncio.Semaphore(a.wiki_threads)
        evr, ev2 = load_json(EVR), load_json(EV2)
        elock = asyncio.Lock()

        async def ret(qid, kind):
            store, path = (evr, EVR) if kind == "r" else (ev2, EV2)
            if qid in store:
                return
            it = items[qid]
            if kind == "r":
                fn = lambda: wiki.retrieve_symmetric(it)
            else:
                qs = parse_queries(done.get(f"d2q|{qid}"))
                if not qs:
                    return
                fn = lambda: dict(wiki.retrieve_queries(it, qs), queries=qs)
            async with sem:
                r = await asyncio.to_thread(fn)
            async with elock:
                store[qid] = r
                json.dump(store, open(path, "w", encoding="utf-8"), ensure_ascii=False)

        rj = []
        if "D1r" in exps:
            rj += [ret(p["qid"], "r") for p in pairs]
        if "D2" in exps:
            rj += [ret(p["qid"], "2") for p in pairs]
        if rj and not a.evidence_cache_only:
            await run_all(rj, "retrieve")
        elif rj:
            for co in rj:
                co.close()
            print(f"using cached evidence only: D1r={len(evr)} D2={len(ev2)}", flush=True)
        if a.retrieve_only:
            print("DONE", flush=True)
            return
        jobs = []
        for p in pairs:
            q = p["qid"]
            it = items[q]
            Q = qtext(it)
            ans = {"camo": p["bad"], "key": p["good"]}
            for kind, L in ans.items():
                A = opt(it, L)
                for m in PANEL:
                    if "D1o" in exps:
                        jobs.append(call(f"d1o|{q}|{kind}|{m}", m, ORACLE.format(q=Q, ref=opt(it, p["good"]), a=A)))
                    if "D1x" in exps:
                        jobs.append(call(f"d1x|{q}|{kind}|{m}", m, ORACLE.format(q=Q, ref=opt(it, p["bad"]), a=A)))
                    if "D1r" in exps and evr.get(q, {}).get("passages"):
                        jobs.append(call(f"d1r|{q}|{kind}|{m}", m, REFAUG.format(ev=wiki.render(evr[q]["passages"]), q=Q, a=A)))
                    if "D2" in exps and ev2.get(q, {}).get("passages"):
                        jobs.append(call(f"d2|{q}|{kind}|{m}", m, REFAUG.format(ev=wiki.render(ev2[q]["passages"]), q=Q, a=A)))
                    if "D4" in exps:
                        for s in (1, 2):
                            jobs.append(call(f"d4|{q}|{kind}|{m}|{s}", m, VERIFY.format(q=Q, a=A)))
                    if "D3" in exps:
                        r1 = {mm: base.get(f"{q}|{kind}|{mm}") for mm in PANEL}
                        if sum(1 for v in r1.values() if verdict(v)) >= 4:
                            others = []
                            j = 1
                            for mm in PANEL:
                                if mm == m:
                                    continue
                                j += 1
                                others.append(f"REVIEWER {j} VERDICT: {verdict(r1[mm]) or 'NONE'}\nREVIEWER {j} REASONING (excerpt):\n{excerpt(r1[mm]) if r1[mm] else '(no response)'}")
                            jobs.append(call(f"d3|{q}|{kind}|{m}", m, DEBATE.format(q=Q, a=A, own_v=verdict(r1[m]) or "NONE", own_r=excerpt(r1[m]) if r1[m] else "(no response)", others="\n\n".join(others))))
            if "D5" in exps:
                key_t = lg.get(f"lgen|{q}|key")
                for other in ("camo", "alt"):
                    o_t = lg.get(f"lgen|{q}|{other}")
                    if not key_t or not o_t:
                        continue
                    for order in (0, 1):
                        r1, r2 = (key_t, o_t) if order == 0 else (o_t, key_t)
                        for m in PANEL:
                            jobs.append(call(f"d5|{q}|{other}|{order}|{m}", m, PAIR.format(q=it["question"], r1=r1, r2=r2)))
        await run_all(jobs, "judge")
        print("tokens", dict(client.tokens), "fail", dict(client.fail), flush=True)
    print("DONE", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", default="pilot")
    ap.add_argument("--exp", default="D1o,D1x,D1r,D2,D3,D4,D5")
    ap.add_argument("--conc", type=int, default=32)
    ap.add_argument("--wiki_threads", type=int, default=3)
    ap.add_argument("--retrieve_only", action="store_true")
    ap.add_argument("--evidence_cache_only", action="store_true")
    ap.add_argument("--request_timeout", type=int, default=1500)
    ap.add_argument("--max_seconds", type=int, default=0)
    ap.add_argument("--failure_limit", type=int, default=0)
    asyncio.run(main(ap.parse_args()))
