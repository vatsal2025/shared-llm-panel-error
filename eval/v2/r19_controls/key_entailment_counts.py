import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    blob = (ROOT / "eval/v2/r9_evidence/data/source_audit.json").read_bytes()
    audit = json.loads(blob)
    harvest = {item["qid"]: item for item in json.loads((ROOT / "eval/v2/r6_offbench/data/H.json").read_text(encoding="utf-8"))}
    both_key = 0
    any_camo = 0
    both_parsed = 0
    for row in audit["rows"]:
        if row["cohort"] != "harvest":
            continue
        readers = list(row["readers"].values())
        if not all(reader.get("parsed") for reader in readers):
            continue
        both_parsed += 1
        key = harvest[row["qid"]]["key"]
        camo = harvest[row["qid"]]["camo"]
        both_key += all(reader["original_labels"][key] == "entailed" for reader in readers)
        any_camo += any(reader["original_labels"][camo] == "entailed" for reader in readers)
    result = {"source_audit_sha256": hashlib.sha256(blob).hexdigest(), "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "harvest_both_parsed": both_parsed, "both_readers_key_entailed": both_key, "either_reader_camo_entailed": any_camo}
    (HERE / "data/key_entailment_counts.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
