from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from common import D, candidates, jl, toks

CORPUS = D / "bench_corpus.jsonl"
EMB = D / "bench_emb.npy"
OUT = D / "decon.json"
EMB_T, NG8_T = 0.80, 0.5
METHOD = "full-item-8gram-redux-2026-10-19"


def grams(t, n):
    return {" ".join(t[i:i + n]) for i in range(len(t) - n + 1)}


def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")


def corpus():
    return list(jl(CORPUS)) + list(jl(D / "bench_extra.jsonl"))


def bench_emb(rows, m):
    if EMB.exists():
        e = np.load(EMB, mmap_mode="r")
        if len(e) == len(rows):
            return [e]
        if len(e) < len(rows):
            extra_path = D / "bench_extra_emb.npy"
            extra = np.load(extra_path, mmap_mode="r") if extra_path.exists() else None
            if extra is None or len(extra) != len(rows) - len(e):
                extra = m.encode([r["q"][:1000] for r in rows[len(e):]], batch_size=128, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True).astype(np.float16)
                np.save(extra_path, extra)
            return [e, extra]
    e = m.encode([r["q"][:1000] for r in rows], batch_size=256, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True).astype(np.float16)
    np.save(EMB, e)
    return [e]


def check(items):
    prev = json.load(open(OUT, encoding="utf-8")) if OUT.exists() else {}
    todo = [c for c in items if prev.get(c["qid"], {}).get("method") != METHOD]
    if not todo:
        return prev
    rows = corpus()
    m = model()
    E = bench_emb(rows, m)
    g13 = defaultdict(set)
    g8 = defaultdict(set)
    n8 = {}
    for i, c in enumerate(todo):
        full = toks(c["question"] + " " + " ".join(c["options"]))
        for g in grams(full, 13):
            g13[g].add(i)
        q8 = grams(toks(c["question"]), 8)
        n8[i] = len(q8)
        for g in q8:
            g8[g].add(i)
    hit13 = defaultdict(list)
    best8 = defaultdict(float)
    best8src = {}
    for r in rows:
        t = toks(r["q"] + " " + " ".join(r["o"]))
        for g in grams(t, 13):
            for i in g13.get(g, ()):
                hit13[i].append(r["src"])
        cnt = defaultdict(int)
        for g in grams(t, 8):
            for i in g8.get(g, ()):
                cnt[i] += 1
        for i, k in cnt.items():
            f = k / n8[i]
            if f > best8[i]:
                best8[i], best8src[i] = f, r["src"]
    Q = m.encode([c["question"] for c in todo], batch_size=128, normalize_embeddings=True, convert_to_numpy=True).astype(np.float32)
    best, arg = np.full(len(todo), -1.0), np.zeros(len(todo), int)
    offset = 0
    for part in E:
        for s in range(0, len(part), 10000):
            sim = Q @ part[s:s + 10000].astype(np.float32).T
            j = sim.argmax(1)
            v = sim[np.arange(len(todo)), j]
            upd = v > best
            best[upd], arg[upd] = v[upd], j[upd] + s + offset
        offset += len(part)
    for i, c in enumerate(todo):
        prev[c["qid"]] = {"method": METHOD, "ng13": sorted(set(hit13.get(i, []))), "ng8": round(best8.get(i, 0.0), 3), "ng8_src": best8src.get(i),
                          "emb": round(float(best[i]), 4), "emb_src": rows[arg[i]]["src"], "emb_q": rows[arg[i]]["q"][:300],
                          "pass": not hit13.get(i) and best8.get(i, 0.0) < NG8_T and float(best[i]) < EMB_T}
    json.dump(prev, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return prev


def main():
    done = {r["key"]: r["text"] for r in jl(D / "raw.jsonl") if r.get("text")}
    cands, _ = candidates(done)
    res = check(cands)
    print("checked", len(res), "pass", sum(v["pass"] for v in res.values()), flush=True)


if __name__ == "__main__":
    main()
