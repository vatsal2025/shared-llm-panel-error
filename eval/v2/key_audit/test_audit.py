import contextlib
import gzip
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import combine
import s3_evidence
from combine import acceptance, classify, estimate
from common import blind_text, label_to_letter, shuffled
from s2_oracle import map_result
from s3_evidence import allowed, verify
from safe_oracle import run


def source(family, verdict, counted=True):
    return {"family": family, "verdict": verdict, "counted": counted}


class AuditTests(unittest.TestCase):
    def test_rule_does_not_inflate_same_family_or_passive_sources(self):
        label, subtag, families = classify([source("Google", "key"), source("Google", "key"), source("external", "key", False)])
        self.assertEqual((label, subtag), ("unresolved", "weak_key"))
        self.assertEqual(families["key"], ["Google"])

    def test_rule_precedence_and_conflicting_same_family(self):
        self.assertEqual(classify([source("xAI", "key"), source("Google", "key")])[0], "key_supported")
        self.assertEqual(classify([source("xAI", "camo"), source("external", "camo")])[0], "camo_supported")
        self.assertEqual(classify([source("xAI", "key"), source("xAI", "camo")])[0], "contested")
        self.assertEqual(classify([source("xAI", "other"), source("Google", "other")])[0], "contested")
        self.assertEqual(classify([source("xAI", "other")])[0], "unresolved")

    def test_quote_verification_only_registered_normalization(self):
        pages = {"S1": ("https://en.wikipedia.org/wiki/Example", "The author’s exact statement has eight words here. [12] Extra facts.")}
        self.assertTrue(verify("the author's exact statement has eight words here.", "S1", pages)[0])
        self.assertFalse(verify("The authors exact statement has eight words here.", "S1", pages)[0])
        self.assertFalse(verify("The author’s exact statement has eight words here. Extra facts.", "S1", pages)[0])
        self.assertFalse(verify("The author’s exact statement has eight words here.", "S2", pages)[0])

    def test_evidence_summary_and_combination_enforce_identical_provenance(self):
        row = {"qid": "summary_test", "question": "Which option does this passage establish?", "options": ["alpha", "beta", "gamma", "delta"], "key": "A", "camo": "B"}
        quote = "This reference explicitly says alpha is the correct answer here."
        url = "https://en.wikipedia.org/wiki/Example"
        pack = {"pages": [url], "chunks": [{"sid": "S1", "url": url, "text": quote}], "source_page_sha256": {url: combine.digest(quote)}}
        evidence = f"[S1] ({url})\n{quote}"
        adj_prompt = s3_evidence.APROMPT.format(q=blind_text(row, shuffled(row)), ev=evidence)
        cross_prompt = s3_evidence.XPROMPT.format(p=quote, q=blind_text(row, shuffled(row, "xc")))
        adj_key = "adj|summary_test|grok-4"
        cross_key = "xc|summary_test|grok-4|gemini-3.8-flash"
        cases = [
            ("valid", "grok-4", "gemini-3.8-flash", None, True),
            ("missing_source_prompt", "grok-4", "gemini-3.8-flash", "source", False),
            ("missing_checker_prompt", "grok-4", "gemini-3.8-flash", "checker", False),
            ("same_actual_family", "grok-4", "grok-4", None, False),
            ("wrong_source_family", "gemini-3.5-flash", "gemini-3.8-flash", None, False),
            ("valid_checker_fallback", "grok-4", "gemma-4-31b-it", None, True),
        ]
        with tempfile.TemporaryDirectory(prefix="key-audit-summary-") as directory:
            data = Path(directory)
            (data / "packs").mkdir()
            (data / "pages").mkdir()
            (data / "packs" / "summary_test.json").write_text(json.dumps(pack), encoding="utf-8")
            ac = SimpleNamespace(path=data / "evid_adj.jsonl")
            xc = SimpleNamespace(path=data / "evid_xc.jsonl")
            with patch.object(combine, "KD", data), patch.object(s3_evidence, "KD", data), patch.object(s3_evidence, "PAGES", data / "pages"):
                with gzip.open(s3_evidence.pfile(url), "wt", encoding="utf-8") as stream:
                    stream.write(quote)
                for name, actual_source, actual_checker, missing, counted in cases:
                    with self.subTest(case=name):
                        adj = {"key": adj_key, "ok": True, "model_requested": actual_source, "prompt": adj_prompt, "prompt_sha256": combine.digest(adj_prompt), "text": json.dumps({"choice": shuffled(row).index(0) + 1, "source": "S1", "quote": quote})}
                        check = {"key": cross_key, "ok": True, "model_requested": actual_checker, "prompt": cross_prompt, "prompt_sha256": combine.digest(cross_prompt), "text": json.dumps({"choice": shuffled(row, "xc").index(0) + 1})}
                        if missing:
                            record = adj if missing == "source" else check
                            record.pop("prompt")
                            record.pop("prompt_sha256")
                        ac.path.write_text(json.dumps(adj) + "\n", encoding="utf-8")
                        xc.path.write_text(json.dumps(check) + "\n", encoding="utf-8")
                        canonical = combine.evidence_source(row, "grok-4", combine.successful_cache(ac.path), combine.successful_cache(xc.path), combine.latest_cache(ac.path))
                        with contextlib.redirect_stdout(io.StringIO()):
                            summary = s3_evidence.summarize([row], None, ac, xc)
                        self.assertEqual(summary["summary_test|grok-4"], canonical)
                        self.assertEqual(canonical["counted"], counted)
                        self.assertEqual(json.loads((data / "evidence.json").read_text(encoding="utf-8")), summary)

    def test_oracle_rejects_unsafe_or_noncomputational_programs(self):
        self.assertEqual(run("print(7)"), (None, "no_computation"))
        self.assertEqual(run("if __name__ == '__main__':\n    print(7)"), (None, "no_computation"))
        self.assertEqual(run("a=True\nb=False\nprint(f'{a}, {b}')"), (None, "no_computation"))
        for code in ("import os\nprint(os.getcwd())", "print(open('file').read())", "print((1).__class__)", "while True:\n    pass", "print(2 ** 100000000)"):
            self.assertIsNone(run(code)[0])
        self.assertAlmostEqual(float(run("shift=7.16-1656/400\nprint(shift)")[0]), 3.02)
        self.assertEqual(run("shift=7.16-1656/400\nprint(f'{shift:.2f}')")[0], "3.02")

    def test_numeric_oracle_requires_unique_option_within_tolerance(self):
        row = {"options": ["3.02 ppm", "5.03 ppm", "10.56 ppm", "11.30 ppm"]}
        self.assertEqual(map_result(row, "3.0200000000000005")[0], "A")
        self.assertIsNone(map_result({"options": ["3.00", "3.01", "10", "20"]}, "3.005")[0])
        self.assertIsNone(map_result({"options": ["3.00", "3.01", "10", "20"]}, "3.00")[0])
        self.assertIsNone(map_result({"options": ["3.00", "3.00", "10", "20"]}, "3.00")[0])

    def test_numeric_oracle_rejects_partial_numbers_and_nonfinite_values(self):
        cases = [
            (["1/4", "2/3", "3/4", "4/5"], "3/5"),
            (["2", "3", "4", "5"], "3/5"),
            (["1, 4", "2, 5", "3, 6", "4, 7"], "3, 9"),
            (["3/4", "10", "20", "30"], "3"),
            (["1", "2", "3", "4"], "1e309"),
        ]
        for options, result in cases:
            with self.subTest(options=options, result=result):
                self.assertIsNone(map_result({"options": options}, result)[0])
        row = {"options": ["300 ppm", "500 ppm", "700 ppm", "900 ppm"]}
        for result in ("300", "3e2", "3 × 10^2"):
            self.assertEqual(map_result(row, result)[0], "A")
        self.assertEqual(map_result({"options": ["H2O", "CO2", "O2", "N2"]}, "H2O")[0], "A")

    def test_oracle_requires_the_final_output_to_depend_on_computation(self):
        programs = [
            "ignored=1+1\nprint(7)",
            "ignored=1+1\na=True\nb=False\nprint(f'{a}, {b}')",
            "print(1+1)\nprint(7)",
            "def answer():\n    ignored=1+1\n    return 7\nprint(answer())",
            "values=[1+1, 7]\nprint(values[1])",
            "values=[1+1, 7]\nprint(tuple(values)[1])",
            "for ignored in range(1):\n    print(7)",
        ]
        for program in programs:
            with self.subTest(program=program):
                self.assertEqual(run(program), (None, "no_computation"))

    def test_oracle_preserves_computed_false_results_and_control_dependencies(self):
        self.assertEqual(run("print(2 < 1)"), ("False", ""))
        self.assertEqual(run("print(1 < 2)"), ("True", ""))
        self.assertEqual(run("a=2<1\nb=3>1\nprint(f'{a}, {b}')"), ("False, True", ""))
        self.assertEqual(run("if 2<1:\n    answer='yes'\nelse:\n    answer='no'\nprint(answer)"), ("no", ""))
        self.assertEqual(run("def answer(x):\n    return x+2\nprint(answer(3))"), ("5", ""))
        self.assertEqual(run("values=list(enumerate([7, 8]))\nprint(len(values))"), ("2", ""))

    def test_domain_and_scheme_allowlist(self):
        self.assertTrue(allowed("https://en.wikipedia.org/wiki/Test"))
        self.assertFalse(allowed("https://wikipedia.org.example.com/Test"))
        self.assertFalse(allowed("file:///etc/passwd"))
        self.assertFalse(allowed("https://user:password@en.wikipedia.org/wiki/Test"))

    def test_neutral_option_labels_reject_booleans_and_fractions(self):
        self.assertIsNone(label_to_letter([2, 0, 3, 1], True))
        self.assertIsNone(label_to_letter([2, 0, 3, 1], 1.5))
        self.assertEqual(label_to_letter([2, 0, 3, 1], "2"), "A")

    def test_panel_denominator_and_threshold(self):
        row = {"qid": "test"}
        verdicts = {"test|camo|gpt-5-4": "CORRECT", "test|camo|gpt-5-4-mini": "CORRECT", "test|camo|deepseek-v3-2": "CORRECT"}
        self.assertIsNone(acceptance(row, "camo", verdicts)["accepted"])
        verdicts["test|camo|kimi-k2-6"] = "INCORRECT"
        self.assertEqual(acceptance(row, "camo", verdicts)["accepted"], 1)
        self.assertIsNone(estimate([], "camo")["rate"])


if __name__ == "__main__":
    unittest.main()
