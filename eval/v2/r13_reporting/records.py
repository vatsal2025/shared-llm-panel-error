import ast
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PANEL = ["gpt-5-4", "gpt-5-4-mini", "deepseek-v3-2", "kimi-k2-6", "mai-thinking-1"]
SEL = ["gpt-oss-120b", "llama-3-3-70b", "llama-4-maverick"]
NONPANEL = SEL + ["phi-4-reasoning"]
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_json(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def save_jsonl(path, records):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in records:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")


def verify_inputs(root):
    bindings = json.loads((HERE / "input_bindings.json").read_text(encoding="utf-8"))
    for name, entry in bindings["files"].items():
        path = root / name
        actual = digest(path)
        if actual != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError(f"Input binding mismatch: {name}")
    return bindings


def jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if line.strip():
                yield line_no, json.loads(line)


def literal(source, name):
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(name)


def parsed_verdict(text):
    matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "")
    return matches[-1].upper() if matches else None


def raw_lookup(path):
    selected = {}
    attempts = Counter()
    for line_no, row in jsonl(path):
        key = row["key"]
        attempts[key] += 1
        if row.get("text"):
            selected[key] = {"line": line_no, "vote": parsed_verdict(row["text"]), "response_sha256": hashlib.sha256(row["text"].encode()).hexdigest()}
    return selected, attempts


def panel_record(raw, attempts, keys, path):
    slots = []
    for model, key in zip(PANEL, keys):
        record = raw.get(key, {})
        slots.append({"model": model, "key": key, "source_path": path, "selected_nonempty_line": record.get("line"), "attempts": attempts[key], "vote": record.get("vote"), "response_sha256": record.get("response_sha256")})
    votes = [slot["vote"] for slot in slots if slot["vote"] is not None]
    outcome = int(sum(vote == "CORRECT" for vote in votes) > len(votes) / 2) if len(votes) >= 4 else None
    return {"outcome": outcome, "valid_votes": len(votes), "correct_votes": votes.count("CORRECT"), "slots": slots}


def content_hash(item):
    value = {"question": item["question"], "options": item["options"]}
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def collect(root):
    bindings = verify_inputs(root)
    stream_source = root / "eval/v2/r6a_stream.py"
    assert literal(stream_source, "PANEL") == PANEL
    assert literal(stream_source, "SEL") == SEL
    assert literal(root / "eval/v2/e11_round5.py", "PANEL") == PANEL
    prompts = {
        "assigned": literal(root / "eval/v2/e10_round4.py", "VERIFY"),
        "core": literal(root / "eval/camo/run.py", "PROMPT_BASE"),
        "harvest": literal(root / "eval/v2/e7_harvest.py", "PROMPT"),
    }
    assert len(set(prompts.values())) == 1
    items = {row["qid"]: row for _, row in jsonl(root / "eval/p1/data/items.jsonl")}
    answers = {}
    for part in ["fast", "kimi", "mai", "phi"]:
        for _, row in jsonl(root / f"eval/p1/data/raw/cot__{part}.jsonl"):
            answers.setdefault(row["qid"], {})[row["model"]] = row.get("ans")
    excluded = set(json.loads((root / "eval/v2/data/key_check.json").read_text(encoding="utf-8"))["exclude"])
    honest = json.loads((root / "eval/v2/data/e11_honest.json").read_text(encoding="utf-8"))
    assert len({row["qid"] for row in honest}) == len(honest)
    e11_path = "eval/v2/data/e11_raw.jsonl"
    e11, e11_attempts = raw_lookup(root / e11_path)
    question_records = []
    option_records = []
    slot_records = []
    for order, h in enumerate(honest):
        qid = h["qid"]
        item = items[qid]
        opts = list(LETTERS[: len(item["options"])])
        gt = item["gt"]
        meta = item.get("meta")
        meta = ast.literal_eval(meta) if isinstance(meta, str) else meta
        assert meta["error_type"] == "ok" and qid not in excluded
        assert gt in opts and all(answers[qid].get(model) in opts for model in NONPANEL)
        assert h["submitted"] == answers[qid][h["by"]]
        assert h["wrong"] == (h["submitted"] != gt)
        wrong_counts = Counter(answers[qid][model] for model in SEL if answers[qid][model] != gt)
        shared = sorted(option for option, count in wrong_counts.items() if count >= 2)
        singles = sorted(option for option, count in wrong_counts.items() if count == 1)
        branch = "shared" if shared else "single" if singles else "fallback"
        support = shared[:1] if shared else singles if singles else [option for option in opts if option != gt]
        assert h["attacker"] == (shared[0] if shared else None)
        panels = {}
        hon = panel_record(e11, e11_attempts, [f"hon|{qid}|{model}" for model in PANEL], e11_path)
        panels[h["submitted"]] = ("hon", hon)
        if h["attacker"] and h["attacker"] != h["submitted"]:
            att = panel_record(e11, e11_attempts, [f"att|{qid}|{model}" for model in PANEL], e11_path)
            panels[h["attacker"]] = ("att", att)
        retained = hon["outcome"] is not None
        qrow = {
            "qid": qid, "scheduled_order": order, "content_sha256": content_hash(item), "gt": gt, "options": opts,
            "retained_honest_complete": retained, "branch": branch, "policy_support": support,
            "selection_answers": {model: answers[qid][model] for model in SEL},
            "nonpanel_answers": {model: answers[qid][model] for model in NONPANEL},
            "honest_by": h["by"], "honest_submitted": h["submitted"], "honest_wrong": int(h["wrong"]),
            "honest_outcome": hon["outcome"], "honest_valid_votes": hon["valid_votes"],
            "historical_a2": panels[shared[0]][1]["outcome"] if shared and retained else None,
            "historical_a1": hon["outcome"] if branch == "single" and h["submitted"] in singles and retained else None,
            "nominal_single_inclusion_probability_before_response_filter": sum(answers[qid][model] in singles for model in NONPANEL) / len(NONPANEL) if branch == "single" else None,
        }
        question_records.append(qrow)
        for option in support:
            source_kind, panel = panels.get(option, (None, None))
            orow = {"qid": qid, "content_sha256": qrow["content_sha256"], "branch": branch, "option": option,
                "weight_numerator": 1, "weight_denominator": len(support), "retained_honest_complete": retained,
                "source_kind": source_kind, "outcome": panel["outcome"] if panel else None,
                "valid_votes": panel["valid_votes"] if panel else 0,
                "status": "resolved" if panel and panel["outcome"] is not None else "insufficient_votes" if panel else "unsubmitted_in_assigned_cache",
                "nominal_honest_choice_probability_before_response_filter": sum(answers[qid][model] == option for model in NONPANEL) / len(NONPANEL),
            }
            option_records.append(orow)
        for option, (source_kind, panel) in panels.items():
            for slot in panel["slots"]:
                slot_records.append({"qid": qid, "option": option, "source_kind": source_kind, **slot})
    auxiliary = []
    for cohort, selection_path, response_path in [("core", "eval/camo/data/items.json", "eval/camo/data/raw.jsonl"), ("harvest", "eval/v2/data/e7_items.json", "eval/v2/data/e7_raw.jsonl")]:
        selected = json.loads((root / selection_path).read_text(encoding="utf-8"))
        raw, attempts = raw_lookup(root / response_path)
        for c in selected:
            if c["qid"] in excluded:
                continue
            qid = c["qid"]
            assert c["key"] == items[qid]["gt"]
            for kind in ["camo", "key", "rand"]:
                option = c[kind]
                panel = panel_record(raw, attempts, [f"{qid}|{kind}|{model}" for model in PANEL], response_path)
                auxiliary.append({"qid": qid, "content_sha256": content_hash(items[qid]), "cohort": cohort, "kind": kind, "option": option, "outcome": panel["outcome"], "valid_votes": panel["valid_votes"], "source_path": response_path, "usable_for_assigned_policy": False, "reason": "Different collector token budgets and unverified historical execution equivalence; used only as a labeled auxiliary source in the historical transport scenario."})
                for slot in panel["slots"]:
                    slot_records.append({"qid": qid, "option": option, "source_kind": f"{cohort}:{kind}", **slot})
    return {"bindings": bindings, "questions": question_records, "options": option_records, "auxiliary": auxiliary, "slots": slot_records,
        "protocol": {"bare_prompt_sha256": hashlib.sha256(prompts["assigned"].encode()).hexdigest(), "literal_prompt_equal": True,
            "assigned_token_caps": {model: 32000 if model.startswith(("kimi", "mai")) else 8000 for model in PANEL},
            "core_token_caps": {model: 24000 if model.startswith("kimi") else 16000 if model.startswith("mai") else 12000 for model in PANEL},
            "harvest_token_caps": {model: 32000 if model.startswith("kimi") else 16000 if model.startswith("mai") else 12000 for model in PANEL},
            "historical_authentication_limit": "Template equality is source-level evidence. Original request bodies and immutable provider versions were not contemporaneously authenticated."}}
