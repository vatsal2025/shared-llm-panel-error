import json
import unittest

from analyze import adjust_holm, audit_response, five_vote_bounds, operational, paired


def record(votes):
    return {"operational": operational(votes), "five_vote_bounds": five_vote_bounds(votes)}


class AnalysisTests(unittest.TestCase):
    def test_four_vote_operational_tie_and_five_vote_sensitivity_differ(self):
        votes = ["CORRECT", "CORRECT", "INCORRECT", "INCORRECT", None]
        self.assertEqual(operational(votes), 0)
        self.assertEqual(five_vote_bounds(votes), (0, 1))
        result = paired({"q": record(votes)}, {"q": record(votes)}, ["q"])
        self.assertEqual(result["full_cohort_missing_panel_bounds"], [0, 0])
        self.assertEqual(result["all_five_votes_completion_sensitivity"], [-1, 1])

    def test_missing_panel_is_not_a_rejection(self):
        missing = {"q": record([None] * 5)}
        accepted = {"q": record(["CORRECT"] * 5)}
        result = paired(missing, accepted, ["q"])
        self.assertEqual(result["paired_n"], 0)
        self.assertIsNone(result["difference"])
        self.assertEqual(result["full_cohort_missing_panel_bounds"], [-1, 0])

    def test_exact_paired_cells_and_interval(self):
        ids = [str(i) for i in range(4)]
        left = {qid: record(["CORRECT"] * 5) for qid in ids}
        right = {qid: record(["INCORRECT"] * 5) for qid in ids}
        result = paired(left, right, ids)
        self.assertEqual(result["cells"], {"both": 0, "left_only": 4, "right_only": 0, "neither": 0})
        self.assertAlmostEqual(result["mcnemar_two_sided_p"], 0.125)
        self.assertEqual(result["paired_bootstrap_ci"], [1, 1])

    def test_empty_audit_subset_stays_undefined(self):
        result = paired({}, {}, [])
        self.assertIsNone(result["difference"])
        self.assertIsNone(result["paired_bootstrap_ci"])
        self.assertIsNone(result["full_cohort_missing_panel_bounds"])

    def test_holm_preserves_original_contrast_order(self):
        self.assertEqual(adjust_holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
        self.assertEqual(adjust_holm([0.01, None, 0.02]), [0.03, None, 0.04])

    def test_quote_presence_does_not_silently_repair_fabrication(self):
        packet = {"packet_id": "p", "passage": "The event occurred in 2006."}
        value = {"packet_id": "p", "ambiguous": False, "ambiguity_reasons": [], "options": {letter: {"label": "undetermined", "quotes": [], "rationale": "Not stated"} for letter in "ABCD"}}
        value["options"]["A"] = {"label": "entailed", "quotes": ["The event occurred in 2005."], "rationale": "Claimed support"}
        result = audit_response(json.dumps(value), packet)
        self.assertTrue(result["parsed"])
        self.assertFalse(result["valid_quotes"]["A"])
        value["packet_id"] = "wrong"
        self.assertFalse(audit_response(json.dumps(value), packet)["parsed"])


if __name__ == "__main__":
    unittest.main()
