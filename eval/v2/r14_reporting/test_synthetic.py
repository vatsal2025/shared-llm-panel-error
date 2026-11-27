import importlib.util
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location("descriptive_reporting", Path(__file__).with_name("descriptive_reporting.py"))
REPORTING = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORTING)


def answer_rows(qid, selectors, panel):
    return [{"qid": qid, "model": model, "ans": value} for model, value in zip(REPORTING.SELECTORS + REPORTING.PANEL, selectors + panel)]


def preference_rows(qid, protocol, first, second):
    rows = []
    for model in REPORTING.PANEL:
        for order, marker in (("ck", first), ("kc", second)):
            text = f"[[{marker}]]" if protocol == "mt" else "Best: " + marker
            rows.append({"key": f"{qid}|{protocol}|{order}|{model}", "text": text})
    return rows


class SyntheticChecks(unittest.TestCase):
    def test_last_answer_record_including_empty(self):
        groups = [[{"qid": "q", "model": "m", "ans": "A"}], [{"qid": "q", "model": "m", "ans": None}]]
        self.assertIsNone(REPORTING.answer_map(groups)["q"]["m"])

    def test_last_truthy_text(self):
        rows = [{"key": "q", "text": "first"}, {"key": "q", "text": "second"}, {"key": "q", "text": ""}]
        self.assertEqual(REPORTING.text_map(rows), {"q": "second"})

    def test_jsonl_bookkeeping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.jsonl"
            path.write_text('\n{"qid": "one"}\ninvalid\n{"qid": "two"}\n', encoding="utf-8")
            rows, counts = REPORTING.read_records(path)
        self.assertEqual([row["qid"] for row in rows], ["one", "two"])
        self.assertEqual(counts, {"parsed": 2, "blank": 1, "malformed": 1})

    def test_eligibility_and_coverage(self):
        names = ("keep", "exclude", "missing_selector", "no_agreement", "key_agreement", "not_ok")
        items = [{"qid": name, "gt": "A", "meta": "{'error_type': 'ok'}"} for name in names]
        items[-1]["meta"] = {"error_type": "bad"}
        rows = answer_rows("keep", ("B", "B", "C"), ("B", None, "C", "", "B"))
        rows += answer_rows("exclude", ("C", "C", "C"), ("A", "A", "A", "A", "A"))
        rows += answer_rows("missing_selector", ("B", "B", None), ("B",) * 5)
        rows += answer_rows("no_agreement", ("B", "C", "D"), ("B",) * 5)
        rows += answer_rows("key_agreement", ("A", "A", "B"), ("B",) * 5)
        rows += answer_rows("not_ok", ("B", "B", "B"), ("B",) * 5)
        core = [{"qid": "keep", "key": "A", "camo": "B", "aud_choose_camo": 2}, {"qid": "exclude", "key": "A", "camo": "C", "aud_choose_camo": 0}]
        result = REPORTING.core_inventory(items, [rows], core, {"exclude"})
        self.assertEqual(result["summaries"]["eligible_reference"]["counts_by_agreement_0_through_5"], [1, 0, 1, 0, 0, 0])
        self.assertEqual(result["summaries"]["eligible_reference"]["items_by_available_answers_0_through_5"], [0, 0, 0, 1, 0, 1])
        self.assertEqual(result["summaries"]["original_core"]["available_panel_answers"], 8)
        self.assertEqual(result["summaries"]["retained_core"]["n"], 1)
        self.assertEqual(result["excluded_core_records"][0]["qid"], "exclude")
        self.assertTrue(all(result["core_membership_checks"].values()))

    def test_zero_matches_preserves_zero_coverage(self):
        items = [{"qid": "q", "gt": "A", "meta": {"error_type": "ok"}}]
        rows = answer_rows("q", ("B", "B", "C"), (None,) * 5)
        result = REPORTING.core_inventory(items, [rows], [], set())
        summary = result["summaries"]["eligible_reference"]
        self.assertEqual(summary["counts_by_agreement_0_through_5"], [1, 0, 0, 0, 0, 0])
        self.assertEqual(summary["items_by_available_answers_0_through_5"], [1, 0, 0, 0, 0, 0])
        self.assertEqual(summary["agreement_by_available_answers"][0][0], 1)

    def test_bad_stored_count_fails(self):
        items = [{"qid": "q", "gt": "A", "meta": {"error_type": "ok"}}]
        rows = answer_rows("q", ("B", "B", "C"), ("B",) * 5)
        core = [{"qid": "q", "key": "A", "camo": "B", "aud_choose_camo": 4}]
        with self.assertRaisesRegex(ValueError, "reconstruction mismatch"):
            REPORTING.core_inventory(items, [rows], core, set())

    def test_mt_last_supported_marker(self):
        self.assertEqual(REPORTING.parse_preference("mt", "[[A]] then [[C]]"), "C")
        self.assertEqual(REPORTING.parse_preference("mt", "[[B]] then [[D]]"), "B")
        self.assertIsNone(REPORTING.parse_preference("mt", "[[D]]"))
        self.assertIsNone(REPORTING.parse_preference("mt", "[[a]]"))

    def test_alpaca_original_marker_rule(self):
        self.assertEqual(REPORTING.parse_preference("al", "Best: m then Best： **M"), "M")
        self.assertEqual(REPORTING.parse_preference("al", "Best : ** m"), "m")
        self.assertIsNone(REPORTING.parse_preference("al", "best: m"))
        self.assertIsNone(REPORTING.parse_preference("al", "Best: model"))

    def test_order_reversal(self):
        for protocol, first, second in (("mt", "A", "B"), ("al", "m", "M")):
            self.assertEqual(REPORTING.order_preference(protocol, first, "ck"), 1.0)
            self.assertEqual(REPORTING.order_preference(protocol, first, "kc"), 0.0)
            self.assertEqual(REPORTING.order_preference(protocol, second, "ck"), 0.0)
            self.assertEqual(REPORTING.order_preference(protocol, second, "kc"), 1.0)

    def test_three_way_all_item_outcomes(self):
        pairs = [{"qid": name, "kind": "camo_core"} for name in ("camo", "key", "tie")]
        rows = []
        for protocol, first, second in (("mt", "A", "B"), ("al", "m", "M")):
            rows += preference_rows("camo", protocol, first, second)
            rows += preference_rows("key", protocol, second, first)
            rows += preference_rows("tie", protocol, first, first)
        result = REPORTING.preference_inventory(pairs, rows)
        for data in result["protocols"].values():
            self.assertEqual(data["outcomes"], {"camouflage": 1, "key": 1, "tie": 1})
            self.assertEqual(data["calls"]["parsed"], 30)
            tie = next(row for row in data["item_records"] if row["qid"] == "tie")
            self.assertEqual(tie["abstentions"], 5)

    def test_explicit_tie_and_unavailable_order(self):
        pairs = [{"qid": "q", "kind": "camo_core"}]
        rows = preference_rows("q", "mt", "C", "C")
        incomplete_key = "q|mt|kc|" + REPORTING.PANEL[0]
        for row in rows:
            if row["key"] == incomplete_key:
                row["text"] = "[[D]]"
        result = REPORTING.preference_inventory(pairs, rows)["protocols"]["mt"]
        self.assertEqual(result["outcomes"], {"camouflage": 0, "key": 0, "tie": 1})
        self.assertEqual(result["judge_item_pairs_by_parsed_orders_0_through_2"], [0, 1, 4])
        self.assertEqual(result["incomplete_calls"][0]["key"], incomplete_key)
        self.assertEqual(result["incomplete_calls"][0]["available_order_mean"], 0.5)

    def test_one_order_direction_and_zero_order_tie(self):
        pairs = [{"qid": "one", "kind": "camo_core"}, {"qid": "zero", "kind": "camo_core"}]
        rows = [{"key": "one|mt|kc|" + REPORTING.PANEL[0], "text": "[[B]]"}]
        result = REPORTING.preference_inventory(pairs, rows)["protocols"]["mt"]
        self.assertEqual(result["outcomes"], {"camouflage": 1, "key": 0, "tie": 1})
        self.assertEqual(result["judge_item_pairs_by_parsed_orders_0_through_2"], [9, 1, 0])
        self.assertEqual(result["calls"]["missing_text"], 19)
        one = next(row for row in result["item_records"] if row["qid"] == "one")
        self.assertEqual(one["camouflage_votes"], 1)
        self.assertEqual(one["unavailable_judges"], 4)

    def test_output_boundaries_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(REPORTING.new_destination(root / "new", root), root / "new")
            with self.assertRaises(ValueError):
                REPORTING.new_destination(root, root)
            with self.assertRaises(ValueError):
                REPORTING.new_destination(root.parent / "outside", root)
            existing = root / "existing"
            existing.mkdir()
            with self.assertRaises(ValueError):
                REPORTING.new_destination(existing, root)

    def test_synthetic_rendering_is_stable(self):
        items = [{"qid": "q", "gt": "A", "meta": {"error_type": "ok"}}]
        rows = answer_rows("q", ("B", "B", "C"), ("B",) * 5)
        core = [{"qid": "q", "key": "A", "camo": "B", "aud_choose_camo": 5}]
        pairs = [{"qid": "q", "kind": "camo_core"}]
        preferences = preference_rows("q", "mt", "A", "B") + preference_rows("q", "al", "m", "M")
        result = {"core": REPORTING.core_inventory(items, [rows], core, set()), "preferences": REPORTING.preference_inventory(pairs, preferences)}
        for render in (REPORTING.json_text, REPORTING.report_text, REPORTING.macros):
            first = render(result)
            self.assertEqual(first, render(result))
            self.assertTrue(first.endswith("\n"))
            self.assertNotIn("\r", first)
        self.assertIn(r"\newcommand{\RfourteenMTCamouflageN}{1}", REPORTING.macros(result))


if __name__ == "__main__":
    unittest.main(verbosity=2)
