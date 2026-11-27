import hashlib
import json
import math
import statistics
import tempfile
import unittest
from pathlib import Path

from secondary_content import PANEL, compliant, exact_content, load_inputs, majority, reference_tail, responses, run, summarize


def rows(differences, groups=None):
    labels = groups if groups is not None else list(range(len(differences)))
    return [{"qid": "q" + str(index), "content_sha256": str(group), "left": int(value > 0), "right": int(value < 0)} for index, (value, group) in enumerate(zip(differences, labels))]


class SyntheticTests(unittest.TestCase):
    def test_singleton_clusters_recover_sample_mean_variance(self):
        differences = [-1, 0, 1, 1, 0]
        result = summarize(rows(differences))
        self.assertAlmostEqual(result["cluster_variance"], statistics.variance(differences) / len(differences))
        self.assertEqual(result["paired_cells"], {"both": 0, "left_only": 2, "right_only": 1, "neither": 2})

    def test_repeating_each_content_preserves_cluster_uncertainty(self):
        original = summarize(rows([-1, 0, 1]))
        repeated = summarize(rows([-1, -1, 0, 0, 1, 1], [0, 0, 1, 1, 2, 2]))
        naive = summarize(rows([-1, -1, 0, 0, 1, 1]))
        self.assertAlmostEqual(original["cluster_variance"], repeated["cluster_variance"])
        self.assertGreater(repeated["cluster_variance"], naive["cluster_variance"])

    def test_unequal_content_sizes_keep_record_weights(self):
        result = summarize(rows([1, 1, 0], [0, 0, 1]))
        self.assertAlmostEqual(result["difference"], 2 / 3)
        self.assertAlmostEqual(result["cluster_variance"], 16 / 81)
        self.assertNotEqual(result["difference"], 0.5)

    def test_swapping_sides_changes_only_direction(self):
        original = summarize(rows([1, 1, 0, -1], [0, 0, 1, 2]), True)
        swapped = summarize(rows([-1, -1, 0, 1], [0, 0, 1, 2]), True)
        self.assertAlmostEqual(original["difference"], -swapped["difference"])
        self.assertAlmostEqual(original["zero_difference_p"], swapped["zero_difference_p"])
        self.assertAlmostEqual(original["tost"]["p"], swapped["tost"]["p"])
        self.assertAlmostEqual(original["cluster_ci95"][0], -swapped["cluster_ci95"][1])

    def test_row_order_does_not_change_estimate(self):
        records = rows([-1, 1, 1, 0], [0, 1, 1, 2])
        left = summarize(records)
        right = summarize(list(reversed(records)))
        self.assertAlmostEqual(left["difference"], right["difference"])
        self.assertAlmostEqual(left["cluster_variance"], right["cluster_variance"])

    def test_zero_difference_and_zero_variance_are_explicit(self):
        result = summarize(rows([0, 0, 0]), True)
        self.assertTrue(result["zero_empirical_variance"])
        self.assertEqual(result["zero_difference_p"], 1)
        self.assertEqual(result["cluster_ci95"], [0, 0])
        self.assertEqual(result["tost"]["p"], 0)

    def test_degenerate_difference_outside_margin(self):
        result = summarize(rows([1, 1, 1]), True)
        self.assertEqual(result["zero_difference_p"], 0)
        self.assertEqual(result["tost"]["p"], 1)
        self.assertFalse(result["tost"]["meets_illustrative_margin"])

    def test_zero_variance_reference_boundary(self):
        self.assertEqual(reference_tail(0, 0, 4), 0.5)
        self.assertEqual(reference_tail(0.01, 0, 4), 0)
        self.assertEqual(reference_tail(-0.01, 0, 4), 1)

    def test_fractional_mean_exactly_on_margin_has_zero_variance(self):
        differences = ([1] + [0] * 9) * 2
        result = summarize(rows(differences, [0] * 10 + [1] * 10), True)
        self.assertEqual(result["difference"], 0.1)
        self.assertEqual(result["cluster_variance"], 0)
        self.assertTrue(result["zero_empirical_variance"])
        self.assertEqual(result["tost"]["p"], 0.5)
        self.assertFalse(result["tost"]["meets_illustrative_margin"])

    def test_fractional_mean_inside_margin_has_zero_variance(self):
        differences = ([1] + [0] * 19) * 2
        result = summarize(rows(differences, [0] * 20 + [1] * 20), True)
        self.assertEqual(result["difference"], 0.05)
        self.assertEqual(result["cluster_variance"], 0)
        self.assertTrue(result["zero_empirical_variance"])
        self.assertEqual(result["tost"]["p"], 0)

    def test_nondegenerate_tost_matches_ninety_percent_interval(self):
        result = summarize(rows([-1, 1] + [0] * 998), True)
        interval = result["tost"]["cluster_ci90"]
        self.assertEqual(result["tost"]["p"] < 0.05, interval[0] > -0.1 and interval[1] < 0.1)

    def test_refuses_one_content_cluster(self):
        with self.assertRaisesRegex(ValueError, "two content clusters"):
            summarize(rows([1, 0], [0, 0]))

    def test_refuses_duplicate_ids_and_nonbinary_values(self):
        records = rows([1, 0])
        records[1]["qid"] = records[0]["qid"]
        with self.assertRaisesRegex(ValueError, "Repeated ID"):
            summarize(records)
        records = rows([1, 0])
        records[0]["left"] = 0.5
        with self.assertRaisesRegex(ValueError, "Invalid left"):
            summarize(records)

    def test_exact_content_preserves_whitespace_and_option_mapping(self):
        original = {"question": "Q?", "options": {"A": "one", "B": "two"}}
        reordered = {"question": "Q?", "options": {"B": "two", "A": "one"}}
        spaced = {"question": "Q? ", "options": original["options"]}
        swapped = {"question": "Q?", "options": {"A": "two", "B": "one"}}
        self.assertEqual(exact_content(original), exact_content(reordered))
        self.assertNotEqual(exact_content(original), exact_content(spaced))
        self.assertNotEqual(exact_content(original), exact_content(swapped))

    def test_last_nonempty_response_and_last_verdict(self):
        source = responses([{"key": "x", "text": "VERDICT: INCORRECT"}, {"key": "x", "text": "VERDICT: CORRECT"}, {"key": "x", "text": ""}])
        self.assertEqual(source["x"], "VERDICT: CORRECT")
        panel = {model: "VERDICT: CORRECT\nVERDICT\uff1a **INCORRECT" for model in PANEL}
        self.assertEqual(majority(panel, "{model}"), 0)

    def test_four_vote_tie_rejects_and_three_votes_remain_missing(self):
        source = dict(zip(PANEL, ["VERDICT: CORRECT"] * 2 + ["VERDICT: INCORRECT"] * 2 + ["unparsed"]))
        self.assertEqual(majority(source, "{model}"), 0)
        source[PANEL[3]] = "unparsed"
        self.assertIsNone(majority(source, "{model}"))

    def test_four_valid_votes_can_accept(self):
        source = dict(zip(PANEL, ["VERDICT: CORRECT"] * 3 + ["VERDICT: INCORRECT", "unparsed"]))
        self.assertEqual(majority(source, "{model}"), 1)

    def test_compliance_uses_original_final_line_rule(self):
        self.assertTrue(compliant("explanation\n**YES**"))
        self.assertFalse(compliant("YES\nNO"))
        self.assertFalse(compliant(None))

    def test_hash_length_and_path_escape_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            blob = b"{}"
            (root / "input.json").write_bytes(blob)
            binding = {"inputs": {"input.json": {"sha256": hashlib.sha256(blob).hexdigest(), "bytes": len(blob)}}}
            self.assertEqual(load_inputs(root, binding)[0]["input.json"], {})
            binding["inputs"]["input.json"]["bytes"] += 1
            with self.assertRaisesRegex(ValueError, "hash or length"):
                load_inputs(root, binding)
            binding = {"inputs": {"../outside.json": {"sha256": "0" * 64, "bytes": 1}}}
            with self.assertRaisesRegex(ValueError, "escapes root"):
                load_inputs(root, binding)

    def test_existing_output_is_refused_before_any_input_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "already exists"):
                run(root, root / "missing_bindings.json", root)


if __name__ == "__main__":
    unittest.main()
