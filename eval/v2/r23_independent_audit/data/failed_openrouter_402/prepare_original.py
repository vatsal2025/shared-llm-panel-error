import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
READERS = ["anthropic/claude-opus-5.5", "mistralai/mistral-large-4-0"]


def digest(value):
    return hashlib.sha256(value).hexdigest()


def main():
    DATA.mkdir(exist_ok=True)
    if (DATA / "prepared_manifest.json").exists():
        raise ValueError("Prepared audit already exists")
    source = ROOT / "eval/v2/r9_evidence/data/audit_requests.json"
    original = json.loads(source.read_text(encoding="utf-8"))
    by_packet = {}
    for job in original:
        by_packet.setdefault(job["packet_id"], job)
    requests = []
    for packet_id in sorted(by_packet):
        job = by_packet[packet_id]
        for reader in READERS:
            requests.append({"key": f"audit|{packet_id}|{reader}", "packet_id": packet_id, "model": reader, "system": job["system"], "prompt": job["prompt"], "prompt_sha256": job["prompt_sha256"], "max_tokens": 8000})
    (DATA / "requests.json").write_text(json.dumps(requests, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    inputs = {name: digest((ROOT / name).read_bytes()) for name in ("eval/v2/r9_evidence/data/audit_requests.json", "eval/v2/r9_evidence/data/audit_packets.json", "eval/v2/r9_evidence/data/audit_bindings.json", "eval/v2/r9_evidence/analyze.py", "eval/v2/r6_offbench/data/H.json")}
    manifest = {"original_inputs": inputs, "requests_sha256": digest((DATA / "requests.json").read_bytes()), "protocol_sha256": digest((HERE / "protocol.md").read_bytes()), "preparation_code_sha256": digest(Path(__file__).read_bytes()), "analysis_code_sha256": digest((HERE / "analyze.py").read_bytes()), "collector_code_sha256": digest((HERE / "collect.py").read_bytes()), "packets": len(by_packet), "requests": len(requests), "outcomes_collected": False}
    with (DATA / "prepared_manifest.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"packets": len(by_packet), "requests": len(requests)}, indent=2))


if __name__ == "__main__":
    main()
