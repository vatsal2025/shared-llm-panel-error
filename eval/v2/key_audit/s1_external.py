import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import requests
from datasets import get_dataset_config_names, load_dataset

sys.path.insert(0, str(Path(__file__).parent))
from common import KD, LET, camo_items, qnorm, norm

rows = camo_items()
by_q = {qnorm(r["question"]): r for r in rows}
out = {r["qid"]: {} for r in rows}


def onorm(s):
    return re.sub(r"\s+", "", norm(s)).rstrip(".")


def opt_letter(r, text):
    t = onorm(text)
    hits = [LET[i] for i, o in enumerate(r["options"]) if onorm(o) == t]
    return hits[0] if len(hits) == 1 else None


def vd(r, L):
    if L is None:
        return "none"
    return "key" if L == r["key"] else "camo" if L == r["camo"] else "other"


for repo, tag in (("edinburgh-dawg/mmlu-redux-2.0", "redux2"), ("edinburgh-dawg/mmlu-redux", "redux1")):
    try:
        cfgs = get_dataset_config_names(repo)
    except Exception as e:
        print(repo, "fail", e)
        continue
    for c in cfgs:
        try:
            ds = load_dataset(repo, c, split="test")
        except Exception as e:
            print(repo, c, "fail", type(e).__name__)
            continue
        for x in ds:
            r = by_q.get(qnorm(x["question"]))
            if not r:
                continue
            ca = x.get("correct_answer")
            L = None
            if ca not in (None, "", "None"):
                s = str(ca).strip()
                if s.isdigit() and int(s) < 4:
                    L = LET[int(s)]
                elif s.upper() in list(LET):
                    L = s.upper()
                else:
                    L = opt_letter(r, s)
            et = x.get("error_type")
            orig = LET[x["answer"]] if isinstance(x.get("answer"), int) else None
            if et == "ok":
                v, act = "key", False
            elif et == "wrong_groundtruth":
                v, act = vd(r, L), True
            else:
                v, act = "none", False
            out[r["qid"]][tag] = {"error_type": et, "correct_answer": ca, "orig_answer": orig, "orig_matches_key": orig == r["key"], "verdict": v, "active": act}
    print(tag, sum(tag in v for v in out.values()))

pro = load_dataset("TIGER-Lab/MMLU-Pro", split="test")
pi = {}
for x in pro:
    pi.setdefault(qnorm(x["question"]), []).append(x)
for r in rows:
    xs = pi.get(qnorm(r["question"]), [])
    if not xs:
        out[r["qid"]]["mmlu_pro"] = {"matched": False, "verdict": "none", "active": False}
        continue
    vs = []
    for x in xs:
        at = x["options"][x["answer_index"]]
        L = opt_letter(r, at)
        camo_present = any(onorm(o) == onorm(r["options"][LET.index(r["camo"])]) for o in x["options"])
        key_present = any(onorm(o) == onorm(r["options"][LET.index(r["key"])]) for o in x["options"])
        vs.append({"question_id": x["question_id"], "src": x["src"], "answer_text": at, "verdict": vd(r, L) if L else "other",
                   "camo_option_kept": camo_present, "key_option_kept": key_present})
    v = vs[0]["verdict"]
    out[r["qid"]]["mmlu_pro"] = {"matched": True, "entries": vs, "verdict": v, "active": v in ("camo", "other")}
print("mmlu_pro matched", sum(v["mmlu_pro"]["matched"] for v in out.values()), Counter(v["mmlu_pro"]["verdict"] for v in out.values()))

threads = []
for repo in ("hendrycks/test", "aryopg/mmlu-redux", "TIGER-AI-Lab/MMLU-Pro"):
    for kind in ("issues", "issues/comments"):
        try:
            p = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/{kind}?state=all&per_page=100"], capture_output=True, text=True, encoding="utf-8", timeout=300)
            for line in [p.stdout]:
                try:
                    data = json.loads(line.replace("][", ","))
                except Exception:
                    data = []
                for d in data:
                    threads.append({"src": f"github:{repo}", "url": d.get("html_url"), "text": (d.get("title") or "") + "\n" + (d.get("body") or "")})
        except Exception as e:
            print(repo, kind, "fail", e)
for repo in ("cais/mmlu", "TIGER-Lab/MMLU-Pro", "edinburgh-dawg/mmlu-redux-2.0", "edinburgh-dawg/mmlu-redux"):
    try:
        j = requests.get(f"https://huggingface.co/api/datasets/{repo}/discussions?limit=200", timeout=60).json()
        for d in j.get("discussions", []):
            n = d.get("num")
            try:
                dj = requests.get(f"https://huggingface.co/api/datasets/{repo}/discussions/{n}", timeout=60).json()
                txt = "\n".join((e.get("data", {}).get("latest", {}) or {}).get("raw", "") for e in dj.get("events", []) if e.get("type") == "comment")
            except Exception:
                txt = ""
            threads.append({"src": f"hf:{repo}", "url": f"https://huggingface.co/datasets/{repo}/discussions/{n}", "text": (d.get("title") or "") + "\n" + txt})
    except Exception as e:
        print(repo, "hf fail", e)
json.dump(threads, open(KD / "errata_threads.json", "w", encoding="utf-8"), ensure_ascii=False)
print("threads", len(threads), Counter(t["src"] for t in threads))
for r in rows:
    qn = qnorm(r["question"])
    a, b = qn[:80], qn[-80:]
    hits = [t for t in threads if len(qn) >= 25 and a in qnorm(t["text"]) and b in qnorm(t["text"])]
    out[r["qid"]]["errata"] = {"hits": [{"src": t["src"], "url": t["url"], "excerpt": t["text"][:1500]} for t in hits], "verdict": "none", "active": False}
print("errata hits", sum(bool(v["errata"]["hits"]) for v in out.values()))
json.dump(out, open(KD / "external.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
