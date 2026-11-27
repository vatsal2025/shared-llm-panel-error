from __future__ import annotations

import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from pathlib import Path
import json as _json

UA = {"User-Agent": "llm-verification-research/1.0 (academic; anonymous submission)"}
API = "https://en.wikipedia.org/w/api.php?"
CACHE = Path(__file__).resolve().parent / "data" / "wiki_cache.jsonl"
STOP = set("the a an of to in and or is are was were which what who whom for on with by as at from that this these those be it its not no following best most least does do did can could would should has have had been being than then there their they them he she his her you your we our i if so such into about all any each both more other some only also may might must will shall one two true false statement statements".split())
_lock = threading.Lock()
_mem = {}
_last = [0.0]
GAP = 1.1


def _load():
    CACHE.parent.mkdir(exist_ok=True)
    if not CACHE.exists():
        return
    for line in CACHE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = _json.loads(line)
            _mem[(r["t"], r["k"])] = r["v"]


_load()


def _put(t, k, v):
    with _lock:
        _mem[(t, k)] = v
        with open(CACHE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": t, "k": k, "v": v}, ensure_ascii=False) + "\n")


def _get(url):
    for i in range(8):
        with _lock:
            wait = GAP - (time.time() - _last[0])
            _last[0] = time.time() + max(0, wait)
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            ra = e.headers.get("retry-after") if e.headers else None
            pause = float(ra) + 1 if ra and ra.isdigit() else 10 * (i + 1)
            with _lock:
                _last[0] = max(_last[0], time.time() + pause)
            time.sleep(pause)
        except Exception:
            time.sleep(3 * (i + 1))
    return None


def kw(s, n=10):
    w = [x for x in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-']+", s) if x.lower() not in STOP]
    return " ".join(w[:n])


def search(q, n=3):
    q = q.strip()
    if not q:
        return []
    k = f"{q}|{n}"
    if ("s", k) in _mem:
        return _mem[("s", k)]
    j = _get(API + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q, "srlimit": str(n), "srnamespace": "0", "format": "json"}))
    if j is None:
        return []
    v = [x["title"] for x in (j.get("query") or {}).get("search", [])]
    _put("s", k, v)
    return v


def clean(w):
    w = re.sub(r"<!--[\s\S]*?-->", "", w)
    w = re.sub(r"<ref[^>/]*/>", "", w)
    w = re.sub(r"<ref[\s\S]*?</ref>", "", w)
    for _ in range(6):
        w2 = re.sub(r"\{\{[^{}]*\}\}", "", w)
        w2 = re.sub(r"\{\|[\s\S]*?\|\}", "", w2)
        if w2 == w:
            break
        w = w2
    w = re.sub(r"\[\[(?:File|Image|Category):[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", "", w)
    w = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"\[\[([^\]]*)\]\]", r"\1", w)
    w = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", w)
    w = re.sub(r"<[^>]+>", "", w)
    w = re.sub(r"'{2,}", "", w)
    w = re.sub(r"^[*#:;]+\s*", "", w, flags=re.M)
    cut = re.search(r"^==\s*(See also|References|External links|Further reading|Notes|Bibliography|Sources)\s*==", w, flags=re.M)
    return (w[:cut.start()] if cut else w)[:80000]


def fetch(titles):
    need = [t for t in dict.fromkeys(titles) if ("p", t) not in _mem]
    for i in range(0, len(need), 10):
        batch = need[i:i + 10]
        j = _get(API + urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": "1", "titles": "|".join(batch), "format": "json", "formatversion": "2"}))
        if j is None:
            continue
        qy = j.get("query") or {}
        alias = {}
        for n in qy.get("normalized", []) + qy.get("redirects", []):
            alias.setdefault(n["to"], []).append(n["from"])
        got = {}
        for pg in qy.get("pages", []):
            t = pg.get("title", "")
            rv = (pg.get("revisions") or [{}])[0]
            txt = clean(((rv.get("slots") or {}).get("main") or {}).get("content", ""))
            got[t] = txt
            for a in alias.get(t, []):
                got[a] = txt
                for b in alias.get(a, []):
                    got[b] = txt
        for t in batch:
            _put("p", t, got.get(t, ""))


def page(title):
    if ("p", title) not in _mem:
        fetch([title])
    return _mem.get(("p", title), "")


def toks(s):
    return [w.lower() for w in re.findall(r"[A-Za-z0-9]+", s) if w.lower() not in STOP and len(w) > 1]


def chunks(title, text, size=110):
    out = []
    for para in re.split(r"\n+", text):
        para = para.strip()
        if not para or para.startswith("=="):
            continue
        w = para.split()
        for i in range(0, len(w), size):
            seg = " ".join(w[i:i + size])
            if len(seg.split()) >= 15:
                out.append((title, seg))
    return out


def bm25(passages, query, k1=1.4, b=0.75):
    docs = [toks(p[1]) for p in passages]
    if not docs:
        return []
    N = len(docs)
    avg = sum(len(d) for d in docs) / N
    df = Counter(t for d in docs for t in set(d))
    q = Counter(query)
    out = []
    for d in docs:
        tf = Counter(d)
        s = 0.0
        for t, qn in q.items():
            if t not in tf:
                continue
            idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
            s += qn * idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avg))
        out.append(s)
    return out


def select(passages, it, extra="", top=4, max_words=1100):
    if not passages:
        return []
    qt = toks(it["question"]) * 2 + [t for o in it["options"] for t in toks(o)] + toks(extra)
    s = bm25(passages, qt)
    order = sorted(range(len(passages)), key=lambda i: -s[i])
    pick = [i for i in order[:top] if s[i] > 0]
    for o in it["options"]:
        so = bm25(passages, toks(o) * 2 + toks(it["question"]))
        best = max(range(len(passages)), key=lambda i: so[i])
        if so[best] > 0 and best not in pick:
            pick.append(best)
    out, n = [], 0
    for i in pick:
        w = len(passages[i][1].split())
        if n + w > max_words:
            break
        out.append(passages[i])
        n += w
    return out


def gather(titles):
    fetch(titles)
    ps = []
    for t in dict.fromkeys(titles):
        ps += chunks(t, page(t))
    return ps


def render(sel):
    return "\n\n".join(f"[{t}] {s}" for t, s in sel)


def retrieve_symmetric(it):
    q0 = kw(it["question"], 12)
    titles = search(q0, 3) or search(kw(it["question"], 6), 3)
    for o in it["options"]:
        titles += search((kw(o, 6) + " " + kw(it["question"], 4)).strip(), 2)
    titles = list(dict.fromkeys(titles))[:12]
    sel = select(gather(titles), it)
    return {"titles": titles, "passages": sel}


def retrieve_queries(it, queries):
    titles = []
    for q in queries[:4]:
        titles += search(q, 3)
    titles = list(dict.fromkeys(titles))[:12]
    sel = select(gather(titles), it, extra=" ".join(queries), top=5)
    return {"titles": titles, "passages": sel}
