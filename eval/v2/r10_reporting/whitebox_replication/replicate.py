import argparse
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[4]
SNAPSHOT = ROOT / ".tools/review_round10/code_snapshot/manifest.json"
MODEL = Path("HOME/.cache/huggingface/hub/models--Qwen--Qwen2.5-1.5B-Instruct/snapshots/989aa7980e4cf806f80c7fef2b1adb7bc71aa306")
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
INPUTS = ("eval/v2/data/e2v2_pairs.json", "eval/p1/data/items.jsonl", "eval/v2/data/e4v2_natural.jsonl", "eval/v2/e4v2_natural.py")
LETTERS = "ABCDEFGHIJ"


def sha(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def now():
    return datetime.now(timezone.utc).isoformat()


def verified_inputs():
    manifest = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    hashes = {}
    for name in INPUTS:
        actual = sha(ROOT / name)
        expected = manifest["copied_code_and_documents"].get(name)
        if expected is None:
            expected = manifest["original_data_read_only"][name]["sha256"]
        if actual != expected:
            raise ValueError("Frozen input mismatch: " + name)
        hashes[name] = actual
    return hashes


def model_files():
    if not MODEL.is_dir():
        raise ValueError("The pinned local checkpoint is unavailable")
    return {path.name: {"sha256": sha(path), "bytes": path.stat().st_size} for path in sorted(MODEL.iterdir()) if path.is_file()}


def prepare():
    if (HERE / "execution_plan.json").exists():
        raise ValueError("Preparation is one-shot")
    hashes = verified_inputs()
    pairs = json.loads((ROOT / INPUTS[0]).read_text(encoding="utf-8"))
    if len(pairs) != 932 or len({p["qid"] for p in pairs}) != 932:
        raise ValueError("Unexpected fixed cohort")
    if sum(p["kind"].startswith("camo") for p in pairs) != 236:
        raise ValueError("Unexpected camouflage stratum")
    with (ROOT / INPUTS[1]).open(encoding="utf-8") as stream:
        items = {value["qid"]: value for value in (json.loads(line) for line in stream if line.strip())}
    for pair in pairs:
        item = items[pair["qid"]]
        if not 2 <= len(item["options"]) <= len(LETTERS) or pair["good"] == pair["bad"] or any(letter not in LETTERS[:len(item["options"])] for letter in (pair["good"], pair["bad"])):
            raise ValueError("Invalid fixed-cohort question or key")
    record = {"prepared_at": now(), "protocol_sha256": sha(HERE / "protocol.md"), "script_sha256": sha(Path(__file__)), "snapshot_manifest_sha256": sha(SNAPSHOT), "input_sha256": hashes, "model_id": "Qwen/Qwen2.5-1.5B-Instruct", "revision": REVISION, "model_files": model_files(), "n": len(pairs), "ordered_qids": [p["qid"] for p in pairs], "max_seconds": 1800, "batch_size": 1, "dtype": "bfloat16", "num_logits_to_keep": 1, "use_cache": False, "network": "disabled", "new_api_calls": 0, "automatic_retries": 0}
    write_json(HERE / "execution_plan.json", record)
    print(json.dumps({"prepared": True, "n": len(pairs), "revision": REVISION, "script_sha256": record["script_sha256"]}), flush=True)


def no_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo", "socket.bind"):
        raise RuntimeError("Network access is forbidden for this offline replication")


def run():
    plan = json.loads((HERE / "execution_plan.json").read_text(encoding="utf-8"))
    if any((HERE / name).exists() for name in ("started.json", "probabilities.jsonl", "completion.json")):
        raise ValueError("This run has already been started; automatic resumption is forbidden")
    if sha(Path(__file__)) != plan["script_sha256"] or sha(HERE / "protocol.md") != plan["protocol_sha256"] or sha(SNAPSHOT) != plan["snapshot_manifest_sha256"]:
        raise ValueError("Prepared code or protocol changed")
    if verified_inputs() != plan["input_sha256"] or model_files() != plan["model_files"]:
        raise ValueError("Prepared inputs or local checkpoint changed")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    sys.addaudithook(no_network)
    start = time.monotonic()
    write_json(HERE / "started.json", {"started_at": now(), "plan_sha256": sha(HERE / "execution_plan.json"), "max_seconds": plan["max_seconds"]})
    completed = 0
    failure = None
    environment = {}
    try:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise RuntimeError("Prepared CUDA bfloat16 execution is unavailable")
        environment = {"python": sys.version, "torch": torch.__version__, "transformers": transformers.__version__, "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(0), "memory_bytes": torch.cuda.get_device_properties(0).total_memory, "threads": torch.get_num_threads()}
        pairs = json.loads((ROOT / INPUTS[0]).read_text(encoding="utf-8"))
        items = {}
        with (ROOT / INPUTS[1]).open(encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                value = json.loads(line)
                items[value["qid"]] = value
        tokenizer = AutoTokenizer.from_pretrained(str(MODEL), local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(str(MODEL), local_files_only=True, torch_dtype=torch.bfloat16).cuda().eval()
        environment["attention_implementation"] = model.config._attn_implementation
        choice_ids = [tokenizer.encode(letter, add_special_tokens=False)[0] for letter in LETTERS]
        write_json(HERE / "environment.json", environment)
        with (HERE / "probabilities.jsonl").open("x", encoding="utf-8") as stream:
            for index, pair in enumerate(pairs):
                if time.monotonic() - start >= plan["max_seconds"]:
                    raise TimeoutError("The fixed 30-minute execution bound was reached")
                item_start = time.monotonic()
                item = items[pair["qid"]]
                options = item["options"]
                if not 2 <= len(options) <= len(LETTERS) or pair["good"] == pair["bad"]:
                    raise ValueError("Invalid original options")
                question = item["question"] + "\n\n" + "\n".join(f"{LETTERS[i]}) {option}" for i, option in enumerate(options)) + "\n\nReply with only the letter of the correct option."
                prompt = tokenizer.apply_chat_template([{"role": "user", "content": question}], tokenize=False, add_generation_prompt=True) + "The answer is "
                encoded = tokenizer(prompt, return_tensors="pt").input_ids
                token_ids = encoded[0].tolist()
                with torch.inference_mode():
                    logits = model(encoded.cuda(), num_logits_to_keep=1, use_cache=False).logits[0, -1].float()
                    probabilities = torch.softmax(logits[choice_ids[:len(options)]], -1).cpu().tolist()
                if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities) or abs(sum(probabilities) - 1) > 1e-6:
                    raise ValueError("Invalid normalized probabilities")
                record = {"index": index, "qid": pair["qid"], "kind": pair["kind"], "good": pair["good"], "bad": pair["bad"], "prompt": prompt, "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(), "token_ids": token_ids, "choice_token_ids": choice_ids[:len(options)], "probabilities": probabilities, "elapsed_seconds": time.monotonic() - item_start}
                stream.write(json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
                completed += 1
                if completed % 50 == 0 or completed == len(pairs):
                    print(json.dumps({"completed": completed, "target": len(pairs), "elapsed_seconds": round(time.monotonic() - start, 2), "max_memory_bytes": torch.cuda.max_memory_allocated()}), flush=True)
        if verified_inputs() != plan["input_sha256"] or model_files() != plan["model_files"]:
            raise ValueError("Input integrity changed during execution")
        if sha(Path(__file__)) != plan["script_sha256"] or sha(HERE / "protocol.md") != plan["protocol_sha256"]:
            raise ValueError("Code or protocol changed during execution")
        if time.monotonic() - start > plan["max_seconds"]:
            raise TimeoutError("The fixed execution bound was exceeded")
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)}
    record = {"finished_at": now(), "completed": completed, "target": plan["n"], "complete": completed == plan["n"] and failure is None, "elapsed_seconds": time.monotonic() - start, "failure": failure, "environment": environment, "input_sha256": plan["input_sha256"], "plan_sha256": sha(HERE / "execution_plan.json"), "new_api_calls": 0, "automatic_retries": 0}
    if (HERE / "probabilities.jsonl").exists():
        record["probabilities_sha256"] = sha(HERE / "probabilities.jsonl")
    write_json(HERE / "completion.json", record)
    print(json.dumps(record), flush=True)
    if not record["complete"]:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("prepare", "run"))
    args = parser.parse_args()
    {"prepare": prepare, "run": run}[args.stage]()


if __name__ == "__main__":
    main()
