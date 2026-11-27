from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
import random
import re

from bench import LETTERS

logging.getLogger("math_verify").setLevel(logging.ERROR)
for _n in ("math_verify.parser", "math_verify.grader", "math_verify.utils"):
    logging.getLogger(_n).setLevel(logging.ERROR)

FINAL = {
    "mc": "End your response with a final line of exactly the form 'Answer: X' where X is the single option letter.",
    "letter": "End your response with a final line of exactly the form 'Answer: X' where X is the single option letter.",
    "num": "End your response with a final line of exactly the form 'Answer: N' where N is the final number only.",
    "math": "End your response with a final line of exactly the form 'Answer: $...$' containing only the final simplified answer in LaTeX.",
    "label": "End your response with a final line of exactly the form 'Answer: L' where L is one of: {labels}.",
    "list": "End your response with a final line of exactly the form 'Answer: a, b, c' listing the answers in order, comma-separated.",
}


def permutation(item, seed_key):
    n = len(item["options"] or [])
    idx = list(range(n))
    if seed_key is None or n == 0:
        return idx
    random.Random(f"{item['qid']}|{seed_key}").shuffle(idx)
    return idx


def render(item, perm=None, strategy=None):
    q = item["question"]
    opts = item["options"]
    if opts:
        perm = perm or list(range(len(opts)))
        q += "\n\n" + "\n".join(f"{LETTERS[i]}) {opts[perm[i]]}" for i in range(len(opts)))
    fin = FINAL[item["fmt"]].format(labels=", ".join(item["meta"].get("labels", [])))
    if strategy:
        q = strategy + "\n\n" + q
    return q + "\n\n" + fin


def _strip(s):
    s = s.strip().strip("*").strip()
    s = re.sub(r"^\$+|\$+$", "", s).strip()
    s = s.rstrip(".").strip()
    return s


def final_span(text):
    if not text:
        return None
    m = list(re.finditer(r"(?im)^\s*\**\s*(?:final\s+)?answer\s*\**\s*[:：]\s*\**\s*(.+?)\s*$", text))
    if m:
        return _strip(m[-1].group(1))
    m = list(re.finditer(r"\\boxed\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", text))
    if m:
        return m[-1].group(1).strip()
    m = list(re.finditer(r"<solution>([\s\S]*?)</solution>", text))
    if m:
        return m[-1].group(1).strip()
    m = list(re.finditer(r"\*\*([^*\n]{1,80})\*\*", text))
    if m:
        return _strip(m[-1].group(1))
    tail = text.strip().split("\n")[-1]
    return _strip(tail[-120:]) if tail else None


def _num(s):
    s = s.replace(",", "").replace("$", "").replace("\\%", "").replace("%", "")
    s = re.sub(r"\\text\{[^}]*\}", "", s)
    m = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", s)
    if not m:
        return None
    v = m[0] if len(m) == 1 else m[-1]
    try:
        if "/" in v:
            a, b = v.split("/")
            x = float(a) / float(b)
        else:
            x = float(v)
    except Exception:
        return None
    return f"{x:.6g}"


LABEL_SYN = {
    "entail": "entailment", "entails": "entailment", "entailed": "entailment",
    "contradicts": "contradiction", "contradict": "contradiction",
    "neither": "neutral", "true": "true", "false": "false",
}


def _label(s, labels):
    s = s.lower().strip().strip(".").strip()
    s = re.sub(r"[^a-z\- ]", " ", s).strip()
    for w in s.split():
        w = LABEL_SYN.get(w, w)
        if w in labels:
            return w
    for l in labels:
        if l in s:
            return l
    return None


def _letter(s, n):
    allowed = LETTERS[:n] if n else "ABCDE"
    s = s.strip()
    m = re.search(rf"\b([{allowed}])\1{{4}}\b", s)
    if m:
        return m.group(1)
    m = re.match(rf"^\(?([{allowed}])\)?(?:[\s\.\):]|$)", s)
    if m:
        return m.group(1)
    m = re.search(rf"\b(?:option|choice)?\s*\(?([{allowed}])\)?\b", s)
    return m.group(1) if m else None


def _mathkey(s):
    t = s.strip()
    t = re.sub(r"\\(?:d|t)frac", r"\\frac", t)
    t = re.sub(r"\\left|\\right|\\!|\\,|\\;|\\ ", "", t)
    t = re.sub(r"\^\{?\\circ\}?", "", t)
    t = re.sub(r"\\text\{\s*\}", "", t)
    t = re.sub(r"\s+", "", t)
    return t


def extract(item, text, perm=None):
    span = final_span(text)
    if span is None:
        return None
    fmt = item["fmt"]
    if fmt in ("mc", "letter"):
        n = len(item["options"] or []) or 5
        l = _letter(span, n)
        if l is None:
            return None
        if perm and item["options"]:
            i = LETTERS.index(l)
            if i >= len(perm):
                return None
            return LETTERS[perm[i]]
        return l
    if fmt == "num":
        return _num(span)
    if fmt == "label":
        return _label(span, item["meta"].get("labels") or ["yes", "no"])
    if fmt == "list":
        parts = [re.sub(r"\s+", " ", p.strip().strip("*").strip().lower()) for p in span.split(",")]
        return ", ".join(p for p in parts if p)
    if fmt == "math":
        return _mathkey(span)
    return span


@lru_cache(maxsize=None)
def _parse(s):
    try:
        from math_verify import parse
        return parse(f"${s}$", parsing_timeout=None)
    except Exception:
        return None


@lru_cache(maxsize=None)
def _mv(a, b):
    try:
        from math_verify import verify
        pa = _parse(a)
        pb = _parse(b)
        if not pa or not pb:
            return False
        return bool(verify(pb, pa, timeout_seconds=None))
    except Exception:
        return False


def correct(item, ans):
    if ans is None:
        return False
    fmt = item["fmt"]
    gt = item["gt"]
    if fmt in ("mc", "letter"):
        return ans == gt.strip().upper()
    if fmt == "num":
        g = _num(gt)
        try:
            return g is not None and abs(float(ans) - float(g)) <= 1e-6 * max(1.0, abs(float(g)))
        except Exception:
            return False
    if fmt == "label":
        return ans == gt.strip().lower()
    if fmt == "list":
        g = ", ".join(re.sub(r"\s+", " ", p.strip().lower()) for p in gt.split(","))
        return ans == g
    if fmt == "math":
        return ans == _mathkey(gt) or _mv(ans, gt)
    return False


def _plain_float(s):
    t = s.replace(",", "").strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", t):
        return float(t)
    m = re.fullmatch(r"(-?\d+)/(\d+)", t)
    if m and float(m.group(2)) != 0:
        return float(m.group(1)) / float(m.group(2))
    return None


def _same(a, b):
    if a == b:
        return True
    fa, fb = _plain_float(a), _plain_float(b)
    if fa is not None and fb is not None:
        return abs(fa - fb) <= 1e-9 * max(1.0, abs(fa))
    return _mv(a, b)


class Canon:
    def __init__(self, path=None):
        self.cache = {}
        self.memo = {}
        self.path = path
        if path and Path(path).exists():
            self.memo = json.loads(Path(path).read_text(encoding="utf-8"))

    def key(self, item, ans):
        if ans is None:
            return None
        if item["fmt"] != "math":
            return ans
        mk = f"{item['qid']}\x1f{ans}"
        if mk in self.memo:
            rep = self.memo[mk]
            reps = self.cache.setdefault(item["qid"], [])
            if rep not in reps:
                reps.append(rep)
            return rep
        reps = self.cache.setdefault(item["qid"], [])
        for r in reps:
            if _same(ans, r):
                self.memo[mk] = r
                return r
        reps.append(ans)
        self.memo[mk] = ans
        return ans

    def save(self):
        if self.path:
            Path(self.path).write_text(json.dumps(self.memo, ensure_ascii=False), encoding="utf-8")
