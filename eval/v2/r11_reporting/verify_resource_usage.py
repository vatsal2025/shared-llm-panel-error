import argparse
import ast
import hashlib
import io
import json
import re
import tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay-dir", type=Path, default=HERE / "verification_replay")
    args = parser.parse_args()
    provenance = json.loads((HERE / "resource_usage_provenance.json").read_text(encoding="utf-8"))
    syntax = {}
    for name in ("resource_usage.py", "verify_resource_usage.py"):
        source = (HERE / name).read_text(encoding="utf-8")
        ast.parse(source)
        assert not any(token.type == tokenize.COMMENT for token in tokenize.generate_tokens(io.StringIO(source).readline))
        syntax[name] = {"sha256": digest(HERE / name), "syntax": "pass", "comments": 0}
    assert syntax["resource_usage.py"]["sha256"] == provenance["code_sha256"]
    input_hashes = {name: digest(ROOT / name) for name in provenance["inputs_sha256"]}
    assert input_hashes == provenance["inputs_sha256"]
    deterministic = sorted(provenance["outputs_sha256"]) + ["resource_usage_provenance.json"]
    hashes = {}
    for name in deterministic:
        expected = digest(HERE / name)
        if name in provenance["outputs_sha256"]:
            assert expected == provenance["outputs_sha256"][name]
        assert digest(args.replay_dir / name) == expected
        hashes[name] = expected
    macro_source = (HERE / "numbers_resource_usage.tex").read_text(encoding="utf-8")
    names = re.findall(r"\\newcommand\{\\(RRes[A-Za-z]+)\}", macro_source)
    assert len(names) == len(set(names)) == provenance["macro_definitions"]
    uses = set()
    for name in ("resource_usage_table.tex", "resource_usage_paragraph.tex"):
        uses.update(re.findall(r"\\(RRes[A-Za-z]+)", (HERE / name).read_text(encoding="utf-8")))
    assert uses <= set(names)
    receipt = {"scope": "Syntax, zero-comment tokens, macro coverage, original input hashes and deterministic scratch replay only. The root's separate verifier performs independent direct-ledger arithmetic.", "syntax": syntax, "original_inputs_sha256": input_hashes, "original_inputs_unchanged": True, "deterministic_replay_sha256": hashes, "deterministic_files_identical": len(hashes), "macro_definitions": len(names), "candidate_macro_uses_defined": True, "nondeterministic_run_receipt_excluded": True, "new_model_network_inference_training_or_collection_calls": 0}
    (HERE / "resource_usage_verification.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"deterministic_files_identical": len(hashes), "macro_definitions": len(names), "original_inputs_unchanged": True, "code_comments": 0}, indent=2))


if __name__ == "__main__":
    main()
