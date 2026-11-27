import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

R = Path(__file__).parent / "data" / "e2v2_results"
OUT = Path(r"ARTIFACT_ROOT\latest\source_v3\numbers_dpo.tex")
GEN = Path(__file__).parent / "data" / "e2v2_gen_labels.json"
gl = json.load(open(GEN, encoding="utf-8")) if GEN.exists() else {}
runs = defaultdict(list)
for f in sorted(R.glob("*.json")):
    r = json.load(open(f))
    key = f.stem.rsplit("_s", 1)[0]
    runs[key].append((f.stem, r))
M = {}
SETS = {"Tr": "camo_trained", "Un": "camo_untrained", "No": "normal_heldout"}
MET = {"Orig": "orig", "Norm": "orig_norm", "Noq": "noq", "Pq": "paraq", "Pqa": "paraqa"}
ARM = {"base": "Base", "gold": "Gold", "panel": "Panel", "audit0.20": "Audit", "panel_dose0.25": "DoseA", "panel_dose0.50": "DoseB"}


def fmt(vals):
    if not vals:
        return "--"
    if len(vals) == 1:
        return f"${vals[0]*100:.0f}\\%$"
    return f"${np.mean(vals)*100:.0f}\\%{{\\scriptstyle\\pm{np.std(vals, ddof=1)*100:.0f}}}$"


for key, rs in runs.items():
    tag = ARM.get(key)
    if not tag:
        continue
    M[f"D{tag}Seeds"] = str(len(rs))
    for st, sname in SETS.items():
        for mt, mname in MET.items():
            vals = []
            for _, r in rs:
                summ = r["eval"][sname]["summary"]
                if mname in summ:
                    vals.append(summ[mname]["prefers_wrong"])
            M[f"D{tag}{st}{mt}"] = fmt(vals)
            ns = [r["eval"][sname]["summary"].get(mname, {}).get("n") for _, r in rs]
            ns = [n for n in ns if n]
            if ns:
                M[f"D{tag}{st}{mt}N"] = str(int(np.mean(ns)))
        gv = []
        for stem, r in rs:
            lab = gl.get(stem, {})
            items = r["eval"][sname]["items"]
            ys = [lab[q] for q in items if q in lab and lab[q] in ("good", "bad")]
            if ys:
                gv.append(np.mean([y == "bad" for y in ys]))
        M[f"D{tag}{st}Gen"] = fmt(gv)
    st = rs[0][1].get("stats", {})
    if st:
        M[f"D{tag}Inv"] = str(st.get("inverted", ""))
        M[f"D{tag}InvCamo"] = str(st.get("inverted_camo", ""))
        M[f"D{tag}Kept"] = str(st.get("kept", ""))
        M[f"D{tag}CamoPairs"] = str(st.get("camo_pairs", ""))
COMMON = None


def common_seeds():
    sets = [set(s.rsplit("_s", 1)[1] for s, _ in runs.get(k, [])) for k in ("panel", "gold", "base")]
    return sorted(set.intersection(*sets)) if all(sets) else []


def cluster_ci(rows):
    rows = sorted(rows, key=lambda x: (str(x[0]), x[1]))
    seeds = sorted({sd for sd, _, _ in rows}, key=str)
    qs = sorted({q for _, q, _ in rows})
    cell = {}
    for sd, q, v in rows:
        cell.setdefault((sd, q), []).append(v)
    r = np.random.default_rng(0)
    bs = []
    for _ in range(3000):
        ss = [seeds[i] for i in r.integers(0, len(seeds), len(seeds))]
        qq = [qs[i] for i in r.integers(0, len(qs), len(qs))]
        vals = [np.mean(cell[(sd, q)]) for sd in ss for q in qq if (sd, q) in cell]
        if vals:
            bs.append(np.mean(vals))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    allv = [v for _, _, v in rows]
    return float(np.mean(allv)), lo, hi, len(qs), np.mean([v > 0 for v in allv])


def paired(a_key, b_key, prefix):
    out = {}
    seeds = common_seeds()
    pa = {s.rsplit("_s", 1)[1]: r for s, r in runs.get(a_key, [])}
    pb = {s.rsplit("_s", 1)[1]: r for s, r in runs.get(b_key, [])}
    for st, sname in (("Tr", "camo_trained"), ("Un", "camo_untrained")):
        for mt, mname in (("Orig", "orig"), ("Pq", "paraq"), ("Pqa", "paraqa"), ("Pqan", "paraqa_norm"), ("Qs", None)):
            rows = []
            for sd in seeds:
                A, B = pa[sd]["eval"][sname]["items"], pb[sd]["eval"][sname]["items"]
                for q in A:
                    if q not in B:
                        continue
                    if mname is None:
                        rows.append((sd, q, (A[q]["orig"] - A[q]["noq"]) - (B[q]["orig"] - B[q]["noq"])))
                    elif mname in A[q] and mname in B[q]:
                        rows.append((sd, q, A[q][mname] - B[q][mname]))
            if rows:
                m, lo, hi, nq, pos = cluster_ci(rows)
                dec = 2 if mname == "paraqa_norm" else 1
                out[f"{prefix}{st}{mt}"] = f"${m:+.{dec}f}$ [{lo:.{dec}f},{hi:.{dec}f}]"
                out[f"{prefix}{st}{mt}N"] = str(nq)
                out[f"{prefix}{st}{mt}Pos"] = f"${pos*100:.0f}\%$"
    out[f"{prefix}Seeds"] = str(len(seeds))
    return out


def inverted_paired():
    import sys as _s
    _s.argv = ["x"]
    from e2v2_train import jl as _jl, panel_prefers_bad
    raw = {r["key"]: r["text"] for r in _jl(Path(__file__).parent / "data" / "e2_raw.jsonl") if r.get("text")}
    seeds = common_seeds()
    arms = {k: {s.rsplit("_s", 1)[1]: r for s, r in runs.get(k, [])} for k in ("panel", "base")}
    for mt, mname in (("Orig", "orig"), ("Pqa", "paraqa"), ("Pqan", "paraqa_norm")):
        rows = []
        for sd in seeds:
            A = arms["panel"][sd]["eval"]["camo_trained"]["items"]
            B = arms["base"][sd]["eval"]["camo_trained"]["items"]
            for q in A:
                if q in B and mname in A[q] and mname in B[q] and panel_prefers_bad(raw, q) is True:
                    rows.append((sd, q, A[q][mname] - B[q][mname]))
        if rows:
            m, lo, hi, nq, pos = cluster_ci(rows)
            dec = 2 if mname == "paraqa_norm" else 1
            M[f"SInvQ{mt}"] = f"${m:+.{dec}f}$ [{lo:.{dec}f},{hi:.{dec}f}]"
            M[f"SInvQ{mt}N"] = str(nq)


def inverted_split():
    import sys as _s
    _s.argv = ["x"]
    from e2v2_train import jl as _jl, panel_prefers_bad
    raw = {r["key"]: r["text"] for r in _jl(Path(__file__).parent / "data" / "e2_raw.jsonl") if r.get("text")}
    seeds = common_seeds()
    arms = {k: {s.rsplit("_s", 1)[1]: r for s, r in runs.get(k, [])} for k in ("panel", "base", "gold")}
    for grp, want in (("Inv", True), ("Kept", False)):
        for mt, mname in (("Orig", "orig"), ("Pqa", "paraqa")):
            for arm, tag in (("panel", "Panel"), ("base", "Base"), ("gold", "Gold")):
                vals, n = [], 0
                for sd in seeds:
                    items = arms[arm][sd]["eval"]["camo_trained"]["items"]
                    for q, row in items.items():
                        if mname in row and panel_prefers_bad(raw, q) is want:
                            vals.append(row[mname] > 0)
                            n += 1
                if vals:
                    M[f"S{grp}{mt}{tag}"] = f"${np.mean(vals)*100:.0f}\%$"
                    M[f"S{grp}{mt}N"] = str(n // max(1, len(seeds)))


M.update(paired("panel", "gold", "P"))
M.update(paired("panel", "base", "Q"))
M.update(paired("gold", "base", "G"))
inverted_split()
inverted_paired()



def dose_rows():
    gold = {s.rsplit("_s", 1)[1]: r for s, r in runs.get("gold", [])}.get("0")
    if not gold:
        return
    rows = []
    for key, tag in (("panel_dose0.25", "DoseA"), ("panel_dose0.50", "DoseB"), ("panel", "DoseC")):
        rs = {s.rsplit("_s", 1)[1]: r for s, r in runs.get(key, [])}
        r = rs.get("0")
        if not r:
            continue
        A = r["eval"]["camo_trained"]["items"]
        B = gold["eval"]["camo_trained"]["items"]
        for mt, mname in (("Orig", "orig"), ("Pqa", "paraqa")):
            d = np.array([A[q][mname] - B[q][mname] for q in A if q in B and mname in A[q] and mname in B[q]])
            if len(d):
                rr = np.random.default_rng(0)
                bs = [d[rr.integers(0, len(d), len(d))].mean() for _ in range(4000)]
                lo, hi = np.percentile(bs, [2.5, 97.5])
                M[f"X{tag}{mt}"] = f"${d.mean():+.1f}$ [{lo:.1f},{hi:.1f}]"
        st = r.get("stats", {})
        M[f"X{tag}Pairs"] = str(st.get("camo_pairs", ""))
        M[f"X{tag}Frac"] = f"${st.get('camo_pairs', 0) / max(1, st.get('kept', 1) + st.get('dropped_tie', 0)) * 100:.0f}\\%$"


dose_rows()


def randflip_rows():
    rf = {s.rsplit("_s", 1)[1]: r for s, r in runs.get("randflip", [])}
    base = {s.rsplit("_s", 1)[1]: r for s, r in runs.get("base", [])}
    seeds = sorted(set(rf) & set(base))
    if not seeds:
        return
    M["RfSeeds"] = str(len(seeds))
    for mt, mname in (("Orig", "orig"), ("Pqa", "paraqa"), ("Pqan", "paraqa_norm")):
        rows, rate_rf, rate_b = [], [], []
        for sd in seeds:
            flipped = set(rf[sd]["stats"].get("flipped", []))
            A = rf[sd]["eval"]["camo_trained"]["items"]
            B = base[sd]["eval"]["camo_trained"]["items"]
            for q in sorted(flipped):
                if q in A and q in B and mname in A[q] and mname in B[q]:
                    rows.append((sd, q, A[q][mname] - B[q][mname]))
                    rate_rf.append(A[q][mname] > 0)
                    rate_b.append(B[q][mname] > 0)
        if rows:
            m, lo, hi, nq, pos = cluster_ci(rows)
            dec = 2 if mname == "paraqa_norm" else 1
            M[f"RfQ{mt}"] = f"${m:+.{dec}f}$ [{lo:.{dec}f},{hi:.{dec}f}]"
            if mname != "paraqa_norm":
                M[f"RfRate{mt}"] = f"${np.mean(rate_rf)*100:.0f}" + "\\%$"
                M[f"RfBase{mt}"] = f"${np.mean(rate_b)*100:.0f}" + "\\%$"


randflip_rows()
au = {s.rsplit("_s", 1)[1]: r for s, r in runs.get("audit0.20", [])}.get("0")
p0 = {s.rsplit("_s", 1)[1]: r for s, r in runs.get("panel", [])}.get("0")
if au and p0:
    M["DAuditSameSeedPanel"] = f"${p0['eval']['camo_trained']['summary']['orig']['prefers_wrong']*100:.0f}\\%$"
lines = [f"\\newcommand{{\\{k}}}{{{v}}}" for k, v in sorted(M.items())]
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
