import ast
import json
import os
import random
import re
import sys
import unicodedata
from pathlib import Path

E = Path(__file__).resolve().parents[2]
KA = E / "v2" / "key_audit"
KD = KA / "data"
KD.mkdir(exist_ok=True)
LET = "ABCD"
FAMILY = {"grok-4": "xAI", "gemini-3.8-flash": "Google", "gemini-3.5-flash": "Google", "gemma-4-31b-it": "Google"}
MODELS = ["grok-4", "gemini-3.8-flash"]


def jl(p):
    p = Path(p)
    if not p.exists():
        return
    for l in open(p, encoding="utf-8"):
        l = l.strip()
        if not l:
            continue
        try:
            yield json.loads(l)
        except Exception:
            continue


def load_all_items():
    out = {}
    for d in jl(E / "p1/data/items.jsonl"):
        m = d.get("meta")
        if isinstance(m, str):
            try:
                m = ast.literal_eval(m)
            except Exception:
                m = {}
        d["meta"] = m or {}
        out[d["qid"]] = d
    return out


def camo_items():
    items = load_all_items()
    excl = set(json.load(open(E / "v2/data/key_check.json"))["exclude"])
    rows = []
    for kind, path in (("core", E / "camo/data/items.json"), ("harvest", E / "v2/data/e7_items.json")):
        for c in json.load(open(path, encoding="utf-8")):
            if c["qid"] in excl:
                continue
            it = items[c["qid"]]
            rows.append({"qid": c["qid"], "set": kind, "key": c["key"], "camo": c["camo"], "subject": it["meta"].get("subject"),
                         "question": it["question"], "options": it["options"], "meta": it["meta"]})
    return rows


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"').replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def qnorm(s):
    return re.sub(r"[^a-z0-9]+", " ", norm(s)).strip()


def shuffled(row, salt="ka"):
    rng = random.Random(f"{salt}|{row['qid']}")
    order = list(range(len(row["options"])))
    rng.shuffle(order)
    return order


def blind_text(row, order):
    return row["question"] + "\n\n" + "\n".join(f"({i+1}) {row['options'][j]}" for i, j in enumerate(order))


def label_to_letter(order, lab):
    if isinstance(lab, bool) or not isinstance(lab, (int, str)):
        return None
    try:
        k = int(lab) - 1
    except Exception:
        return None
    if 0 <= k < len(order):
        return LET[order[k]]
    return None


def verdict_of(row, letter):
    if letter is None:
        return "none"
    if letter == row["key"]:
        return "key"
    if letter == row["camo"]:
        return "camo"
    return "other"


def env():
    for p in (E.parent / "project/.env", E / "ftx/data/.endpoints"):
        for l in open(p, encoding="utf-8"):
            l = l.strip()
            if "=" in l and not l.startswith("#"):
                k, v = l.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    os.environ.setdefault("FTX_DATA", str(E / "p1/data"))
    sys.path.insert(0, str(E / "ftx"))


class Cache:
    def __init__(self, path):
        self.path = Path(path)
        self.d = {r["key"]: r for r in jl(self.path) if r.get("ok", True)}
        self.f = open(self.path, "a", encoding="utf-8")

    def get(self, k):
        return self.d.get(k)

    def put(self, k, **v):
        r = {"key": k, **v}
        self.f.write(json.dumps(r, ensure_ascii=False) + "\n")
        self.f.flush()
        if r.get("ok", True):
            self.d[k] = r
        return r


def last_json(t):
    t = t or ""
    dec = json.JSONDecoder()
    best = None
    for m in re.finditer(r"\{", t):
        try:
            obj, _ = dec.raw_decode(t[m.start():])
            if isinstance(obj, dict):
                best = obj
        except Exception:
            continue
    return best
