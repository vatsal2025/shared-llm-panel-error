import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ORIGINAL = ROOT / "eval/v2/r6_offbench"
sys.path.insert(0, str(ROOT / "eval/ftx"))
sys.path.insert(0, str(ORIGINAL))
import common


def main():
    done = {row["key"]: row["text"] for row in common.jl(ORIGINAL / "data/raw.jsonl") if row.get("text")}
    candidates, _ = common.candidates(done, None)
    harvest = {item["qid"] for item in json.loads((ORIGINAL / "data/H.json").read_text(encoding="utf-8"))}
    complete = []
    for candidate in candidates:
        if f"ob1|{candidate['qid']}" in done and common.g2_pass(candidate, done):
            answers = common.proxy_answers(candidate, done)
            if all(answers.values()):
                complete.append((candidate, answers))
    top = Counter()
    pairable = Counter()
    for candidate, answers in complete:
        counts = Counter(answers.values())
        wrong = [letter for letter in "ABCD" if letter != candidate["key"]]
        kmax = max(counts.get(letter, 0) for letter in wrong)
        zero = [letter for letter in wrong if counts.get(letter, 0) == 0]
        top[kmax] += 1
        if kmax >= 1 and zero:
            pairable[(kmax, candidate["qid"] in harvest)] += 1
    print("complete", len(complete))
    print("max wrong agreement", dict(sorted(top.items())))
    print("pairable (kmax, in_harvest)", dict(sorted(pairable.items())))


if __name__ == "__main__":
    main()
