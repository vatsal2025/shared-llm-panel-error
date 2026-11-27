import json
import re
import sys
from pathlib import Path

import numpy as np

R = Path(r"ARTIFACT_ROOT\eval\v2\data\e2_results")
NT = Path(r"ARTIFACT_ROOT\latest\source_v3\numbers.tex")
ARMS = {"Base": "base", "Gold": "gold", "Panel": "panel", "Audit": "audit0.20", "Targ": "targeted0.20"}
KEYS = {"Train": ("eval", "camo_train"), "Para": ("eval_paraphrase", "camo_train"), "Held": ("eval", "camo_heldout"), "Norm": ("eval", "normal_heldout")}


def vals(prefix):
    out = []
    for s in range(3):
        f = R / f"{prefix}_s{s}.json"
        if f.exists():
            out.append(json.load(open(f)))
    return out


def setmacro(text, name, value):
    pat = re.compile(r"\\newcommand\{\\" + name + r"\}\{.*\}\n")
    line = "\\newcommand{\\" + name + "}{" + value + "}\n"
    if pat.search(text):
        return pat.sub(lambda m: line, text)
    return text + line


text = NT.read_text(encoding="utf-8")
seeds_used = {}
for tag, prefix in ARMS.items():
    rs = vals(prefix)
    seeds_used[tag] = len(rs)
    for k, (sec, key) in KEYS.items():
        xs = [r[sec][key]["prefers_wrong"] for r in rs if sec in r and r[sec][key]["prefers_wrong"] is not None]
        if not xs:
            v = "\\textbf{TBD}"
        elif len(xs) == 1:
            v = f"${xs[0]*100:.0f}\\%$"
        else:
            v = f"${np.mean(xs)*100:.0f}\\%{{\\scriptstyle\\pm{np.std(xs)*100:.0f}}}$"
        text = setmacro(text, f"Etwo{tag}{k}", v)
text = setmacro(text, "EtwoSeeds", ", ".join(f"{t}: {n}" for t, n in seeds_used.items()))
NT.write_text(text, encoding="utf-8")
print(seeds_used, text.count("TBD"))
