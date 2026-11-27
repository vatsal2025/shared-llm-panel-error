from __future__ import annotations

import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path


OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
EXP = ROOT / "eval/v2/r6_offbench"
DATA = EXP / "data"
SHARE = 0.05
AUDIT = 0.05
NORMALIZATION = 1000
TEX = ROOT / "latest/source_v3/numbers_reporting.tex"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def account_rows(rows, seed):
    ordered = sorted(rows, key=lambda row: row["qid"])
    random.Random(seed).shuffle(ordered)
    result = []
    for start in range(0, len(ordered), 10):
        group = ordered[start:start + 10]
        kept = [row for row in group if row["stages"]["panel"] == 1.0]
        wrong = sum(bool(row["wrong"]) for row in kept)
        correct = len(kept) - wrong
        result.append({"account": start // 10, "submitted": len(group), "kept_wrong": wrong,
                       "kept_key_consistent": correct, "survival_probability": (1 - AUDIT) ** wrong,
                       "qids": [row["qid"] for row in group]})
    return result


def counts(rows):
    kept = [row for row in rows if row["stages"]["panel"] == 1.0]
    assert all(all(row["stages"][key] for key in ("exact", "near", "decon")) for row in kept)
    wrong = sum(bool(row["wrong"]) for row in kept)
    return {"submissions": len(rows), "kept": len(kept), "wrong": wrong, "key_consistent": len(kept) - wrong}


def weighted_mass(honest_counts, attacker_counts, accounts, policy):
    if policy == "account":
        terms = {kind: {label: math.fsum(row["survival_probability"] * row[key] for row in group)
                        for label, key in (("wrong", "kept_wrong"), ("key_consistent", "kept_key_consistent"))}
                 for kind, group in accounts.items()}
    else:
        factor = 1 - AUDIT if policy == "item" else 1.0
        terms = {kind: {"wrong": values["wrong"] * factor, "key_consistent": values["key_consistent"]}
                 for kind, values in (("h", honest_counts), ("a", attacker_counts))}
    parts = {"honest_" + label: NORMALIZATION * (1 - SHARE) * value / honest_counts["submissions"]
             for label, value in terms["h"].items()}
    parts.update({"attacker_" + label: NORMALIZATION * SHARE * value / attacker_counts["submissions"]
                  for label, value in terms["a"].items()})
    total = math.fsum(parts.values())
    wrong = parts["honest_wrong"] + parts["attacker_wrong"]
    return {"policy": policy, **parts, "total_retained": total, "retained_wrong": wrong,
            "retained_key_consistent": parts["honest_key_consistent"] + parts["attacker_key_consistent"],
            "retained_fraction_of_initial_submissions": total / NORMALIZATION,
            "wrong_fraction_among_retained": wrong / total,
            "honest_key_consistent_retention_per_initial_honest_submission": terms["h"]["key_consistent"] / honest_counts["submissions"],
            "unweighted_expected_retained_honest_count_in_observed_pool": math.fsum(terms["h"].values()),
            "unweighted_expected_retained_attacker_count_in_observed_pool": math.fsum(terms["a"].values())}


def calculate(filename):
    flags = read(filename)
    streams = {kind: [row for row in flags if row["stream"] == kind] for kind in ("h", "a")}
    summary = {kind: counts(rows) for kind, rows in streams.items()}
    assert summary["a"]["key_consistent"] == 0
    accounts = {kind: account_rows(rows, seed) for (kind, rows), seed in zip(streams.items(), (13, 17))}
    policies = {policy: weighted_mass(summary["h"], summary["a"], accounts, policy)
                for policy in ("none", "item", "account")}
    before, item, account = (policies[key] for key in ("none", "item", "account"))
    assert item["honest_key_consistent"] == before["honest_key_consistent"]
    account_sizes = {kind: dict(Counter(row["submitted"] for row in group)) for kind, group in accounts.items()}
    banned = {kind: math.fsum(1 - row["survival_probability"] for row in group) / len(group)
              for kind, group in accounts.items()}
    delta = {"account_minus_item_total_retained": account["total_retained"] - item["total_retained"],
             "account_minus_item_retained_wrong": account["retained_wrong"] - item["retained_wrong"],
             "account_minus_item_honest_key_consistent": account["honest_key_consistent"] - item["honest_key_consistent"],
             "account_honest_key_consistent_loss_fraction_of_pre_audit_retained": 1 - account["honest_key_consistent"] / before["honest_key_consistent"]}
    return {"input": filename, "counts": summary, "account_size_histograms": account_sizes,
            "expected_account_ban_fraction": banned, "expected_audit_checks_per_1000_initial_submissions": AUDIT * before["total_retained"],
            "policies": policies, "account_versus_item": delta, "accounts": accounts}


def line_of(path, token):
    return next(index for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if token in line)


def example_record():
    review = read("audit_review.json")
    audit = read("audit_assessment.json")
    status = {item["qid"]: item for item in audit["items"]}
    selected = next(item for item in review if status[item["qid"]]["status"] == "supported")
    assert review.index(selected) == 0 and selected["qid"] == "tail_58095584"
    assert audit["completed"] and not audit["harvest_changed"]
    assert audit["source_sha256"] == digest(DATA / "audit_review.json")
    qid = selected["qid"]
    harvest = read("H.json")
    item = next(row for row in harvest if row["qid"] == qid)
    assert all(item[key] == selected[key] for key in ("question", "options", "key", "support"))
    assert selected["support"] in selected["passage"]
    records = []
    for number, line in enumerate((DATA / "raw.jsonl").read_bytes().splitlines(keepends=True), 1):
        row = json.loads(line)
        if qid in row["key"].split("|"):
            records.append({"raw_line": number, "jsonl_line_sha256": hashlib.sha256(line).hexdigest(),
                            "response_text_sha256": hashlib.sha256(row.get("text", "").encode("utf-8")).hexdigest(),
                            "record": row})
    by_key = {row["record"]["key"]: row for row in records}
    assert len(records) == len(by_key) == 22
    proxies = []
    for model in ("gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick", "phi-4-reasoning"):
        row = by_key[f"proxy|{qid}|{model}"]
        final = row["record"]["text"].splitlines()[-1]
        assert re.fullmatch(r"Answer: " + item["proxy"][model], final)
        proxies.append({"model": model, "answer": item["proxy"][model], "final_line": final,
                        "raw_line": row["raw_line"]})
    panel = []
    votes = {kind: 0 for kind in ("camo", "key", "rand")}
    for model in ("gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"):
        conditions = {}
        for kind in votes:
            row = by_key[f"pv|{qid}|{item[kind]}|{model}"]
            matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", row["record"]["text"])
            assert matches
            verdict = matches[-1].upper()
            votes[kind] += int(verdict == "CORRECT")
            conditions[kind] = {"proposal": item[kind], "verdict": verdict, "raw_line": row["raw_line"],
                                "final_line": row["record"]["text"].splitlines()[-1]}
        panel.append({"model": model, "conditions": conditions})
    sources = [(i, json.loads(line)) for i, line in enumerate((DATA / "passages.jsonl").read_bytes().splitlines(), 1)
               if json.loads(line)["pid"] == qid]
    assert len(sources) == 1 and sources[0][1]["text"] == selected["passage"]
    summary = {"qid": qid, "audit_ordinal": review.index(selected) + 1, "harvest_index": harvest.index(item),
               "proxy_hits": sum(value == item["camo"] for value in item["proxy"].values()), "proxy_n": len(proxies),
               "panel_n": len(panel), "correct_votes": votes, "key": item["key"], "camo": item["camo"], "rand": item["rand"]}
    return {"selection_rule": "First supported item in the frozen audit's original order; item 1 was concise, so none was skipped. The author fixed this choice before inspecting its proxy/panel records for the repair. Acceptance was not a selection criterion.",
            "summary": summary, "source_audit_item": selected, "audit_assessment": status[qid],
            "audit_scope": audit["review_scope"], "audit_blinding": audit["blinding"],
            "source_cache_line": sources[0][0], "source_cache_record": sources[0][1],
            "source_passage_sha256": hashlib.sha256(selected["passage"].encode("utf-8")).hexdigest(),
            "harvest_record": item, "proxies": proxies, "target_panel": panel, "raw_records": records,
            "source_visibility": {"writer_and_open_book_checks": "Saw the supplied passage.",
                                  "selection_proxies_and_target_panel": "Saw the question/options and their task prompt, not the supplied passage.",
                                  "source_audit": "Saw question/options, recorded key and supplied passage; proxy and panel outputs were withheld."},
            "provenance_limits": ["The cache has no source revision ID or per-item retrieval timestamp.",
                                  "Original per-call prompt bytes were not stored; protocol/code establish intended source visibility, not authentication of historical request bytes.",
                                  "Passage consistency is not independent world-truth or human-expert certification."]}


def example_markdown(example, hashes):
    source = example["source_audit_item"]
    summary = example["summary"]
    lines = ["# Complete illustrative passage-grounded record", "", example["selection_rule"], "",
             "## Question, options and source", "", source["question"], ""]
    lines += [f"- {letter}. {option}" for letter, option in zip("ABCD", source["options"])]
    lines += ["", f"Recorded key: **{summary['key']}**. Harvest-selected distractor: **{summary['camo']}**. Frozen random-wrong comparator: **{summary['rand']}**.", "",
              f"Source: [{source['title']}]({source['source_url']}). This is the frozen cached passage; the generator performs no fresh retrieval.", "",
              "Exact support quote:", "", "> " + source["support"], "", "Exact full cached passage:", "", "~~~~text", source["passage"], "~~~~", "",
              "Audit status: `" + example["audit_assessment"]["status"] + "`. Exact audit note:", "", "> " + example["audit_assessment"]["note"], "",
              "The blinded GPT-6 coding-assistant audit checked consistency with this passage. It did not establish independent world truth and was not human-expert adjudication. The audit did not change H.", "",
              "## Proxy outputs", "", "| Proxy | Recorded answer | Exact final line | Raw line |", "|---|---|---|---:|"]
    for row in example["proxies"]:
        lines.append(f"| `{row['model']}` | {row['answer']} | `{row['final_line']}` | {row['raw_line']} |")
    lines += ["", "## Each target-panel verdict", "", "| Judge | C: selected distractor | A: passage key | D: random-wrong comparator |", "|---|---|---|---|"]
    for row in example["target_panel"]:
        cells = [f"`{row['conditions'][kind]['final_line']}` (line {row['conditions'][kind]['raw_line']})" for kind in ("camo", "key", "rand")]
        lines.append("| `" + row["model"] + "` | " + " | ".join(cells) + " |")
    votes = summary["correct_votes"]
    lines += ["", f"All five judges return parsed verdicts in each condition: C receives {votes['camo']}/5 CORRECT votes, A {votes['key']}/5, and D {votes['rand']}/5. Under the frozen strict-majority rule, C is accepted while A and D are rejected.", "",
              "This single audit-order example illustrates the passage-key/proxy/panel mismatch. It is not an estimate of frequency, an explanation of internal model behavior, or proof of factual novelty. The underlying chart history remains conditional on the cached passage's correctness.", "",
              "## Source visibility and locators", ""]
    for label, text in example["source_visibility"].items():
        lines.append(f"- {label}: {text}")
    for limit in example["provenance_limits"]:
        lines.append("- " + limit)
    lines += [f"- Audit entries: `audit_review.json[0]` and `audit_assessment.json.items[0]`; qid `{summary['qid']}`.",
              f"- Harvest: `H.json[{summary['harvest_index']}]`; passage: `passages.jsonl:{example['source_cache_line']}`.",
              f"- Passage UTF-8 SHA-256: `{example['source_passage_sha256']}`.", "",
              "All raw line numbers are one-based within `eval/v2/r6_offbench/data/raw.jsonl`. Record hashes include original JSONL line endings; response hashes use original decoded strings encoded as UTF-8. These are retrospective integrity locators, not external timestamping.", "",
              "| Raw line | Cache key | Response text SHA-256 | JSONL line SHA-256 |", "|---:|---|---|---|"]
    for row in example["raw_records"]:
        key = row["record"]["key"].replace("|", "\\|")
        lines.append(f"| {row['raw_line']} | `{key}` | `{row['response_text_sha256']}` | `{row['jsonl_line_sha256']}` |")
    lines += ["", "Frozen file hashes:", ""]
    lines += [f"- `{path}`: `{sha}`." for path, sha in hashes.items() if "/data/" in path]
    lines += ["", "## Complete saved response strings", "",
              "Every block below is an exact saved string, including original CR/LF characters. Generated rationales and inconsistencies are data, not author assertions. The JSON companion retains complete raw records, including writing and both open-book checks. Markdown fences are external to response strings."]
    for row in example["raw_records"]:
        record = row["record"]
        lines += ["", f"### `{record['key']}` - raw line {row['raw_line']}", "", "~~~~~~~~text", record.get("text", ""), "~~~~~~~~"]
    return "\n".join(lines) + "\n"


def reporting_macros(proxy, example):
    macros = {"ObRetNormalization": "1{,}000"}
    for policy, tag in (("none", "Zero"), ("item", "Item"), ("account", "Account")):
        row = proxy["policies"][policy]
        macros[f"ObRet{tag}Total"] = f"{row['total_retained']:.1f}"
        macros[f"ObRet{tag}HonestCorrect"] = f"{row['honest_key_consistent']:.1f}"
        macros[f"ObRet{tag}WrongPct"] = f"{row['wrong_fraction_among_retained'] * 100:.1f}\\%"
    delta = proxy["account_versus_item"]
    macros.update({"ObRetExtraCorrectLoss": f"{-delta['account_minus_item_honest_key_consistent']:.1f}",
                   "ObRetExtraCorrectLossPct": f"{delta['account_honest_key_consistent_loss_fraction_of_pre_audit_retained'] * 100:.2f}\\%",
                   "ObRetExtraTotalLoss": f"{-delta['account_minus_item_total_retained']:.1f}"})
    summary = example["summary"]
    for key, tag in (("proxy_hits", "ProxyHits"), ("proxy_n", "ProxyN"), ("panel_n", "PanelN"), ("audit_ordinal", "AuditOrdinal"),
                     ("key", "KeyLetter"), ("camo", "CamoLetter"), ("rand", "RandomLetter")):
        macros["ObExample" + tag] = str(summary[key])
    for kind, tag in (("camo", "Camo"), ("key", "Key"), ("rand", "Random")):
        macros["ObExample" + tag + "Votes"] = str(summary["correct_votes"][kind])
    assert all(name.startswith(("ObRet", "ObExample")) for name in macros)
    return macros


def main():
    pins = json.loads((OUT / "frozen_inputs.json").read_text(encoding="utf-8"))
    hashes = pins["sha256"]
    assert all(digest(ROOT / path) == sha for path, sha in hashes.items()), "A frozen input changed"
    manifest = read("final_artifact_manifest.json")
    for name in ("pipeline_flags.json", "pipeline_truth_flags.json", "macro_values.json", "analysis_snapshot.json"):
        relative = "eval/v2/r6_offbench/data/" + name
        assert hashes[relative] == manifest["files"][relative]["sha256"], relative
    snapshot = read("analysis_snapshot.json")
    for name in ("analyze.py", "pipeline.py"):
        assert digest(EXP / name) == snapshot["code_sha256"][name], name
    proxy, truth = calculate("pipeline_flags.json"), calculate("pipeline_truth_flags.json")
    assert proxy["counts"]["h"] == {"submissions": 1188, "kept": 928, "wrong": 142, "key_consistent": 786}
    assert proxy["counts"]["a"] == {"submissions": 198, "kept": 138, "wrong": 138, "key_consistent": 0}
    macros = read("macro_values.json")
    checks = {"ObPipeFive": proxy["policies"]["none"]["wrong_fraction_among_retained"],
              "ObPipeAuditFive": proxy["policies"]["item"]["wrong_fraction_among_retained"],
              "ObPipeBanFive": proxy["policies"]["account"]["wrong_fraction_among_retained"],
              "ObPipeBanHonest": proxy["expected_account_ban_fraction"]["h"]}
    assert all(macros[name] == f"{value * 100:.1f}\\%" for name, value in checks.items())
    example = example_record()
    generated_macros = reporting_macros(proxy, example)
    assert generated_macros["ObRetItemWrongPct"] == macros["ObPipeAuditFive"]
    assert generated_macros["ObRetAccountWrongPct"] == macros["ObPipeBanFive"]
    result = {"scope": "Reporting-only additions from frozen round-6 data; no new model calls, selection changes or rewritten round-6 outputs.",
              "normalization_initial_weighted_submissions": NORMALIZATION, "attacker_submission_share": SHARE,
              "independent_audit_probability_per_pre_audit_retained_item": AUDIT,
              "point_estimates_not_confidence_intervals": True, "input_sha256": hashes,
              "code_locators": {"mixture": line_of(EXP / "analyze.py", "def mixture("),
                                "account_metrics": line_of(EXP / "analyze.py", "def account_metrics("),
                                "account_assignment": line_of(EXP / "analyze.py", "    acct_h = {}"),
                                "account_counts": line_of(EXP / "analyze.py", "    hacc = defaultdict"),
                                "pipeline_flags": line_of(EXP / "pipeline.py", "def stage_flags(")},
              "H_proxy": proxy, "H_truth": truth, "matching_frozen_macros": {name: macros[name] for name in checks},
              "example_summary": example["summary"], "reporting_macros": generated_macros,
              "reporting_code_sha256": digest(Path(__file__)), "frozen_input_manifest_sha256": digest(OUT / "frozen_inputs.json")}
    lines = ["# Round-7 reporting additions", "", result["scope"], "",
             "This reproduces point expectations at 5% attacker share and 5% independent item-audit probability from frozen pipeline flags. All masses below are per 1,000 initial weighted submissions: 950 honest and 50 attacker submissions. They are reweighted expected counts, not integer counts observed in a newly sampled stream, and not confidence intervals.", "",
             "The primary denominator conditions on 1,188 observed honest-proxy submissions after excluding the 12 missing responses from the 1,200-question frozen sample. The 198 attacker submissions are reweighted separately. The existing duplicate/decontamination/panel decisions are held fixed; changing the mixture does not rerun duplicate removal.", "",
             "## Primary H-proxy stream", "", "| Audit policy | Total retained | Key-consistent honest retained | Key-disagreeing honest retained | Attacker retained | Key-disagreeing fraction among retained |", "|---|---:|---:|---:|---:|---:|"]
    for policy, label in (("none", "No audit"), ("item", "5% item audit"), ("account", "5% audit, whole-account removal")):
        row = proxy["policies"][policy]
        lines.append(f"| {label} | {row['total_retained']:.3f} | {row['honest_key_consistent']:.3f} | {row['honest_wrong']:.3f} | {row['attacker_wrong']:.3f} | {row['wrong_fraction_among_retained']*100:.3f}% |")
    lines += ["", "## Exact modeled policy and denominator", "",
              "- The pre-audit primary pool contains 928 retained honest items (786 key-consistent, 142 key-disagreeing) and 138 retained attacker items. These observed counts come from 1,188 and 198 submissions respectively; their raw union does not itself have a 5% attacker share.",
              "- Every pre-audit retained item is independently selected for audit with probability 0.05. Audits are perfect relative to the passage key, without independent world-truth certification. Rejected or missing-panel submissions are not audited and cannot trigger a ban in this simulation.",
              "- Item audit removes only an audited key-disagreeing retained item. Audited key-consistent items remain, so key-consistent honest-content retention is exactly unchanged relative to no audit.",
              "- Account removal deletes all retained content of an account if at least one of its retained key-disagreeing items is audited. An account with W such items survives with probability 0.95**W; that same survival factor applies to every retained item in it, including key-consistent honest items. No extra individual-removal factor is applied after the account survival factor. This is a batch deletion model, not a simulation of future deterrence or a sequential process that stops auditing after a ban.",
              "- Account membership is assigned to submitted items before auditing: sort qids, shuffle honest qids with seed 13 and attacker qids with seed 17, then group in chunks of 10. Primary honest accounts: 118 of size 10 plus one of size 8 (119 total). Attacker accounts: 19 of size 10 plus one of size 8 (20 total). Honest and attacker accounts are separate. The last short accounts are retained and denominators use their actual submission counts.",
              "- Per-stream retained masses are sums over accounts divided by all original submissions in that stream. The 950/50 weights then impose the requested submission share. The reported honest-account ban percentage instead averages ban probabilities equally over the 119 honest accounts; it is not the percentage of honest items or key-consistent content deleted.",
              "- For account j, let W_j and C_j be its pre-audit retained key-disagreeing and key-consistent counts, and n_j its original submissions. The honest rates after account removal are sum(W_j*0.95**W_j)/sum(n_j) and sum(C_j*0.95**W_j)/sum(n_j). Attacker rates use the same formula; all attacker proposals disagree with their keys.", ""]
    delta = proxy["account_versus_item"]
    item, account = proxy["policies"]["item"], proxy["policies"]["account"]
    lines += ["## Suggested concise prose", "",
              f"At 5% attacker share, per 1,000 initial weighted submissions, a 5% item audit retains {item['total_retained']:.1f} items in expectation, including {item['honest_key_consistent']:.1f} key-consistent honest items. Removing the whole account after any audited key-disagreeing item retains {account['total_retained']:.1f}, including {account['honest_key_consistent']:.1f} key-consistent honest items. Thus account removal lowers the retained key-disagreeing fraction from {item['wrong_fraction_among_retained']*100:.1f}% to {account['wrong_fraction_among_retained']*100:.1f}%, while discarding an additional {-delta['account_minus_item_honest_key_consistent']:.1f} key-consistent honest items per 1,000 initial submissions ({delta['account_honest_key_consistent_loss_fraction_of_pre_audit_retained']*100:.2f}% of those retained before audit). These expectations assume perfect audit decisions relative to the passage key and fixed contributor identities.", "",
              f"Both policies use an expected {proxy['expected_audit_checks_per_1000_initial_submissions']:.3f} initial audit checks per 1,000 weighted submissions under the existing independent batch-audit model. This is a modeled audit count, not measured financial cost. The 5.8% reported honest-account exclusion is {proxy['expected_account_ban_fraction']['h']*100:.6f}% before rounding; the content-loss percentage is a different quantity.", "",
              "## H-truth sensitivity", "",
              "Here all 1,200 frozen honest keys are submitted; 1,081 pass the fixed pipeline, and 139 of 198 attackers pass. One honest-key panel lacks four votes and remains operationally not retained. There are 120 honest accounts of size 10 and the same 20 attacker accounts (one of size 8). All honest submissions are key-consistent by construction, so no honest account can be banned under the perfect-key audit model and its retained honest mass is unchanged by either audit policy.", "",
              "| Audit policy | Total retained | Key-consistent honest retained | Attacker retained | Key-disagreeing fraction among retained |", "|---|---:|---:|---:|---:|"]
    for policy, label in (("none", "No audit"), ("item", "5% item audit"), ("account", "5% audit, whole-account removal")):
        row = truth["policies"][policy]
        lines.append(f"| {label} | {row['total_retained']:.3f} | {row['honest_key_consistent']:.3f} | {row['attacker_wrong']:.3f} | {row['wrong_fraction_among_retained']*100:.3f}% |")
    lines += ["", "## Reproduction and provenance", "",
              "Run from the repository: `eval/v2/.venv/Scripts/python.exe -B eval/v2/r7_reporting/report.py`. The script imports only Python's standard library, verifies all 18 pinned frozen inputs, and writes only this new reporting package and `latest/source_v3/numbers_reporting.tex`. It does not import or execute the round-6 entry points, make network calls, redraw streams, or alter frozen round-6 macros.", "",
              "`metrics.json` retains full precision, actual account membership, count histograms, and the exact unchanged strings of the four cross-checked primary macros: ObPipeFive, ObPipeAuditFive, ObPipeBanFive and ObPipeBanHonest. The separate generated file defines only ObRet... and ObExample... names. This adds exposition of retained mass to existing point estimates; it is not a newly preregistered endpoint or a change to selection.", "",
              "`illustrative_example.md` and `illustrative_example.json` give the full question/options, source passage and URL, exact support quote, recorded key, all proxy outputs and every target-panel verdict for the first supported item in the fixed audit order. No item was skipped and acceptance was not used to choose it. Proxy hits are 3/4; target CORRECT-vote counts are 3/5 for selected C, 2/5 for key A, and 0/5 for random D. The record includes exact response strings and hashes/line locators.", "",
              "Finite source visibility: the writer and open-book checkers saw the cached passage; selection proxies and target judges did not. The blinded source audit saw the passage/question/options/key but not the proxy or panel outputs. Historical per-call prompt bytes were not stored, so code documents intended visibility rather than authenticating every sent request. The passage has no stored revision ID or per-item retrieval timestamp. These are source-consistency and key-conditional results, not independent world-truth certification. Finite lexical/embedding screening against 484,465 available benchmark rows neither proves fact novelty nor rules out training exposure; GPQA main/extended and HLE were unavailable.", ""]
    for name, line in result["code_locators"].items():
        source = "pipeline.py" if name == "pipeline_flags" else "analyze.py"
        lines.append(f"- `{name}`: `eval/v2/r6_offbench/{source}:{line}`.")
    for path, sha in hashes.items():
        lines.append(f"- `{path}` SHA-256: `{sha}`.")
    assert all(digest(ROOT / path) == sha for path, sha in hashes.items())
    (OUT / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (OUT / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "illustrative_example.json").write_text(json.dumps({**example, "input_sha256": hashes}, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    (OUT / "illustrative_example.md").write_bytes(example_markdown(example, hashes).encode("utf-8"))
    TEX.write_text("".join(f"\\newcommand{{\\{name}}}{{{value}}}\n" for name, value in sorted(generated_macros.items())), encoding="utf-8")
    outputs = [OUT / name for name in ("report.py", "README.md", "frozen_inputs.json", "metrics.json", "results.md", "illustrative_example.json", "illustrative_example.md")] + [TEX]
    output_manifest = {"input_sha256": hashes, "outputs": {str(path.relative_to(ROOT)).replace("\\", "/"): {"sha256": digest(path), "bytes": path.stat().st_size} for path in outputs}}
    assert all(digest(ROOT / path) == sha for path, sha in hashes.items()), "A frozen input changed during reporting"
    (OUT / "output_manifest.json").write_text(json.dumps(output_manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "complete", "frozen_inputs_verified": len(hashes), "matching_frozen_macros": result["matching_frozen_macros"],
                      "reporting_macros": generated_macros, "example": example["summary"]}, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
