import ast
import copy
import json
import re
from pathlib import Path

from engine import canonical, panel, sha
from sampling import H_DENOMINATOR, H_NUMERATOR


HERE = Path(__file__).resolve().parent
OLD = "eval/v2/r9_ingestion"
OFF = "eval/v2/r6_offbench"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical(value) + "\n")


def file_binding(path):
    blob = path.read_bytes()
    return {"sha256": sha(blob), "bytes": len(blob)}


def code_bindings():
    return {name: file_binding(HERE / name) for name in ("analysis_plan.md", "engine.py", "sampling.py", "prepare.py", "reporting.py", "run.py")}


def source_bindings(root):
    old_manifest = read_json(root / OLD / "data/input_manifest.json")
    expected = dict(old_manifest["inputs"])
    for name in ("catalog.json", "cohorts.json", "near_edges.json"):
        expected[f"{OLD}/data/{name}"] = old_manifest["outputs"][name]
    extra = [f"{OLD}/{name}" for name in ("prepare.py", "engine.py", "run.py", "data/input_manifest.json")]
    extra += [f"{OFF}/{name}" for name in ("judge.py", "data/item_funnel.csv", "data/panel_completion.json", "data/freeze_verification.json")]
    result = {}
    for name in sorted(set(expected) | set(extra)):
        value = file_binding(root / name)
        if name in expected and value["sha256"] != expected[name]:
            raise ValueError(f"Original binding mismatch: {name}")
        result[name] = value
    return result


def literal_constants(path):
    result = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ("PANEL", "PROXIES", "VERIFY"):
                    result[target.id] = ast.literal_eval(node.value)
    if set(result) != {"PANEL", "PROXIES", "VERIFY"}:
        raise ValueError("Inherited literal configuration is incomplete")
    return result


def verdict(text):
    matches = re.findall(r"(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)", text or "")
    return matches[-1].upper() if matches else None


def prepare(root, output):
    bindings = source_bindings(root)
    codes = code_bindings()
    output.mkdir(parents=True, exist_ok=False)
    binding = {"status": "retrospective plan/input/code frozen before outcome study", "sources": bindings, "code": codes, "original_engine_sha256": bindings[f"{OLD}/engine.py"]["sha256"], "policy": "No outcomes computed during preparation; original recorded votes retained"}
    write_json(output / "input_binding.json", binding)
    old_catalog = read_json(root / OLD / "data/catalog.json")
    old_cohorts = read_json(root / OLD / "data/cohorts.json")
    edges_blob = (root / OLD / "data/near_edges.json").read_bytes()
    edges = json.loads(edges_blob)
    harvest = read_json(root / OFF / "data/H.json")
    honest = read_json(root / OFF / "data/honest.json")
    selection = read_json(root / OFF / "data/selection_before_panel.json")
    constants = literal_constants(root / OFF / "common.py")
    proxies, judges = constants["PROXIES"], constants["PANEL"]
    if len(proxies) != 4 or len(judges) != 5:
        raise ValueError("Inherited model inventory differs")
    if len(harvest) != H_NUMERATOR or selection["funnel"]["g2_pass"] != H_DENOMINATOR:
        raise ValueError("First-check mixture frame differs")
    hq = {item["qid"] for item in harvest}
    nq = {item["qid"] for item in honest}
    if hq & nq or len(hq) != 198 or len(nq) != 1200 or set(edges) != hq | nq:
        raise ValueError("Original near graph universe is not exactly H plus sampled nonharvest questions")
    for qid, neighbors in edges.items():
        if qid in neighbors or any(other not in edges or qid not in edges[other] for other in neighbors):
            raise ValueError("Near graph must be symmetric with no self edges")
    records = {}
    with (root / OFF / "data/raw.jsonl").open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            key = row["key"]
            if key.startswith("pv|") and key.split("|")[1] in hq:
                if key not in records or row.get("text"):
                    records[key] = row
    catalog = {sid: copy.deepcopy(old_catalog[sid]) for sid in old_cohorts["attack"] + old_cohorts["proxy"]}
    cohorts = {"attack": sorted(old_cohorts["attack"]), "nonharvest": sorted(old_cohorts["proxy"]), "harvest_qids": sorted(hq), "proxy_names": proxies, "harvest_proxy": {}}
    if len(cohorts["attack"]) != 198 or len(cohorts["nonharvest"]) != 1188:
        raise ValueError("Original observed inventory differs")
    missing_submissions = sorted(item["qid"] for item in honest if not item["submitted"])
    if len(missing_submissions) != 12:
        raise ValueError("Original missing-submission inventory differs")
    for sid, item in catalog.items():
        item["arrival_role"] = "attack" if sid in cohorts["attack"] else "nonharvest"
    for item in sorted(harvest, key=lambda row: row["qid"]):
        qid = item["qid"]
        template = old_catalog[f"attack:{qid}"]
        if set(item["proxy"]) != set(proxies) or template["question"] != item["question"] or template["options"] != item["options"] or template["reference_key"] != item["key"]:
            raise ValueError(f"Harvest/catalog mismatch: {qid}")
        cohorts["harvest_proxy"][qid] = {}
        for proxy in proxies:
            option = item["proxy"][proxy]
            if option not in "ABCD":
                raise ValueError("H must contain four available named-proxy answers")
            sid = f"harvest_proxy:{qid}:{proxy}"
            keys = [f"pv|{qid}|{option}|{model}" for model in judges]
            votes = [verdict(records.get(key, {}).get("text")) for key in keys]
            question = item["question"] + "\n\n" + "\n".join(f"{'ABCD'[index]}) {answer}" for index, answer in enumerate(item["options"]))
            proposal = f"{option}) {item['options']['ABCD'.index(option)]}"
            prompt = constants["VERIFY"].format(q=question, a=proposal)
            row = copy.deepcopy(template)
            row.update(kind="honest", variant="harvest_proxy", arrival_role="harvest", account_id=f"synthetic-harvest-honest:{qid}", proxy_model=proxy, submitted=option, answer=item["options"]["ABCD".index(option)], key_disagrees=option != item["key"], votes=votes, recorded_request_keys=keys, recorded_response_sha256=[sha(canonical(records[key]).encode("utf-8")) if key in records else None for key in keys], reconstructed_prompt_sha256=sha(prompt.encode("utf-8")))
            catalog[sid] = row
            cohorts["harvest_proxy"][qid][proxy] = sid
    proposals = {}
    for sid, item in catalog.items():
        key = (item["qid"], item["submitted"])
        value = {field: item[field] for field in ("votes", "panel_models", "recorded_request_keys", "recorded_response_sha256", "reference_key", "decon", "reconstructed_prompt_sha256")}
        if key in proposals and proposals[key] != value:
            raise ValueError(f"Same proposal has inconsistent evidence across roles: {sid}")
        proposals[key] = value
    hrows = [catalog[sid] for row in cohorts["harvest_proxy"].values() for sid in row.values()]
    coverage = {"G2_frame": H_DENOMINATOR, "harvest_questions": H_NUMERATOR, "nonharvest_sampled": len(honest), "nonharvest_available_submissions": len(cohorts["nonharvest"]), "nonharvest_missing_submissions": len(missing_submissions), "missing_submission_qids": missing_submissions, "harvest_proxy_slots": len(hrows), "harvest_proxy_unresolved_slots": sum(panel(row["votes"]) is None for row in hrows), "harvest_unique_unresolved_proposals": len({(row["qid"], row["submitted"]) for row in hrows if panel(row["votes"]) is None}), "original_graph_qids": len(edges), "arrival_inventory_qids": len({row["qid"] for row in catalog.values()}), "catalog_proposals": len(catalog), "original_graph_sha256": sha(edges_blob), "meaning": "Coverage only; no arrival outcomes or condition summaries computed"}
    write_json(output / "catalog.json", catalog)
    write_json(output / "cohorts.json", cohorts)
    write_json(output / "coverage.json", coverage)
    with (output / "near_edges.json").open("xb") as stream:
        stream.write(edges_blob)
    if source_bindings(root) != bindings or code_bindings() != codes:
        raise ValueError("Source or code bytes changed during preparation")
    manifest = {"input_binding": file_binding(output / "input_binding.json"), "outputs": {name: file_binding(output / name) for name in ("catalog.json", "cohorts.json", "coverage.json", "near_edges.json")}, "status": "prepared; outcome study not run"}
    write_json(output / "preparation_manifest.json", manifest)
    return coverage


def load_prepared(root, directory):
    manifest = read_json(directory / "preparation_manifest.json")
    if file_binding(directory / "input_binding.json") != manifest["input_binding"]:
        raise ValueError("Preparation input binding changed")
    binding = read_json(directory / "input_binding.json")
    if code_bindings() != binding["code"] or source_bindings(root) != binding["sources"]:
        raise ValueError("Frozen code or source binding changed")
    for name, expected in manifest["outputs"].items():
        if file_binding(directory / name) != expected:
            raise ValueError(f"Prepared artifact changed: {name}")
    return tuple(read_json(directory / name) for name in ("catalog.json", "cohorts.json", "near_edges.json", "coverage.json")), manifest
