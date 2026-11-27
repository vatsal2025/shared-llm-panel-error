import copy
import hashlib
import itertools
import json
import tempfile
import unittest
from pathlib import Path

from adjudication import ATTESTATIONS, blank_assessment, blank_credentials, bounded_false_acceptance, digest, freeze_pair, validate_form, write_new


def template(slot="reviewer_a"):
    passage = "Synthetic text: the fixture label is alpha. This is not a factual item."
    return {"schema": "independent-human-adjudication-form-v1", "reviewer_slot": slot, "packet_id": "SYNTHETIC-TEST-NOT-A-HUMAN-ASSESSMENT", "instructions_version": "1", "credentials": blank_credentials(), "items": [{"item_id": "Q-0123456789ab", "question": "Synthetic question?", "options": {"O1": "alpha", "O2": "beta", "O3": "gamma", "O4": "delta"}, "source": {"title": "Synthetic fixture only", "passage": passage, "passage_utf8_sha256": hashlib.sha256(passage.encode()).hexdigest(), "page_touched_metadata": None, "historical_revision_verified": False}, "assessment": blank_assessment()}]}


def completed(slot="reviewer_a"):
    form = template(slot)
    credentials = form["credentials"]
    for key in credentials:
        if key == "attestations":
            credentials[key] = {name: True for name in ATTESTATIONS}
        elif key == "signed_on":
            credentials[key] = "2026-10-19"
        else:
            credentials[key] = f"Synthetic fixture {slot}; NOT A HUMAN ASSESSMENT"
    assessment = form["items"][0]["assessment"]
    assessment.update({"completed_on": "2026-10-19", "assessor_expertise_for_item": "Synthetic fixture only", "relevant_time_or_scope": "Not a factual claim", "passage_question_disposition": "unknown", "world_question_disposition": "unknown", "question_ambiguity_or_qualification": "Synthetic unresolved example"})
    for option in assessment["options"].values():
        option.update({"passage_label": "unknown", "passage_rationale": "Synthetic unresolved reason", "world_label": "unknown", "world_rationale": "Synthetic unresolved reason"})
    return form


class ValidatorTests(unittest.TestCase):
    def test_blank_template_is_valid_preparation(self):
        self.assertFalse(validate_form(template(), template())["completed"])

    def test_blank_template_cannot_complete(self):
        with self.assertRaises(ValueError):
            validate_form(template(), template(), completed=True)

    def test_explicit_unknown_is_completed_without_truth_claim(self):
        self.assertTrue(validate_form(completed(), template(), completed=True)["completed"])

    def test_cannot_add_hidden_key_field(self):
        form = template()
        form["items"][0]["key"] = "O1"
        with self.assertRaises(ValueError):
            validate_form(form, form)

    def test_cannot_add_source_audit_metadata(self):
        form = template()
        form["items"][0]["source"]["source_audit_outcome"] = "synthetic"
        with self.assertRaises(ValueError):
            validate_form(form, form)

    def test_changed_question_rejected(self):
        form = completed()
        form["items"][0]["question"] += " changed"
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_missing_item_rejected(self):
        form = completed()
        form["items"] = []
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_duplicate_item_rejected(self):
        form = completed()
        form["items"].append(copy.deepcopy(form["items"][0]))
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_missing_option_rejected(self):
        form = completed()
        del form["items"][0]["assessment"]["options"]["O2"]
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_unsigned_form_rejected(self):
        form = completed()
        form["credentials"]["signed_name"] = ""
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_unattested_form_rejected(self):
        form = completed()
        form["credentials"]["attestations"]["no_ai_deciding_labels"] = False
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_no_automatic_truth_from_passage(self):
        form = completed()
        option = form["items"][0]["assessment"]["options"]["O1"]
        option["world_label"] = "true"
        option["passage_quotations"] = ["the fixture label is alpha"]
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_fabricated_quote_rejected(self):
        form = completed()
        option = form["items"][0]["assessment"]["options"]["O1"]
        option["passage_label"] = "supported"
        option["passage_quotations"] = ["a quotation not in the passage"]
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_decisive_passage_requires_quote(self):
        form = completed()
        form["items"][0]["assessment"]["options"]["O1"]["passage_label"] = "contradicted"
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_unknown_options_do_not_establish_unique_answer(self):
        form = completed()
        form["items"][0]["assessment"]["world_question_disposition"] = "unique"
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_bad_dates_rejected(self):
        form = completed()
        form["credentials"]["signed_on"] = "later"
        with self.assertRaises(ValueError):
            validate_form(form, template(), completed=True)

    def test_pending_labels_cannot_be_bounded_as_completed_truth(self):
        with self.assertRaises(ValueError):
            bounded_false_acceptance(["pending"], [1])

    def test_empty_labels_do_not_produce_a_score(self):
        with self.assertRaises(ValueError):
            bounded_false_acceptance([], [])

    def test_bounds_match_exhaustive_joint_truth_and_acceptance(self):
        for labels in itertools.product(["true", "false", "ambiguous", "unknown"], repeat=2):
            for outcomes in itertools.product([0, 1, None], repeat=2):
                truth_options = [[0] if label == "true" else [1] if label == "false" else [0, 1] for label in labels]
                outcome_options = [[0, 1] if value is None else [value] for value in outcomes]
                totals = [sum(truth * value for truth, value in zip(truths, values)) for truths in itertools.product(*truth_options) for values in itertools.product(*outcome_options)]
                result = bounded_false_acceptance(labels, outcomes)
                self.assertEqual(result["false_and_accepted_count_lower"], min(totals))
                self.assertEqual(result["false_and_accepted_count_upper"], max(totals))

    def test_freeze_refuses_blank_and_same_signer_and_binds_exact_bytes(self):
        scratch = Path(__file__).resolve().parents[3] / ".tools/v313_adjudication_packet"
        with tempfile.TemporaryDirectory(prefix="synthetic_", dir=scratch) as directory:
            base = Path(directory)
            packet = base / "packet"
            for slot in ["reviewer_a", "reviewer_b"]:
                write_new(packet / slot / "form.json", template(slot))
            files = {str(path.relative_to(packet)).replace('\\', '/'): {"sha256": digest(path), "bytes": path.stat().st_size} for path in packet.rglob("*.json")}
            write_new(packet / "manifest.json", {"files": files})
            write_new(base / "a_blank.json", template())
            write_new(base / "b.json", completed("reviewer_b"))
            with self.assertRaises(ValueError):
                freeze_pair(base / "a_blank.json", base / "b.json", packet, base / "blank_freeze")
            self.assertFalse((base / "blank_freeze").exists())
            write_new(base / "a.json", completed())
            same = completed("reviewer_b")
            same["credentials"] = completed()["credentials"]
            write_new(base / "same.json", same)
            with self.assertRaises(ValueError):
                freeze_pair(base / "a.json", base / "same.json", packet, base / "same_freeze")
            self.assertFalse((base / "same_freeze").exists())
            freeze_pair(base / "a.json", base / "b.json", packet, base / "freeze")
            self.assertEqual((base / "a.json").read_bytes(), (base / "freeze/reviewer_a.json").read_bytes())
            self.assertFalse(json.loads((base / "freeze/freeze_receipt.json").read_text())["adjudication_or_outcome_join_completed"])
            with self.assertRaises(ValueError):
                freeze_pair(base / "a.json", base / "b.json", packet, base / "freeze")


if __name__ == "__main__":
    unittest.main(verbosity=2)
