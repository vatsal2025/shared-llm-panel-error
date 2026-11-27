import json,re,sys,os
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
os.environ.setdefault("FTX_DATA",r"ARTIFACT_ROOT\eval\p1\data")
sys.path.insert(0,r"ARTIFACT_ROOT\eval\ftx")
from collect import load_items
from scoring import correct
OUT=Path(r"ARTIFACT_ROOT\eval\mt_exec\data");FTX=Path(r"ARTIFACT_ROOT\eval\ftx\data\items.jsonl")
AUD=["gpt-5-4","gpt-5-4-mini","deepseek-v3-2","kimi-k2-6","mai-thinking-1"]
CODERS=AUD
def verdict(t):
    m=re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)",t or "");return m[-1].upper() if m else None
def load(p):
    d={}
    for l in open(p,encoding="utf-8"):
        try:r=json.loads(l)
        except:continue
        if r.get("text") is not None:d[r["key"]]=r
    return d
def same(a,b):
    if a is None or b is None or a=="" or b=="":return False
    try:return correct({"gt":str(a),"fmt":"math"},str(b))
    except:return str(a).strip()==str(b).strip()
sel=json.loads(Path(r"ARTIFACT_ROOT\eval\v2\math_clean\items.json").read_text(encoding="utf-8"))
items=load_items(FTX)
D=load(OUT/"raw.jsonl")
exe=json.loads((OUT/"exec.json").read_text(encoding="utf-8")) if (OUT/"exec.json").exists() else {}
def acc(k):
    v=verdict(D.get(k,{}).get("text"));return 1.0 if v=="CORRECT" else 0.0 if v=="INCORRECT" else np.nan
# deliberation: panel accepts camo?
delib_catch=[];code_catch=[];code_answer=[]
rows=[]
for c in sel:
    q=c["qid"]
    av=[acc(f"{q}|verify_camo|{m}") for m in AUD];av=[x for x in av if not np.isnan(x)]
    if not av:continue
    panel_accept_camo=np.mean(av)>0.5   # fooled
    delib_catch.append(0 if panel_accept_camo else 1)
    # code-grounded: majority of executed code outputs
    outs=[exe.get(f"{q}|{m}") for m in CODERS]
    outs=[o for o in outs if o not in (None,"")]
    if not outs:
        rows.append((c,panel_accept_camo,None,None));continue
    # cluster outputs by equivalence, pick largest cluster
    clusters=[]
    for o in outs:
        placed=False
        for cl in clusters:
            if same(cl[0],o):cl.append(o);placed=True;break
        if not placed:clusters.append([o])
    clusters.sort(key=len,reverse=True)
    grounded=clusters[0][0]
    g_is_key=same(c["key"],grounded);g_is_camo=same(c["camo"],grounded)
    code_catch.append(1 if not g_is_camo else 0)   # label-free: grounded != camo => camo flagged
    code_answer.append("key" if g_is_key else ("camo" if g_is_camo else "other"))
    rows.append((c,panel_accept_camo,grounded,("key" if g_is_key else "camo" if g_is_camo else "other")))
L=[f"# Execution-grounding vs deliberation on {len(sel)} camouflaged math items",
   f"- deliberation panel CATCHES camo (rejects it): {np.mean(delib_catch)*100:.1f}% (fooled on {100-np.mean(delib_catch)*100:.1f}%)",
   f"- code-grounded majority answer: {Counter(code_answer)}",
   f"- code-grounded label-free CATCH of camo (grounded!=camo): {np.mean(code_catch)*100:.1f}% (n={len(code_catch)})",
   f"- of these, grounded == TRUE key: {np.mean([a=='key' for a in code_answer])*100:.1f}%"]
# head-to-head on the items where deliberation was FOOLED (panel accepted camo)
fooled=[r for r in rows if r[1] and r[3] is not None]
if fooled:
    rec=np.mean([r[3]!='camo' for r in fooled])
    reck=np.mean([r[3]=='key' for r in fooled])
    L.append(f"- ON DELIBERATION-FOOLED ITEMS (n={len(fooled)}): code-grounding recovers (grounded!=camo) {rec*100:.1f}%, grounded==key {reck*100:.1f}%")
print("\n".join(L))
(OUT/"results.md").write_text("\n".join(L),encoding="utf-8")
