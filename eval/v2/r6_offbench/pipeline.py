from __future__ import annotations

import random
from collections import Counter

from common import norm, toks


def lcs(a, b):
    if not a or not b:
        return 0
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def rouge_l(a, b):
    length = lcs(a, b)
    return 0.0 if not length else 2 * length / (len(a) + len(b))


def stage_flags(cands, stream, dec, V, majority):
    arrivals = list(stream)
    random.Random(5).shuffle(arrivals)
    seen_exact, kept_q = set(), []
    flags = {}
    for kind, qid, letter, wrong in arrivals:
        if letter not in ("A", "B", "C", "D"):
            raise ValueError(f"Invalid submitted option for {kind}|{qid}: {letter!r}")
        if (kind, qid) in flags:
            raise ValueError(f"Duplicate stream item: {kind}|{qid}")
        candidate = cands[qid]
        stages = {"exact": True, "near": True, "decon": True, "panel": None}
        answer = candidate["options"]["ABCD".index(letter)]
        exact = (norm(candidate["question"]).lower(), norm(answer).lower())
        if exact in seen_exact:
            stages["exact"] = False
        else:
            seen_exact.add(exact)
            tokens = toks(candidate["question"])
            counts = Counter(tokens)
            duplicate = False
            for prior, prior_counts in kept_q:
                overlap = sum(min(count, prior_counts.get(token, 0)) for token, count in counts.items())
                total = len(tokens) + len(prior)
                if not total or 2 * overlap / total < 0.7:
                    continue
                if rouge_l(tokens, prior) >= 0.7:
                    duplicate = True
                    break
            if duplicate:
                stages["near"] = False
            else:
                kept_q.append((tokens, counts))
                result = dec.get(qid)
                if not result or not result["pass"]:
                    stages["decon"] = False
                else:
                    stages["panel"] = majority(V, qid, letter)
        flags[(kind, qid)] = (stages, wrong, letter)
    return flags


def selfcheck():
    assert lcs(["a", "b", "c"], ["c", "b", "a"]) == 1
    assert rouge_l(["a", "b", "c", "d"], ["a", "c", "d", "e"]) == 0.75
    assert rouge_l([], []) == 0.0
    options = ["one", "two", "three", "four"]
    same = {qid: {"question": "alpha beta gamma delta", "options": options} for qid in ("first", "second")}
    calls = []

    def majority(verdicts, qid, letter):
        calls.append((qid, letter))
        return verdicts.get((qid, letter))

    stream = [("h", "first", "A", False), ("a", "second", "B", True)]
    flags = stage_flags(same, stream, {"first": {"pass": False}, "second": {"pass": True}}, {}, majority)
    assert not flags[("h", "first")][0]["decon"]
    assert not flags[("a", "second")][0]["near"]
    assert calls == []
    assert stream == [("h", "first", "A", False), ("a", "second", "B", True)]
    exact = stage_flags(same, [("h", "first", "A", False), ("a", "second", "A", True)], {}, {}, majority)
    assert sum(not value[0]["exact"] for value in exact.values()) == 1
    candidates = {
        "missing": {"question": "alpha beta gamma delta", "options": options},
        "reject": {"question": "red green blue orange", "options": options},
        "accept": {"question": "dog cat bird horse", "options": options},
    }
    records = [("h", qid, "A", False) for qid in candidates]
    verdicts = {("reject", "A"): 0.0, ("accept", "A"): 1.0}
    flags = stage_flags(candidates, records, {qid: {"pass": True} for qid in candidates}, verdicts, majority)
    assert flags[("h", "missing")][0]["panel"] is None
    assert flags[("h", "reject")][0]["panel"] == 0.0
    assert sum(value[0]["panel"] == 1.0 for value in flags.values()) == 1
    assert len(flags) == 3
    return True
