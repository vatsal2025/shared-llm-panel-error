import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from scoring import Canon, correct, extract, permutation, render

MC = {"qid": "q1", "fmt": "mc", "gt": "C", "options": ["w", "x", "y", "z"], "meta": {}, "question": "Q"}
NUM = {"qid": "q2", "fmt": "num", "gt": "1,200", "options": None, "meta": {}, "question": "Q"}
MATH = {"qid": "q3", "fmt": "math", "gt": "\\frac{1}{2}", "options": None, "meta": {}, "question": "Q"}
LAB = {"qid": "q4", "fmt": "label", "gt": "contradiction", "options": None, "meta": {"labels": ["entailment", "neutral", "contradiction"]}, "question": "Q"}
LST = {"qid": "q5", "fmt": "list", "gt": "no, yes, yes", "options": None, "meta": {}, "question": "Q"}
LET = {"qid": "q6", "fmt": "letter", "gt": "B", "options": None, "meta": {}, "question": "Q"}


def run():
    cases = [
        (MC, "blah\nAnswer: C", None, True),
        (MC, "blah\n**Answer:** (C)", None, True),
        (MC, "reason A is wrong\nAnswer: B", None, False),
        (NUM, "so total is\nAnswer: $1200", None, True),
        (NUM, "Answer: 1200.0 dollars", None, True),
        (MATH, "\\boxed{0.5}", None, True),
        (MATH, "Answer: $\\dfrac{1}{2}$", None, True),
        (MATH, "Answer: $\\frac{2}{3}$", None, False),
        (LAB, "Answer: Contradiction.", None, True),
        (LAB, "Answer: neutral", None, False),
        (LST, "**no, yes, yes**", None, True),
        (LST, "Answer: No, Yes, Yes", None, True),
        (LET, "so BBBBB", None, True),
    ]
    ok = 0
    for it, txt, perm, exp in cases:
        got = correct(it, extract(it, txt, perm))
        ok += got == exp
        if got != exp:
            print("FAIL", it["fmt"], repr(txt), extract(it, txt, perm), exp)
    p = permutation(MC, "s1")
    shown = render(MC, p)
    letter_of_gt = "ABCD"[p.index(2)]
    got = extract(MC, f"Answer: {letter_of_gt}", p)
    ok += got == "C"
    if got != "C":
        print("FAIL permutation", p, got, shown)
    c = Canon()
    k1 = c.key(MATH, extract(MATH, "Answer: $0.5$"))
    k2 = c.key(MATH, extract(MATH, "Answer: $\\frac{1}{2}$"))
    ok += k1 == k2
    if k1 != k2:
        print("FAIL canon", k1, k2)
    total = len(cases) + 2
    print(f"{ok}/{total} pass")
    return ok == total


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
