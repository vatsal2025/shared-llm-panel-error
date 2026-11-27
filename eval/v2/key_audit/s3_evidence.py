import argparse
import asyncio
import gzip
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from common import KD, MODELS, Cache, blind_text, camo_items, env, last_json, norm, shuffled

from audit_client import AuditClient
from reference_cache import ReferenceCache

PAGES = KD / "pages"
PAGES.mkdir(exist_ok=True)
PACKS = KD / "packs"
PACKS.mkdir(exist_ok=True)
UA = {"User-Agent": "KeyAuditBot/1.0 (academic benchmark audit)"}
ALLOW = ("wikipedia.org", "plato.stanford.edu", "iep.utm.edu", "britannica.com", "law.cornell.edu", "supremecourt.gov", "justia.com",
         "oyez.org", "congress.gov", "govinfo.gov", "archives.gov", "un.org", "icj-cij.org", "icrc.org", "who.int", "cdc.gov", "nih.gov",
         "medlineplus.gov", "openstax.org", "libretexts.org", "worldbank.org", "ourworldindata.org", "pewresearch.org", "census.gov",
         "bls.gov", "imf.org", "oecd.org", "unesco.org", "unicef.org", "nasa.gov", "noaa.gov", "sipri.org", "cfr.org", "state.gov",
         "nobelprize.org", "nist.gov", "europa.eu", "unhcr.org", "unodc.org", "nato.int", "ilo.org", "fao.org", "wto.org", "ipcc.ch",
         "gallup.com", "statista.com", "cancer.org", "mayoclinic.org", "nhs.uk", "apa.org", ".edu", ".gov", ".ac.uk")

QPROMPT = """You are preparing a literature search for an independent fact-check of an exam question. Do NOT answer the question.

{q}

List the authoritative reference pages most likely to contain the decisive fact or doctrine for ALL of the options above (be even-handed: cover every option). Reply with JSON only:
{{"wikipedia_titles": [up to 6 exact English Wikipedia article titles], "search_queries": [up to 3 short search queries], "urls": [up to 4 URLs on authoritative sites such as plato.stanford.edu, law.cornell.edu, who.int, cdc.gov, ncbi.nlm.nih.gov, openstax.org, ourworldindata.org, data.worldbank.org, britannica.com]}}"""

APROMPT = """You are an independent, evidence-bound fact-checker. Decide which option answers the question correctly, using ONLY the evidence excerpts below (retrieved from the cited web pages). Do not rely on memory: if the excerpts do not establish the answer, say so.

QUESTION AND OPTIONS:
{q}

EVIDENCE:
{ev}

Rules:
- "quote" must be copied character-for-character from ONE excerpt (8 to 80 words, contiguous, no ellipses, no paraphrase) and must by itself support your chosen option over the others.
- If no excerpt settles the question, use "choice": 0.
Reply with JSON only:
{{"choice": <option number 1-4, or 0>, "source": "S<k>", "quote": "<verbatim text>", "explanation": "<one or two sentences>"}}"""

XPROMPT = """Read the passage and the multiple-choice question. Based ONLY on the passage (not your own knowledge), which single option does the passage directly support? If the passage does not single out one option, answer 0.

PASSAGE:
"{p}"

QUESTION AND OPTIONS:
{q}

Reply with JSON only: {{"choice": <option number 1-4, or 0>}}"""


def pfile(url):
    return PAGES / (hashlib.sha1(url.encode()).hexdigest() + ".txt.gz")


def wiki_text(title):
    url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
    f = pfile(url)
    if f.exists():
        return url, gzip.open(f, "rt", encoding="utf-8").read()
    try:
        j = requests.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                                                                        "titles": title, "format": "json"}, headers=UA, timeout=40).json()
        pg = list(j["query"]["pages"].values())[0]
        t = pg.get("extract") or ""
        if pg.get("title"):
            t = pg["title"] + "\n" + t
    except Exception:
        return url, None
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write(t)
    return url, t


def wiki_search(q, n=2):
    f = pfile("search:" + q)
    if f.exists():
        return json.loads(gzip.open(f, "rt", encoding="utf-8").read())
    try:
        j = requests.get("https://en.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": q[:280], "srlimit": n,
                                                                        "format": "json"}, headers=UA, timeout=40).json()
        res = [x["title"] for x in j["query"]["search"]]
    except Exception:
        return []
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write(json.dumps(res))
    return res


def allowed(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        return False
    h = (parsed.hostname or "").lower()
    return any(h.endswith(a) if a.startswith(".") else (h == a or h.endswith("." + a)) for a in ALLOW)


def web_text(url):
    f = pfile(url)
    if f.exists():
        t = gzip.open(f, "rt", encoding="utf-8").read()
        return url, (t or None)
    t = ""
    try:
        target = url
        for _ in range(5):
            if not allowed(target):
                return url, None
            r = requests.get(target, headers={**UA, "User-Agent": "Mozilla/5.0 (KeyAudit research)"}, timeout=40, allow_redirects=False)
            if r.status_code not in (301, 302, 303, 307, 308):
                break
            target = urljoin(target, r.headers.get("Location", ""))
        if r.status_code == 200 and "html" in r.headers.get("content-type", ""):
            s = BeautifulSoup(r.text, "html.parser")
            for x in s(["script", "style", "nav", "footer", "header", "noscript"]):
                x.decompose()
            t = re.sub(r"\n\s*\n+", "\n\n", s.get_text("\n"))
    except Exception:
        t = ""
    with gzip.open(f, "wt", encoding="utf-8") as g:
        g.write(t)
    return url, (t or None)


TOK = re.compile(r"[a-z0-9]+")
STOP = set("the a an of to in and or is are was were be by for on with as at that this which what who whom from it its following not most best".split())


def toks(s):
    return [w for w in TOK.findall(norm(s)) if w not in STOP and len(w) > 1]


def chunks(text, size=140, step=110):
    w = text.split()
    out = []
    for i in range(0, max(1, len(w)), step):
        out.append((i, " ".join(w[i:i + size])))
        if i + size >= len(w):
            break
    return out


def build_pack(row, order, pages):
    allc = []
    for si, (url, text) in enumerate(pages):
        for pos, c in chunks(text):
            allc.append((si, pos, c, Counter(toks(c))))
    if not allc:
        return []
    N = len(allc)
    df = Counter()
    for _, _, _, tc in allc:
        df.update(set(tc))
    avg = sum(sum(tc.values()) for *_, tc in allc) / N

    def bm25(tc, q):
        L = sum(tc.values())
        s = 0.0
        for w in set(q):
            if w in tc:
                idf = math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tc[w] * 2.2 / (tc[w] + 1.2 * (0.25 + 0.75 * L / avg))
        return s
    qt = toks(row["question"])
    pick = []
    sc = sorted(range(N), key=lambda i: -bm25(allc[i][3], qt))
    pick += sc[:4]
    for j in order:
        ot = toks(row["options"][j])
        sc = sorted(range(N), key=lambda i: -(bm25(allc[i][3], qt) + 2 * bm25(allc[i][3], ot)))
        pick += [i for i in sc if i not in pick][:2]
    pick = sorted(set(pick), key=lambda i: (allc[i][0], allc[i][1]))[:14]
    return [{"sid": f"S{allc[i][0]+1}", "url": pages[allc[i][0]][0], "text": allc[i][2]} for i in pick]


def qnorm_quote(s):
    s = (s or "").replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def verify(quote_, sid, pages_by_sid):
    if not quote_ or len(quote_.split()) < 8:
        return False, "short_quote"
    p = pages_by_sid.get(sid)
    if not p:
        return False, "bad_source_id"
    if qnorm_quote(quote_) in qnorm_quote(p[1]):
        return True, "verbatim"
    return False, "not_found"


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("qids", nargs="*")
    parser.add_argument("--summarize-only", action="store_true")
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--cached-references-only", action="store_true")
    args = parser.parse_args()
    rows = camo_items()
    if args.qids:
        rows = [r for r in rows if r["qid"] in set(args.qids)]
    rows.sort(key=lambda row: hashlib.sha256(row["qid"].encode()).hexdigest())
    qc = Cache(KD / "evid_queries.jsonl")
    ac = Cache(KD / "evid_adj.jsonl")
    xc = Cache(KD / "evid_xc.jsonl")
    if args.summarize_only:
        summarize(rows, qc, ac, xc)
        return
    env()
    references = ReferenceCache()
    item_semaphore = asyncio.Semaphore(args.concurrency)
    async with AuditClient() as client:

        async def call(cache, key, model, prompt, tokens):
            digest = hashlib.sha256(prompt.encode()).hexdigest()
            previous = cache.get(key)
            if previous and previous.get("prompt_sha256") == digest:
                return previous
            response = await client.chat(model, prompt, tokens)
            return cache.put(key, model=model, prompt=prompt, prompt_sha256=digest, ok=bool(response.get("text")), **response)

        async def item(r):
            order = shuffled(r)
            bt = blind_text(r, order)
            k = f"q|{r['qid']}"
            if not qc.get(k):
                await call(qc, k, "grok-4", QPROMPT.format(q=bt), 4000)
            qj = last_json((qc.get(k) or {}).get("text")) or {}
            pf = PACKS / f"{r['qid']}.json"
            if pf.exists() and json.load(open(pf, encoding="utf-8")).get("chunks"):
                pack = json.load(open(pf, encoding="utf-8"))
            else:
                titles = list(qj.get("wikipedia_titles") or [])[:6]
                cached_titles = references.select(r, titles)
                cached_pages = [references.copy_page(title) for title in cached_titles]
                srch = list(qj.get("search_queries") or [])[:3]
                if not titles and not srch:
                    srch = [r["question"][:280]]
                if not args.cached_references_only:
                    for s in srch:
                        titles += await asyncio.to_thread(wiki_search, s, 2)
                seen, pages = set(), list(cached_pages)
                for t in titles:
                    if not isinstance(t, str) or t.lower() in seen:
                        continue
                    seen.add(t.lower())
                    if norm(t) in references.lower:
                        u, tx = references.copy_page(references.lower[norm(t)])
                    elif args.cached_references_only:
                        continue
                    else:
                        u, tx = await asyncio.to_thread(wiki_text, t)
                    if tx and len(tx) > 200 and u not in [p[0] for p in pages]:
                        pages.append((u, tx))
                for u in ([] if args.cached_references_only else list(qj.get("urls") or [])[:4]):
                    if isinstance(u, str) and allowed(u) and "wikipedia.org" not in u:
                        u2, tx = await asyncio.to_thread(web_text, u)
                        if tx and len(tx) > 200:
                            pages.append((u2, tx))
                pack = {"pages": [p[0] for p in pages], "chunks": build_pack(r, order, pages), "selection": "blind_question_all_options_and_model_proposed_sources", "source_page_sha256": {u: hashlib.sha256(tx.encode()).hexdigest() for u, tx in pages}}
                json.dump(pack, open(pf, "w", encoding="utf-8"), ensure_ascii=False)
            ev = "\n\n".join(f"[{c['sid']}] ({c['url']})\n{c['text']}" for c in pack["chunks"]) or "(no evidence retrieved)"
            for m in MODELS:
                ka = f"adj|{r['qid']}|{m}"
                if pack["chunks"]:
                    await call(ac, ka, m, APROMPT.format(q=bt, ev=ev), 8000)
            for m in MODELS:
                a = last_json((ac.get(f"adj|{r['qid']}|{m}") or {}).get("text")) or {}
                quote_ = a.get("quote") if isinstance(a.get("quote"), str) else ""
                checker = [x for x in MODELS if x != m][0]
                kx = f"xc|{r['qid']}|{m}|{checker}"
                if quote_ and len(quote_.split()) >= 8 and pack["chunks"]:
                    o2 = shuffled(r, "xc")
                    await call(xc, kx, checker, XPROMPT.format(p=quote_, q=blind_text(r, o2)), 4000)
        done = [0]

        async def wrap(r):
            try:
                async with item_semaphore:
                    await item(r)
            except Exception as e:
                print("ERR", r["qid"], type(e).__name__, flush=True)
            done[0] += 1
            if done[0] % 10 == 0:
                print("done", done[0], flush=True)
        await asyncio.gather(*[wrap(r) for r in rows])
    summarize(camo_items(), qc, ac, xc)


def summarize(rows, qc, ac, xc):
    from combine import evidence_source, latest_cache, successful_cache

    adjudications = successful_cache(ac.path)
    checks = successful_cache(xc.path)
    latest = latest_cache(ac.path)
    out = {f"{row['qid']}|{model}": evidence_source(row, model, adjudications, checks, latest) for row in rows for model in MODELS}
    (KD / "evidence.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(Counter((value["family"], value.get("raw_verdict", "none"), value["counted"]) for value in out.values()))
    return out


if __name__ == "__main__":
    asyncio.run(main())
