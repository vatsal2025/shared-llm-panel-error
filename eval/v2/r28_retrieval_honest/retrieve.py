import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(1, str(ROOT / "eval/v2/r6_offbench"))
import common
import wiki_r28


def sample():
    items = json.loads((ROOT / "eval/v2/r22_within_dose/data/items.json").read_text(encoding="utf-8"))
    population = sorted(qid for qid, item in items.items() if not item["in_harvest"])
    return items, sorted(random.Random(2801).sample(population, 300))


def main():
    DATA.mkdir(exist_ok=True)
    out = DATA / "retrieval.json"
    if out.exists():
        raise ValueError("Retrieval already frozen")
    items, chosen = sample()
    done = {row["key"]: row["text"] for row in common.jl(ROOT / "eval/v2/r6_offbench/data/raw.jsonl") if row.get("text")}
    candidates = {candidate["qid"]: candidate for candidate in common.candidates(done, None)[0]}
    sources = {item["pid"]: item for item in common.passages()}
    records = {}
    for index, qid in enumerate(chosen):
        candidate = candidates[qid]
        result = wiki_r28.retrieve_symmetric({"question": candidate["question"], "options": candidate["options"]})
        text = wiki_r28.render(result["passages"])
        lower = text.lower()
        key_text = candidate["options"]["ABCD".index(candidate["key"])].lower()
        shared_text = candidate["options"]["ABCD".index(items[qid]["shared"])].lower()
        source_title = sources[qid]["title"]
        records[qid] = {"titles": result["titles"], "text": text, "words": len(text.split()), "source_title": source_title, "source_title_retrieved": source_title in result["titles"], "key_text_in_retrieved": key_text in lower, "shared_text_in_retrieved": shared_text in lower}
        if index % 20 == 0:
            print(index, qid, records[qid]["source_title_retrieved"], records[qid]["key_text_in_retrieved"], flush=True)
    blob = json.dumps({"retrieval_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "wiki_module_sha256": hashlib.sha256((HERE / "wiki_r28.py").read_bytes()).hexdigest(), "protocol_sha256": hashlib.sha256((HERE / "protocol.md").read_bytes()).hexdigest(), "sample": chosen, "records": records}, indent=1, ensure_ascii=False) + "\n"
    with out.open("x", encoding="utf-8") as stream:
        stream.write(blob)
    summary = {"items": len(records), "empty": sum(1 for r in records.values() if not r["text"]), "source_title_retrieved": sum(r["source_title_retrieved"] for r in records.values()), "key_text_in_retrieved": sum(r["key_text_in_retrieved"] for r in records.values()), "shared_text_in_retrieved": sum(r["shared_text_in_retrieved"] for r in records.values())}
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
