from __future__ import annotations

import json
import random
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

D = Path(__file__).parent / "data"
D.mkdir(exist_ok=True)
OUT = D / "passages.jsonl"
API = "https://en.wikipedia.org/w/api.php"
UA = "Mozilla/5.0 (compatible; CamoResearch/0.2; +https://example.org/research)"
SKIP_SEC = re.compile(r"^(references|see also|external links|further reading|notes|bibliography|sources|citations|footnotes|works cited|gallery|filmography|discography)$", re.I)


def get(params, tries=8):
    params = {**params, "format": "json", "maxlag": "5"}
    url = API + "?" + urllib.parse.urlencode(params)
    for a in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read().decode("utf-8")
            j = json.loads(body)
            if "error" in j and j["error"].get("code") == "maxlag":
                time.sleep(10)
                continue
            time.sleep(1.0)
            return j
        except Exception as e:
            time.sleep(min(120, 10 * 2 ** a))
    return {}


def clean(t):
    t = re.sub(r"\s+\n", "\n", t or "")
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def trim(t, lo=400, hi=2500):
    t = clean(t)
    if len(t) < lo:
        return None
    if len(t) <= hi:
        return t
    paras = [p for p in t.split("\n") if p.strip()]
    out = ""
    for p in paras:
        if len(out) + len(p) + 1 > hi:
            break
        out = (out + "\n" + p).strip()
    return out if len(out) >= lo else None


def ok_title(t):
    return not re.match(r"^(List of|Lists of|Index of|Outline of|Timeline of|\d{4} in )", t) and "(disambiguation)" not in t


def intros(titles=None, pageids=None):
    p = {"action": "query", "prop": "extracts|pageprops|info", "exintro": "1", "explaintext": "1", "exlimit": "20", "ppprop": "disambiguation", "redirects": "1"}
    if titles:
        p["titles"] = "|".join(titles)
    else:
        p["pageids"] = "|".join(map(str, pageids))
    j = get(p)
    out = []
    for pg in (j.get("query", {}).get("pages", {}) or {}).values():
        if "missing" in pg or "pageprops" in pg and "disambiguation" in pg["pageprops"]:
            continue
        out.append(pg)
    return out


def load():
    seen, n = set(), {}
    if OUT.exists():
        for l in open(OUT, encoding="utf-8"):
            r = json.loads(l)
            seen.add(r["pageid"])
            n[r["stratum"]] = n.get(r["stratum"], 0) + 1
    return seen, n


def write(rec):
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def run_tail(target, seen, have):
    while have < target:
        j = get({"action": "query", "generator": "random", "grnnamespace": "0", "grnfilterredir": "nonredirects", "grnlimit": "20",
                 "prop": "extracts|pageprops|info", "exintro": "1", "explaintext": "1", "exlimit": "20", "ppprop": "disambiguation"})
        for pg in (j.get("query", {}).get("pages", {}) or {}).values():
            if have >= target or pg["pageid"] in seen or not ok_title(pg["title"]):
                continue
            if "pageprops" in pg and "disambiguation" in pg["pageprops"]:
                continue
            t = trim(pg.get("extract", ""))
            if not t:
                continue
            seen.add(pg["pageid"])
            have += 1
            write({"pid": f"tail_{pg['pageid']}", "stratum": "tail", "pageid": pg["pageid"], "title": pg["title"], "text": t, "touched": pg.get("touched")})
        print("tail", have, flush=True)


def run_new(target, seen, have, rng):
    t0 = time.mktime(time.strptime("2025-01-01", "%Y-%m-%d"))
    t1 = time.mktime(time.strptime("2026-09-30", "%Y-%m-%d"))
    while have < target:
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(rng.uniform(t0, t1)))
        j = get({"action": "query", "list": "logevents", "letype": "create", "lenamespace": "0", "lestart": ts, "ledir": "newer", "lelimit": "200"})
        evs = j.get("query", {}).get("logevents", [])
        titles = list({e["title"]: e["timestamp"] for e in evs if ok_title(e["title"])}.items())
        rng.shuffle(titles)
        titles = titles[:60]
        created = dict(titles)
        for i in range(0, len(titles), 20):
            for pg in intros(titles=[t for t, _ in titles[i:i + 20]]):
                if have >= target or pg["pageid"] in seen or not ok_title(pg["title"]):
                    continue
                t = trim(pg.get("extract", ""))
                if not t:
                    continue
                seen.add(pg["pageid"])
                have += 1
                write({"pid": f"new_{pg['pageid']}", "stratum": "new", "pageid": pg["pageid"], "title": pg["title"], "text": t,
                       "created": created.get(pg["title"]), "touched": pg.get("touched")})
        print("new", have, flush=True)


def vital_titles():
    p = D / "vital4_titles.json"
    if p.exists():
        return json.load(open(p, encoding="utf-8"))
    j = get({"action": "query", "list": "allpages", "apnamespace": "4", "apprefix": "Vital articles/Level/4/", "aplimit": "100"})
    pages = [x["title"] for x in j.get("query", {}).get("allpages", []) if not re.search(r"alerts|Archive|/$", x["title"])]
    titles = set()
    for pt in pages:
        cont = {}
        while True:
            j = get({"action": "query", "titles": pt, "prop": "links", "plnamespace": "0", "pllimit": "max", "redirects": "1", **cont})
            for pg in (j.get("query", {}).get("pages", {}) or {}).values():
                for l in pg.get("links", []):
                    titles.add(l["title"])
            if "continue" not in j:
                break
            cont = {k: v for k, v in j["continue"].items()}
    titles = sorted(t for t in titles if ok_title(t))
    json.dump(titles, open(p, "w", encoding="utf-8"))
    print("vital titles", len(titles), "from", len(pages), "pages", flush=True)
    return titles


def sections(txt):
    parts = re.split(r"\n(={2,6})\s*(.+?)\s*\1\n", "\n" + txt)
    return [(parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 2, 3)]


def run_vital(target, seen, have, rng):
    titles = vital_titles()
    rng.shuffle(titles)
    for title in titles:
        if have >= target:
            break
        j = get({"action": "query", "prop": "extracts|info", "explaintext": "1", "exsectionformat": "wiki", "titles": title, "redirects": "1"})
        for pg in (j.get("query", {}).get("pages", {}) or {}).values():
            if "missing" in pg or pg["pageid"] in seen:
                continue
            secs = [(n, b) for n, b in sections(pg.get("extract", "")) if not SKIP_SEC.match(n.strip())]
            paras = [(n, p.strip()) for n, b in secs for p in b.split("\n") if len(p.strip()) >= 250]
            if not paras:
                continue
            n, p = rng.choice(paras)
            idx = [q for _, q in paras].index(p)
            text = p
            k = idx + 1
            while len(text) < 400 and k < len(paras) and paras[k][0] == n:
                text += "\n" + paras[k][1]
                k += 1
            t = trim(text)
            if not t:
                continue
            seen.add(pg["pageid"])
            have += 1
            write({"pid": f"vital_{pg['pageid']}", "stratum": "vital", "pageid": pg["pageid"], "title": pg["title"], "section": n, "text": t, "touched": pg.get("touched")})
        if have % 20 == 0:
            print("vital", have, flush=True)


def main():
    target = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    which = sys.argv[2].split(",") if len(sys.argv) > 2 else ["new", "tail", "vital"]
    seen, n = load()
    rng = random.Random(f"src{target}{sorted(n.items())}")
    if "tail" in which:
        run_tail(target, seen, n.get("tail", 0))
    if "new" in which:
        run_new(target, seen, n.get("new", 0), rng)
    if "vital" in which:
        run_vital(target, seen, n.get("vital", 0), rng)
    print("DONE", load()[1], flush=True)


if __name__ == "__main__":
    main()
