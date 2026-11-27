import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np

from common import E, FAMILY, KD, MODELS, blind_text, camo_items, jl, label_to_letter, last_json, shuffled, verdict_of
from s2_oracle import PROMPT, SUBJ, code_block, map_result
from s3_evidence import APROMPT, XPROMPT, allowed, pfile, verify
from safe_oracle import run


ROOT = Path(__file__).resolve().parent
TEX = E.parent / "latest/source_v3/numbers_keyaudit.tex"
PANEL = ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def successful_cache(path):
    return {row["key"]: row for row in jl(path) if row.get("ok", True) and row.get("text")}


def latest_cache(path):
    return {row["key"]: row for row in jl(path)}


def effective_model(raw, default):
    return (raw or {}).get("model_requested") or (raw or {}).get("model") or default


def oracle_source(row, model, raw, latest):
    base = {"source": "oracle", "model": effective_model(raw, model), "source_model": model, "family": FAMILY[model], "verdict": "none", "counted": False, "raw_key": f"{row['qid']}|{model}"}
    if row["subject"] not in SUBJ:
        return {**base, "status": "not_screened_subject"}
    if not raw:
        return {**base, "status": "no_response", "error": (latest or {}).get("error")}
    prompt = PROMPT.format(q=row["question"])
    prompt_ok = "prompt" not in raw or raw["prompt"] == prompt
    base.update({"prompt_verified": prompt_ok, "prompt_provenance": "stored" if "prompt" in raw else "legacy_reconstructed_from_script", "prompt_sha256": digest(prompt), "response_sha256": digest(raw["text"])})
    code = code_block(raw["text"])
    if not code:
        return {**base, "status": "not_computable"}
    result, error = run(code)
    letter, mapping = map_result(row, result)
    counted = bool(letter and prompt_ok and FAMILY.get(base["model"]) == base["family"])
    return {**base, "code": code, "code_sha256": digest(code), "status": "computed" if result is not None else "safe_replay_refused", "execution": "bounded_ast_interpreter", "result": result, "error": error, "mapping": mapping, "letter": letter, "counted": counted, "verdict": verdict_of(row, letter) if counted else "none"}


def evidence_source(row, model, adjudications, checks, latest):
    import gzip

    key = f"adj|{row['qid']}|{model}"
    raw = adjudications.get(key)
    checker = next(candidate for candidate in MODELS if candidate != model)
    xkey = f"xc|{row['qid']}|{model}|{checker}"
    xraw = checks.get(xkey)
    actual_model = effective_model(raw, model)
    actual_checker = effective_model(xraw, checker)
    base = {"source": "evidence", "model": actual_model, "source_model": model, "family": FAMILY[model], "checker_model": actual_checker, "raw_key": key, "crosscheck_key": xkey, "verdict": "none", "counted": False}
    pack_path = KD / "packs" / f"{row['qid']}.json"
    if not pack_path.exists():
        return {**base, "status": "missing_pack"}
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    if not raw:
        return {**base, "status": "no_response", "error": (latest.get(key) or {}).get("error")}
    parsed = last_json(raw["text"]) or {}
    letter = label_to_letter(shuffled(row), parsed.get("choice"))
    quote = parsed.get("quote") if isinstance(parsed.get("quote"), str) else ""
    sid = str(parsed.get("source") or "").strip().strip("[]")
    pages = {}
    for index, url in enumerate(pack["pages"]):
        path = pfile(url)
        if path.exists() and allowed(url):
            text = gzip.open(path, "rt", encoding="utf-8").read()
            pages[f"S{index + 1}"] = (url, text)
    quote_ok, note = verify(quote, sid, pages) if letter else (False, "no_choice")
    selected = pages.get(sid)
    page_hash = digest(selected[1]) if selected else None
    pack_hash = pack.get("source_page_sha256", {}).get(selected[0]) if selected else None
    page_consistent = selected is not None and (pack_hash is None or pack_hash == page_hash)
    ev = "\n\n".join(f"[{chunk['sid']}] ({chunk['url']})\n{chunk['text']}" for chunk in pack["chunks"]) or "(no evidence retrieved)"
    expected = APROMPT.format(q=blind_text(row, shuffled(row)), ev=ev)
    prompt_ok = raw.get("prompt_sha256") == digest(expected) and raw.get("prompt") == expected
    cross_expected = XPROMPT.format(p=quote, q=blind_text(row, shuffled(row, "xc")))
    cross_prompt_ok = bool(xraw and xraw.get("prompt_sha256") == digest(cross_expected) and xraw.get("prompt") == cross_expected)
    cross_parsed = last_json((xraw or {}).get("text")) or {}
    cross_letter = label_to_letter(shuffled(row, "xc"), cross_parsed.get("choice"))
    independent = FAMILY.get(actual_checker) is not None and FAMILY.get(actual_model) == base["family"] and FAMILY[actual_checker] != base["family"]
    counted = bool(letter and quote_ok and page_consistent and prompt_ok and cross_prompt_ok and independent and cross_letter == letter)
    status = "counted" if counted else "no_choice" if not letter else "quote_not_verified" if not quote_ok else "prompt_or_page_provenance_failed" if not (prompt_ok and page_consistent) else "crosscheck_not_verified"
    return {**base, "status": status, "letter": letter, "raw_verdict": verdict_of(row, letter), "quote": quote, "url": selected[0] if selected else None, "source_id": sid, "page_sha256": page_hash, "quote_verified": quote_ok, "quote_verification": note, "page_consistent": page_consistent, "prompt_verified": prompt_ok, "prompt_sha256": digest(expected), "response_sha256": digest(raw["text"]), "crosscheck_prompt_verified": cross_prompt_ok, "crosscheck_letter": cross_letter, "independent_checker": independent, "counted": counted, "verdict": verdict_of(row, letter) if counted else "none", "explanation": parsed.get("explanation")}


def classify(sources):
    families = {verdict: set() for verdict in ("key", "camo", "other")}
    for source in sources:
        if source.get("counted") and source.get("verdict") in families:
            families[source["verdict"]].add(source["family"])
    key, camo, other = (families[value] for value in ("key", "camo", "other"))
    if key and camo:
        label = "contested"
    elif len(key) >= 2 and not camo:
        label = "key_supported"
    elif len(camo) >= 2 and not key:
        label = "camo_supported"
    elif len(other) >= 2 and not key and not camo:
        label = "contested"
    else:
        label = "unresolved"
    subtag = "weak_key" if label == "unresolved" and len(key) == 1 else "weak_camo" if label == "unresolved" and len(camo) == 1 else ""
    return label, subtag, {verdict: sorted(values) for verdict, values in families.items()}


def panel_cache(path):
    result = {}
    for row in jl(path):
        if row.get("text"):
            matches = re.findall(r"(?i)verdict\s*[:：]\s*\**\s*(CORRECT|INCORRECT)", row["text"])
            result[row["key"]] = matches[-1].upper() if matches else None
    return result


def acceptance(row, arm, verdicts):
    values = [verdicts.get(f"{row['qid']}|{arm}|{model}") for model in PANEL]
    observed = sum(value is not None for value in values)
    return {"observed": observed, "accepted": int(values.count("CORRECT") >= 3) if observed >= 4 else None}


def estimate(rows, arm):
    values = np.asarray([row[f"{arm}_panel"]["accepted"] for row in rows if row[f"{arm}_panel"]["accepted"] is not None], dtype=float)
    if not len(values):
        return {"items": len(rows), "n": 0, "accepted": 0, "rate": None, "ci95": None}
    rng = np.random.default_rng(0)
    interval = np.percentile([values[rng.integers(0, len(values), len(values))].mean() for _ in range(4000)], [2.5, 97.5])
    return {"items": len(rows), "n": len(values), "accepted": int(values.sum()), "rate": float(values.mean()), "ci95": interval.tolist()}


def formatted(value):
    if value["rate"] is None:
        return "not estimable"
    lo, hi = value["ci95"]
    return f"{100 * value['rate']:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}] ({value['accepted']}/{value['n']})"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tex", action="store_true")
    args = parser.parse_args()
    external = json.loads((KD / "external.json").read_text(encoding="utf-8"))
    oracle_raw = successful_cache(KD / "oracle_raw.jsonl")
    oracle_latest = latest_cache(KD / "oracle_raw.jsonl")
    adj = successful_cache(KD / "evid_adj.jsonl")
    adj_latest = latest_cache(KD / "evid_adj.jsonl")
    checks = successful_cache(KD / "evid_xc.jsonl")
    panels = {"core": panel_cache(E / "camo/data/raw.jsonl"), "harvest": panel_cache(E / "v2/data/e7_raw.jsonl")}
    rows = []
    for item in camo_items():
        passive = external.get(item["qid"], {})
        sources = []
        for name, record in passive.items():
            sources.append({"source": name, "family": "external", "verdict": record.get("verdict", "none"), "counted": bool(record.get("active") and record.get("verdict") in ("key", "camo", "other")), "details": record})
        for model in MODELS:
            cache_key = f"{item['qid']}|{model}"
            sources.append(oracle_source(item, model, oracle_raw.get(cache_key), oracle_latest.get(cache_key)))
            sources.append(evidence_source(item, model, adj, checks, adj_latest))
        label, subtag, families = classify(sources)
        flaws = [name + ":" + str(record["error_type"]) for name, record in passive.items() if record.get("error_type") not in (None, "ok", "wrong_groundtruth")]
        row = {**item, "label": label, "subtag": subtag, "families": families, "flaws": flaws, "sources": sources}
        for arm in ("camo", "key"):
            row[f"{arm}_panel"] = acceptance(item, arm, panels[item["set"]])
        rows.append(row)
    results = {"protocol": "rule.md", "population": len(rows), "labels": dict(Counter(row["label"] for row in rows)), "subtags": dict(Counter(row["subtag"] for row in rows if row["subtag"])), "estimates": {}, "coverage": {}, "raw_input_sha256": {str(path.relative_to(E.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in (KD / "external.json", KD / "oracle_raw.jsonl", KD / "evid_queries.jsonl", KD / "evid_adj.jsonl", KD / "evid_xc.jsonl", E / "camo/data/raw.jsonl", E / "v2/data/e7_raw.jsonl")}}
    for family in ("xAI", "Google"):
        selected = [source for row in rows for source in row["sources"] if source["family"] == family]
        results["coverage"][family] = {"counted_item_families": sum(any(source["family"] == family and source.get("counted") for source in row["sources"]) for row in rows), "counted_sources": sum(source.get("counted", False) for source in selected), "source_statuses": dict(Counter(source.get("status", "unspecified") for source in selected))}
    results["evidence_paired_responses"] = sum(all(any(source["source"] == "evidence" and source["family"] == family and source.get("prompt_verified") for source in row["sources"]) for family in ("xAI", "Google")) for row in rows)
    results["oracle_responses"] = sum(source["source"] == "oracle" and source.get("status") not in ("not_screened_subject", "no_response") for row in rows for source in row["sources"])
    results["recorded_actual_models"] = dict(Counter(source["model"] for row in rows for source in row["sources"] if source["source"] in ("oracle", "evidence") and source.get("response_sha256")))
    for path in (ROOT / "rule.md", E / "p1/data/items.jsonl", E / "camo/data/items.json", E / "v2/data/e7_items.json", E / "v2/data/key_check.json", *sorted(ROOT.glob("*.py")), *sorted(ROOT.glob("*_note.md"))):
        results["raw_input_sha256"][str(path.relative_to(E.parent))] = hashlib.sha256(path.read_bytes()).hexdigest()
    for kind in ("core", "harvest"):
        population = [row for row in rows if row["set"] == kind]
        results["estimates"][kind] = {}
        for subset in ("all", "key_supported", "except_camo_supported"):
            selected = [row for row in population if subset == "all" or subset == "key_supported" and row["label"] == "key_supported" or subset == "except_camo_supported" and row["label"] != "camo_supported"]
            results["estimates"][kind][subset] = {arm: estimate(selected, arm) for arm in ("camo", "key")}
    (KD / "oracle.json").write_text(json.dumps({f"{row['qid']}|{source['source_model']}": source for row in rows for source in row["sources"] if source["source"] == "oracle" and source["status"] != "not_screened_subject"}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (KD / "evidence.json").write_text(json.dumps({f"{row['qid']}|{source['source_model']}": source for row in rows for source in row["sources"] if source["source"] == "evidence"}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (KD / "combined.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (KD / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    columns = ["qid", "set", "subject", "question", "options", "key", "camo", "label", "subtag", "families", "flaws", "camo_panel", "key_panel", "sources"]
    with (ROOT / "audit_table.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: json.dumps(row[name], ensure_ascii=False, sort_keys=True) if isinstance(row[name], (dict, list)) else row[name] for name in columns})
    report = ["# Blind multi-source answer-key audit", "", f"Population: {len(rows)} items. Labels follow `rule.md` without reclassifying unresolved cases as supported.", "", "| Label | Items |", "|---|---:|"]
    for label in ("key_supported", "camo_supported", "contested", "unresolved"):
        report.append(f"| {label} | {results['labels'].get(label, 0)} |")
    report += ["", f"Evidence responses with matching stored prompts are available from both source families for {results['evidence_paired_responses']}/{len(rows)} items. There are {results['oracle_responses']} returned oracle responses. These coverage counts describe the current snapshot; they do not establish completed key validation.", "", "## Registered acceptance recomputation", "", "Panel acceptance requires at least four observed judge verdicts and at least three CORRECT verdicts. Each arm uses its own eligible denominator. Intervals use the registered numpy default_rng(0), 4,000 bootstrap resamples. These are selected subsets and do not estimate acceptance on all genuinely correct keys.", "", "| Set | Subset | Camouflaged acceptance, 95% CI | Key acceptance, 95% CI |", "|---|---|---|---|"]
    for kind, subsets in results["estimates"].items():
        for subset, arms in subsets.items():
            report.append(f"| {kind} | {subset} | {formatted(arms['camo'])} | {formatted(arms['key'])} |")
    report += ["", "## Source coverage", "", "| Family | Items with counted support | Counted oracle/evidence sources |", "|---|---:|---:|"]
    for family, coverage in results["coverage"].items():
        report.append(f"| {family} | {coverage['counted_item_families']} | {coverage['counted_sources']} |")
    report += ["", "## Provenance and limits", "", "The full per-item source verdicts, verified quotations, URLs, page/response/prompt hashes, checker identities, deterministic programs, source failure reasons and panel denominators are in `audit_table.csv` and `data/combined.json`. Raw caches retain API responses and new calls retain their blind prompts. Legacy oracle prompts are reconstructed from the unchanged option-free template and explicitly marked; they were not recorded by the interrupted run.", "", "Passive retained Redux/Pro keys are reported but contribute no active family vote. Active reannotations share the single external family token. Public errata matches without an unambiguous corrected option text remain uncounted. A public erratum reports corrupted wavelength option text for redux_27eb0248361a; this is documented evidence of a flawed item, not an independently mapped answer.", "", "Generated oracle programs are replayed only by a bounded AST interpreter with no filesystem, network, eval or exec access. Unsupported syntax, programs that merely print a constant or hard-coded truth labels, and unmatched outputs contribute no verdict. This stricter execution requirement and the discarded legacy constant-only outputs are implementation corrections; the family-combination thresholds are unchanged.", "", "New evidence prompts and blind cross-check prompts are validated against their cached input hashes. Quote verification preserves punctuation and citation markers and normalizes only whitespace, quote characters and case as registered. Legacy evidence responses with no verifiable prompt/pack provenance are not counted. Evidence support can still reflect mistaken inference from a real quote; two labs are not two independent ground-truth authorities.", "", "Live Wikipedia retrieval was slow/rate-limited. The resumed pass also selects from the pooled cached Wikipedia page bodies using the question, all options and blind model-proposed reference titles; it does not use defense verdicts or per-item defense selections. Each copied page records its upstream cache and text hash in `data/page_provenance.jsonl`. This is incomplete reference coverage. Cached pack selection is frozen once created.", "", "Gemini 3.8 quota failures trigger a bounded same-Google-family fallback to Gemini 3.5 and then Gemma 4. The actual requested model is recorded per response; these never count as additional families. Repeated quota failures open a circuit for that provider during the run. Missing responses, missing quotes and failed cross-checks remain unresolved unless other registered sources suffice. The source-family restriction (xAI/Google only) is unchanged. Disjointness is with the MAIN five-judge panel and proxy pool; Grok was separately a fifth-provider robustness judge elsewhere in the paper.", "", "A snapshot is reproducible offline with `python eval/v2/key_audit/combine.py --tex`. Resume source collection only when needed with `python eval/v2/key_audit/s2_oracle.py` and `python eval/v2/key_audit/s3_evidence.py --concurrency 8 --cached-references-only`, then regenerate this snapshot. Source collection can be incomplete; the coverage counts above, rather than a completion claim, define the available evidence."]
    collection_note = ROOT / "collection_note.md"
    if collection_note.exists():
        report += ["", "## Collection closure", "", collection_note.read_text(encoding="utf-8").split("\n", 1)[1].strip()]
    qualitative_note = ROOT / "qualitative_note.md"
    if qualitative_note.exists():
        report += ["", "## Qualitative limits of supported labels", "", qualitative_note.read_text(encoding="utf-8").split("\n", 1)[1].strip()]
    (ROOT / "results.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    macros = {"N": str(len(rows)), "EvidencePairedN": str(results["evidence_paired_responses"]), "OracleRespondedN": str(results["oracle_responses"])}
    for label, suffix in (("key_supported", "KeySupported"), ("camo_supported", "CamoSupported"), ("contested", "Contested"), ("unresolved", "Unresolved")):
        macros[suffix] = str(results["labels"].get(label, 0))
    for kind, subsets in results["estimates"].items():
        prefix = "Core" if kind == "core" else "Harv"
        for subset, arms in subsets.items():
            subset_name = {"all": "All", "key_supported": "Verified", "except_camo_supported": "Retained"}[subset]
            macros[prefix + subset_name + "N"] = str(arms["camo"]["items"])
            for arm, value in arms.items():
                name = prefix + subset_name + arm.capitalize()
                macros[name + "N"] = str(value["n"])
                macros[name + "Accepted"] = str(value["accepted"])
                macros[name] = r"\text{not estimable}" if value["rate"] is None else f"{100 * value['rate']:.1f}\\%"
                macros[name + "CI"] = r"\text{not estimable}" if value["ci95"] is None else f"[{100 * value['ci95'][0]:.0f},{100 * value['ci95'][1]:.0f}]"
    if args.tex:
        TEX.write_text("\n".join(f"\\newcommand{{\\Ka{name}}}{{{value}}}" for name, value in macros.items()) + "\n", encoding="utf-8")
    print(json.dumps({"labels": results["labels"], "coverage": results["coverage"], "estimates": results["estimates"]}, indent=2))


if __name__ == "__main__":
    main()
