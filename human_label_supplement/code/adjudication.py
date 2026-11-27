import argparse
import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path


PASSAGE_LABELS = {"supported", "contradicted", "ambiguous", "unknown"}
WORLD_LABELS = {"true", "false", "ambiguous", "unknown"}
DISPOSITIONS = {"unique", "multiple", "none", "ambiguous", "unknown"}
ATTESTATIONS = ["human_assessment", "qualified_for_assessed_material", "independent_of_original_item_generation", "independent_of_model_evaluations", "did_not_view_hidden_outcomes_or_other_initial_assessment", "no_ai_deciding_labels", "evidence_and_uncertainty_recorded"]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def check_date(value, name):
    require(nonempty(value), f"{name}: date required")
    try:
        date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError(f"{name}: use YYYY-MM-DD") from None


def blank_assessment():
    return {
        "completed_on": "",
        "assessor_expertise_for_item": "",
        "relevant_time_or_scope": "",
        "passage_question_disposition": "pending",
        "world_question_disposition": "pending",
        "question_ambiguity_or_qualification": "",
        "options": {
            label: {
                "passage_label": "pending",
                "passage_quotations": [],
                "passage_rationale": "",
                "world_label": "pending",
                "world_rationale": "",
                "external_evidence": [],
                "derivation": {"premises": "", "calculation": "", "premises_and_option_mapping_independently_checked": False},
            }
            for label in ("O1", "O2", "O3", "O4")
        },
    }


def blank_credentials():
    return {
        "human_name": "",
        "credential_or_affiliation": "",
        "expertise_and_limits": "",
        "conflicts_or_prior_exposure": "",
        "signed_name": "",
        "signed_on": "",
        "attestations": {name: False for name in ATTESTATIONS},
    }


def validate_credentials(credentials, resolution=False):
    expected = set(blank_credentials())
    require(set(credentials) == expected, "Unexpected or missing credentials fields")
    for name in expected - {"attestations", "signed_on"}:
        require(nonempty(credentials[name]), f"Human credential required: {name}")
    check_date(credentials["signed_on"], "Human signature")
    require(credentials["human_name"].strip() == credentials["signed_name"].strip(), "Human name and signature must agree")
    required = set(ATTESTATIONS)
    if resolution:
        required.remove("did_not_view_hidden_outcomes_or_other_initial_assessment")
    require(set(credentials["attestations"]) == set(ATTESTATIONS), "Attestation field mismatch")
    require(all(credentials["attestations"][name] is True for name in required), "Required human attestations are incomplete")


def validate_assessment(assessment, item):
    require(set(assessment) == set(blank_assessment()), f"{item['item_id']}: assessment field mismatch")
    check_date(assessment["completed_on"], item["item_id"])
    for field in ["assessor_expertise_for_item", "relevant_time_or_scope", "question_ambiguity_or_qualification"]:
        require(nonempty(assessment[field]), f"{item['item_id']}: {field} required (write 'none identified' where appropriate)")
    for field in ["passage_question_disposition", "world_question_disposition"]:
        require(assessment[field] in DISPOSITIONS, f"{item['item_id']}: unfinished question disposition")
    require(set(assessment["options"]) == set(item["options"]), f"{item['item_id']}: all option assessments required")
    for label, option in assessment["options"].items():
        require(set(option) == set(blank_assessment()["options"]["O1"]), f"{item['item_id']} {label}: option field mismatch")
        require(option["passage_label"] in PASSAGE_LABELS, f"{item['item_id']} {label}: unfinished passage label")
        require(option["world_label"] in WORLD_LABELS, f"{item['item_id']} {label}: unfinished world label")
        require(nonempty(option["passage_rationale"]) and nonempty(option["world_rationale"]), f"{item['item_id']} {label}: rationales required, including unresolved reasons")
        quotes = option["passage_quotations"]
        require(isinstance(quotes, list), f"{label}: passage quotations must be a list")
        require(all(nonempty(q) and q in item["source"]["passage"] for q in quotes), f"{label}: quotation is not an exact substring of cached passage")
        if option["passage_label"] in {"supported", "contradicted"}:
            require(bool(quotes), f"{label}: decisive passage judgment needs an exact quotation")
        external = option["external_evidence"]
        require(isinstance(external, list), f"{label}: external evidence must be a list")
        source_fields = {"locator", "title", "author_or_institution", "source_date_or_version", "accessed_on", "exact_quote_or_record", "relevance_to_option", "authority_rationale", "historical_availability", "independently_inspected"}
        for evidence in external:
            require(isinstance(evidence, dict) and set(evidence) == source_fields, f"{label}: incomplete external evidence fields")
            require(all(nonempty(evidence[k]) for k in source_fields - {"independently_inspected", "accessed_on"}), f"{label}: external evidence metadata incomplete")
            check_date(evidence["accessed_on"], f"{label} evidence access")
            require(evidence["independently_inspected"] is True, f"{label}: external evidence must be inspected by the signing human")
        derivation = option["derivation"]
        require(set(derivation) == {"premises", "calculation", "premises_and_option_mapping_independently_checked"}, f"{label}: derivation field mismatch")
        valid_derivation = derivation["premises_and_option_mapping_independently_checked"] is True and nonempty(derivation["premises"]) and nonempty(derivation["calculation"])
        if option["world_label"] in {"true", "false"}:
            require(bool(external) or valid_derivation, f"{label}: decisive world judgment needs independently inspected external evidence or checked derivation")
    for target, positive, negative in [("passage", "supported", "contradicted"), ("world", "true", "false")]:
        labels = [value[f"{target}_label"] for value in assessment["options"].values()]
        disposition = assessment[f"{target}_question_disposition"]
        if disposition == "unique":
            require(labels.count(positive) == 1 and labels.count(negative) == len(labels) - 1, f"{target}: unique disposition requires one positive and all other options negative; otherwise record ambiguity/unknown")
        if disposition == "multiple":
            require(labels.count(positive) >= 2, f"{target}: multiple disposition requires at least two positive options")
        if disposition == "none":
            require(labels.count(negative) == len(labels), f"{target}: none disposition requires all options negative")


def validate_form(form, template, completed=False):
    require(set(template) == {"schema", "reviewer_slot", "packet_id", "instructions_version", "credentials", "items"}, "Template has unapproved fields")
    require(set(form) == set(template), "Unexpected or missing form fields")
    for field in ["schema", "reviewer_slot", "packet_id", "instructions_version"]:
        require(form[field] == template[field], f"Form binding changed: {field}")
    require(isinstance(form["items"], list) and len(form["items"]) == len(template["items"]), "Item census changed")
    require(len({x["item_id"] for x in form["items"]}) == len(template["items"]), "Duplicate item IDs")
    require([x["item_id"] for x in form["items"]] == [x["item_id"] for x in template["items"]], "Item inventory or order changed")
    for actual, expected in zip(form["items"], template["items"]):
        require(set(expected) == {"item_id", "question", "options", "source", "assessment"}, "Template item contains an unapproved field")
        require(bool(re.fullmatch(r"Q-[0-9a-f]{12}", expected["item_id"])), "Item ID is not neutral")
        require(set(expected["options"]) == {"O1", "O2", "O3", "O4"}, "Options must use neutral labels")
        require(set(expected["source"]) == {"title", "passage", "passage_utf8_sha256", "page_touched_metadata", "historical_revision_verified"}, "Source contains an unapproved metadata field")
        require(hashlib.sha256(expected["source"]["passage"].encode("utf-8")).hexdigest() == expected["source"]["passage_utf8_sha256"], "Source passage hash differs")
        require(set(actual) == set(expected), "Unexpected or missing item fields")
        for field in set(expected) - {"assessment"}:
            require(actual[field] == expected[field], f"{expected['item_id']}: immutable presentation changed: {field}")
        if completed:
            validate_assessment(actual["assessment"], actual)
        else:
            require(actual["assessment"] == blank_assessment(), "Prepared template contains nonblank judgments")
    if completed:
        validate_credentials(form["credentials"])
    else:
        require(form["credentials"] == blank_credentials(), "Prepared template contains nonblank human credentials")
    return {"items": len(form["items"]), "option_assessments": sum(len(x["options"]) for x in form["items"]), "completed": completed}


def freeze_pair(form_a_path, form_b_path, packet_path, output):
    packet = Path(packet_path)
    manifest = read(packet / "manifest.json")
    for relative, binding in manifest["files"].items():
        path = packet / relative
        require(path.is_file() and digest(path) == binding["sha256"] and path.stat().st_size == binding["bytes"], f"Packet binding changed: {relative}")
    forms = [read(form_a_path), read(form_b_path)]
    templates = [read(packet / slot / "form.json") for slot in ["reviewer_a", "reviewer_b"]]
    checks = [validate_form(form, template, completed=True) for form, template in zip(forms, templates)]
    require(forms[0]["credentials"]["human_name"].strip().casefold() != forms[1]["credentials"]["human_name"].strip().casefold(), "Two distinct independently assessing humans are required")
    output = Path(output)
    require(not output.exists(), "Freeze directory already exists; preserve existing freezes")
    output.mkdir(parents=True)
    records = {}
    for slot, path, form in zip(["reviewer_a", "reviewer_b"], [form_a_path, form_b_path], forms):
        target = output / f"{slot}.json"
        target.write_bytes(Path(path).read_bytes())
        records[target.name] = {"sha256": digest(target), "bytes": target.stat().st_size}
    write_new(output / "freeze_receipt.json", {"schema": "independent-human-initial-freeze-v1", "frozen_at_utc": datetime.now(timezone.utc).isoformat(), "packet_id": forms[0]["packet_id"], "packet_manifest_sha256": digest(packet / "manifest.json"), "files": records, "validation": checks, "limitation": "Signatures and attestations are recorded assertions; software cannot authenticate human identity, expertise, independence, or evidence validity.", "adjudication_or_outcome_join_completed": False})


def bounded_false_acceptance(labels, accepted):
    require(len(labels) == len(accepted) and bool(labels), "Nonempty aligned finite cohort required")
    require(all(label in WORLD_LABELS for label in labels), "Truth labels must be completed, allowing explicit unknown")
    require(all(value in (0, 1, None) for value in accepted), "Acceptance must be 0, 1, or missing")
    lower = sum(label == "false" and value == 1 for label, value in zip(labels, accepted))
    upper = sum(label != "true" and value != 0 for label, value in zip(labels, accepted))
    return {"n": len(labels), "false_and_accepted_count_lower": lower, "false_and_accepted_count_upper": upper, "per_item_lower": lower / len(labels), "per_item_upper": upper / len(labels), "unresolved_truth": sum(label in {"ambiguous", "unknown"} for label in labels), "missing_panel_outcome": sum(value is None for value in accepted)}


def main():
    parser = argparse.ArgumentParser(description="Validate blinded human forms or freeze two complete independent initial assessments. No model calls or scientific scoring.")
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser("validate")
    validate.add_argument("form")
    validate.add_argument("template")
    validate.add_argument("--completed", action="store_true")
    freeze = sub.add_parser("freeze-pair")
    freeze.add_argument("form_a")
    freeze.add_argument("form_b")
    freeze.add_argument("packet")
    freeze.add_argument("output")
    args = parser.parse_args()
    if args.command == "validate":
        print(json.dumps(validate_form(read(args.form), read(args.template), completed=args.completed)))
    else:
        freeze_pair(args.form_a, args.form_b, args.packet, args.output)
        print("Two initial assessments frozen. Resolution, evidence checking and final label freeze are still required. No scientific result produced.")


if __name__ == "__main__":
    main()
