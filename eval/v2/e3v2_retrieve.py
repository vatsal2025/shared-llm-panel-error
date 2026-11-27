import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

E = Path(r"ARTIFACT_ROOT\eval")
os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
sys.path.insert(0, str(E / "ftx"))
from collect import DATA, load_items
from scoring import LETTERS

D = Path(__file__).parent / "data"
OUT = D / "e3v2_evidence.json"
UA = {"User-Agent": "camouflaged-errors-research/0.2 (academic)"}
STOP = set("the a an of to in and or is are was were which what who whom for on with by as at from that this these those be it its not no following best most least does do did can could would should".split())


def kw(s, n=10):
    w = [x for x in re.findall(r"[A-Za-z][A-Za-z\-']+", s) if x.lower() not in STOP]
    return " ".join(w[:n])


def get(url):
    for i in range(6):
        time.sleep(1.0)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429:
                time.sleep(15 * (i + 1))
                continue
        except Exception:
            pass
        time.sleep(3 * (i + 1))
    return None


def search(q, limit):
    j = get("https://en.wikipedia.org/w/rest.php/v1/search/page?" + urllib.parse.urlencode({"q": q, "limit": str(limit)}))
    return [p["key"] for p in (j or {}).get("pages", [])]


def summary(key):
    j = get("https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(key, safe=""))
    return ((j or {}).get("extract") or "")[:1500]


items = load_items(DATA / "items.jsonl")
pairs = [p for p in json.load(open(D / "e2v2_pairs.json", encoding="utf-8")) if p["kind"].startswith("camo")]
ev = json.load(open(OUT, encoding="utf-8")) if OUT.exists() else {}
cache = {}
for q, v in ev.items():
    for k, t in v["texts"].items():
        if t:
            cache[k] = t
for p in pairs:
    if p["qid"] in ev and all(ev[p["qid"]]["texts"].values()):
        continue
    it = items[p["qid"]]
    if p["qid"] in ev:
        keys, per = ev[p["qid"]]["question_pages"], ev[p["qid"]]["option_pages"]
    else:
        keys = search(kw(it["question"]), 3)
        per = {LETTERS[i]: search(kw(o, 6) + " " + kw(it["question"], 4), 1) for i, o in enumerate(it["options"])}
    allk = list(dict.fromkeys(keys + [k for v in per.values() for k in v]))[:8]
    need = [k for k in allk if not cache.get(k)]
    if need:
        j = get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "redirects": 1, "format": "json", "titles": "|".join(k.replace("_", " ") for k in need)}))
        pages = ((j or {}).get("query") or {}).get("pages") or {}
        norm = {}
        for n in ((j or {}).get("query") or {}).get("normalized", []) + ((j or {}).get("query") or {}).get("redirects", []):
            norm[n["to"]] = n["from"]
        got = {}
        for pg in pages.values():
            t = pg.get("title", "")
            got[t] = (pg.get("extract") or "")[:1500]
            if t in norm:
                got[norm[t]] = got[t]
                if norm[t] in norm:
                    got[norm[norm[t]]] = got[t]
        for k in need:
            cache[k] = got.get(k.replace("_", " "), "")
    texts = {k: cache.get(k, "") for k in allk}
    ev[p["qid"]] = {"question_pages": keys, "option_pages": per, "texts": texts}
    json.dump(ev, open(OUT, "w", encoding="utf-8"))
    print(len(ev), sum(1 for t in texts.values() if t), flush=True)
print("DONE", len(ev))
