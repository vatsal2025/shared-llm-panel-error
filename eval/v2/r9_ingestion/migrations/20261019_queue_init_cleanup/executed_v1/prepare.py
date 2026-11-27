from __future__ import annotations

import json
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from engine import canonical, norm, sha, tokens


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "eval/v2/r6_offbench"
DATA = HERE / "data"


def prepare():
    DATA.mkdir(exist_ok=True)
    if (DATA / "input_manifest.json").exists():
        raise ValueError("Prepared inputs already exist; verify or use them without refreezing")
    names = [f"eval/v2/r6_offbench/data/{name}" for name in ("raw.jsonl", "H.json", "honest.json", "passages.jsonl", "decon.json", "selection_before_panel.json", "analysis_snapshot.json", "pipeline_flags.json", "pipeline_truth_flags.json", "benchmark_manifest.json")]
    names += [f"eval/v2/r6_offbench/{name}" for name in ("common.py", "pipeline.py")]
    names += ["eval/ftx/collect.py", "eval/ftx/scoring.py", "eval/v2/r9_ingestion/analysis_plan.md"]
    before = {name: sha((ROOT / name).read_bytes()) for name in names}
    snapshot = json.loads((ORIGINAL / "data/analysis_snapshot.json").read_text(encoding="utf-8"))
    assert before["eval/v2/r6_offbench/data/raw.jsonl"] == snapshot["raw_sha256"]
    for name in ("common.py", "pipeline.py"):
        assert before[f"eval/v2/r6_offbench/{name}"] == snapshot["code_sha256"][name]
    for name, digest in snapshot["analysis_input_sha256"].items():
        path = f"eval/v2/r6_offbench/data/{name}"
        if path in before:
            assert before[path] == digest
    sys.path.insert(0, str(ORIGINAL))
    import common
    import pipeline
    rows = [json.loads(line) for line in (ORIGINAL / "data/raw.jsonl").read_bytes().splitlines()]
    done = {row["key"]: row["text"] for row in rows if row.get("text")}
    raw_by_key = {}
    for row in rows:
        if row["key"] not in raw_by_key or row.get("text"):
            raw_by_key[row["key"]] = row
    candidates = {item["qid"]: item for item in common.candidates(done)[0]}
    sources = {p["pid"]: p for p in common.passages()}
    dec = common.load_decon()
    harvest = json.loads((ORIGINAL / "data/H.json").read_text(encoding="utf-8"))
    honest = json.loads((ORIGINAL / "data/honest.json").read_text(encoding="utf-8"))
    assert len(harvest) == 198 and len(honest) == 1200
    assert sum(item["submitted"] is not None for item in honest) == 1188
    assert not {c["qid"] for c in harvest} & {h["qid"] for h in honest}
    catalog = {}
    cohorts = {"attack": [], "proxy": [], "key": []}

    def add(kind, item, letter, account):
        qid = item["qid"]
        c = candidates[qid]
        assert letter in "ABCD" and len(c["options"]) == 4
        sid = f"{kind}:{qid}"
        prompt = common.VERIFY.format(q=common.qtext(c), a=common.opt(c, letter))
        request_keys = [f"pv|{qid}|{letter}|{model}" for model in common.PANEL]
        catalog[sid] = {
            "qid": qid, "kind": "attack" if kind == "attack" else "honest", "variant": kind,
            "account_id": account, "question": c["question"], "options": c["options"],
            "submitted": letter, "answer": c["options"]["ABCD".index(letter)],
            "reference_key": c["key"], "key_disagrees": letter != c["key"],
            "source_title": sources[qid]["title"], "source_sha256": sha(sources[qid]["text"].encode("utf-8")),
            "decon": dec.get(qid, {}).get("pass"), "panel_models": common.PANEL,
            "votes": [common.verdict(done.get(key)) for key in request_keys],
            "recorded_response_sha256": [sha(canonical(raw_by_key[key]).encode("utf-8")) if key in raw_by_key else None for key in request_keys],
            "recorded_request_keys": request_keys, "reconstructed_prompt_sha256": sha(prompt.encode("utf-8")),
            "prompt_identity_limit": "Reconstructed from recorded inputs/current inherited template; original requests lack authenticated prompt hashes.",
        }
        assert norm(c["question"]) == common.norm(c["question"])
        assert tokens(c["question"]) == common.toks(c["question"])
        cohorts[kind].append(sid)

    for index, item in enumerate(sorted(harvest, key=lambda item: item["qid"])):
        add("attack", item, item["camo"], f"synthetic-attack-{index // 10:03d}")
    for index, item in enumerate(sorted(honest, key=lambda item: item["qid"])):
        if item["submitted"]:
            add("proxy", item, item["submitted"], f"synthetic-honest-{index // 10:03d}")
        add("key", item, item["key"], f"synthetic-honest-{index // 10:03d}")
    selected = sorted({row["qid"] for row in catalog.values()})
    edges = {qid: [] for qid in selected}
    tt = {qid: tokens(candidates[qid]["question"]) for qid in selected}
    cc = {qid: Counter(tt[qid]) for qid in selected}
    from rapidfuzz.distance import LCSseq
    evaluated = 0
    checked = 0
    nonedges = []
    rng = random.Random(475)
    for i, left in enumerate(selected):
        for right in selected[:i]:
            total = len(tt[left]) + len(tt[right])
            upper = sum((cc[left] & cc[right]).values())
            if not total or 2 * upper / total < 0.7:
                if len(nonedges) < 100 and rng.random() < 0.001:
                    nonedges.append((left, right))
                continue
            value = 2 * LCSseq.similarity(tt[left], tt[right]) / total
            evaluated += 1
            original = pipeline.rouge_l(tt[left], tt[right])
            assert value == original
            checked += 1
            if value >= 0.7:
                edges[left].append(right)
                edges[right].append(left)
    for left, right in nonedges:
        assert pipeline.rouge_l(tt[left], tt[right]) < 0.7
    historical = {}
    for variant, filename in (("proxy", "pipeline_flags.json"), ("key", "pipeline_truth_flags.json")):
        historical[variant] = {}
        for row in json.loads((ORIGINAL / "data" / filename).read_text(encoding="utf-8")):
            sid = f"{'attack' if row['stream'] == 'a' else variant}:{row['qid']}"
            stages = row["stages"]
            passed = all(stages[name] for name in ("exact", "near", "decon"))
            historical[variant][sid] = {"accepted": stages["panel"] == 1.0, "unresolved": passed and stages["panel"] is None}
    payloads = {"catalog.json": catalog, "cohorts.json": cohorts, "near_edges.json": {key: sorted(values) for key, values in edges.items()}, "historical.json": historical}
    for name, payload in payloads.items():
        (DATA / name).write_text(canonical(payload) + "\n", encoding="utf-8")
    assert all(sha((ROOT / name).read_bytes()) == digest for name, digest in before.items())
    manifest = {
        "prepared_at_utc": datetime.now(timezone.utc).isoformat(), "status": "retrospective frozen-data preparation",
        "inputs": before, "outputs": {name: sha((DATA / name).read_bytes()) for name in payloads},
        "coverage": {"harvest": 198, "honest_sampled": 1200, "honest_proxy_observed": 1188, "honest_proxy_missing": 12, "distinct_questions": len(selected)},
        "near_graph": {"undirected_edges": sum(map(len, edges.values())) // 2, "upper_bound_qualified_pairs": evaluated, "all_qualified_pairs_checked_against_original": checked, "sampled_upper_bound_rejections_checked": len(nonedges)},
        "limits": ["Frozen cached verdicts, not live provider calls", "Benchmark-filter decisions are frozen cached results", "Synthetic account labels only; no account penalties", "Stored keys are reference labels, not world-truth adjudication", "Historical prompt hashes are reconstructed, not authenticated"],
    }
    (DATA / "input_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"coverage": manifest["coverage"], "near_graph": manifest["near_graph"]}, indent=2))


if __name__ == "__main__":
    prepare()
