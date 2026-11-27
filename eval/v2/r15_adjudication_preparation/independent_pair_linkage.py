import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import linkage
import resolution
from finite_cohort import require


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
FREEZE = ROOT / 'latest/human_assessment/returns/independent_pair_frozen_2026_10_25'
INTAKE = ROOT / '.tools/human_redo_intake_2026_10_25'
DEVIATION = HERE / 'independent_pair_deviation_2026_10_25.md'
UNRESOLVED = 'unknown'


def verified_pair(freeze, packet):
    receipt_path = freeze / 'freeze_receipt.json'
    receipt = resolution.read(receipt_path)
    require(receipt.get('schema') == 'independent-human-initial-freeze-v1' and receipt.get('adjudication_or_outcome_join_completed') is False, 'An unlinked original-schema initial freeze is required')
    manifest_path = packet / 'manifest.json'
    require(receipt.get('packet_manifest_sha256') == resolution.digest(manifest_path), 'Packet manifest differs from the initial freeze')
    manifest = resolution.read(manifest_path)
    plans = [entry for name, entry in manifest['files'].items() if name.replace('\\', '/') == 'private/analysis_plan.md']
    require(len(plans) == 1 and plans[0]['sha256'] == resolution.digest(resolution.PLAN), 'Packet does not bind this analysis plan')
    require(set(receipt['files']) == {slot + '.json' for slot in resolution.SLOTS}, 'Freeze must contain exactly both assessor files')
    validator = resolution.load_module('_pair_validator', resolution.BASE)
    forms = {}
    sources = {'initial_freeze_receipt': receipt_path, 'packet_manifest': manifest_path, 'analysis_plan': resolution.PLAN, 'base_validator': resolution.BASE, 'deviation': DEVIATION}
    for slot in resolution.SLOTS:
        path = freeze / (slot + '.json')
        resolution.verify_file(path, receipt['files'][path.name])
        forms[slot] = resolution.read(path)
        template_path = packet / slot / 'form.json'
        resolution.verify_file(template_path, manifest['files'][slot + '/form.json'])
        validator.validate_form(forms[slot], resolution.read(template_path), completed=True)
        require(forms[slot]['reviewer_slot'] == slot and forms[slot]['packet_id'] == receipt['packet_id'], 'Reviewer or packet binding differs')
        sources[slot + '_initial'] = path
        sources['provenance_' + slot + '_evidence_provenance'] = INTAKE / 'assembled' / slot / 'evidence_provenance.json'
    require(forms['reviewer_a']['credentials']['human_name'].strip().casefold() != forms['reviewer_b']['credentials']['human_name'].strip().casefold(), 'Initial assessors must be distinct')
    for item_a, item_b in zip(forms['reviewer_a']['items'], forms['reviewer_b']['items']):
        require({k: v for k, v in item_a.items() if k != 'assessment'} == {k: v for k, v in item_b.items() if k != 'assessment'}, 'Both assessments must bind the same ordered items')
    return forms, sources


def final_ledger(forms, comparison, bindings):
    ledger = {'schema': resolution.LEDGER_SCHEMA, 'bindings': bindings, 'items': []}
    changes = []
    for item, view in zip(forms['reviewer_a']['items'], comparison):
        proposed = deepcopy(view['proposed_assessment'])
        for conflict in view['label_or_disposition_conflicts']:
            resolution.set_field(proposed, conflict['field'], UNRESOLVED)
            changes.append({'item_id': item['item_id'], 'field': conflict['field'], 'reviewer_a': conflict['reviewer_a'], 'reviewer_b': conflict['reviewer_b'], 'final': UNRESOLVED, 'reason_scope': 'unresolved_initial_conflict', 'reason': 'Initial assessors disagree and no signed human resolution exists; recorded as unknown under the plan rule that unresolved conflicts become unknown.'})
        ledger['items'].append({**{key: deepcopy(value) for key, value in item.items() if key != 'assessment'}, 'assessment': proposed})
    return ledger, changes


def run(output, freeze=FREEZE, packet=linkage.PACKET, data_root=ROOT):
    output = Path(output).resolve()
    require(output.is_relative_to(ROOT.resolve()) and not output.exists(), 'Use a new exclusive output directory in the workspace')
    packet = Path(packet).resolve()
    forms, sources = verified_pair(Path(freeze).resolve(), packet)
    comparison = resolution.comparisons(forms)
    flags = resolution.review_flags(forms, sources)
    bindings = {'packet_id': forms['reviewer_a']['packet_id'], 'initial_freeze_receipt_sha256': resolution.digest(sources['initial_freeze_receipt']), 'initial_sha256': {slot: resolution.digest(sources[slot + '_initial']) for slot in resolution.SLOTS}, 'analysis_plan_sha256': resolution.digest(resolution.PLAN)}
    ledger, changes = final_ledger(forms, comparison, bindings)
    values = [item['assessment'][target + '_question_disposition'] for item in ledger['items'] for target in linkage.TARGETS] + [linkage.label(item, option, target) for item in ledger['items'] for option in linkage.OPTIONS for target in linkage.TARGETS]
    require('pending' not in values, 'Final labels must be complete')
    ledger_blob = json.dumps(ledger, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8')
    deviation_blob = DEVIATION.read_bytes()
    basis = {'label_basis': 'frozen_independent_initial_pair_conflicts_unknown_without_signed_resolution', 'initial_freeze': Path(freeze).resolve().relative_to(ROOT.resolve()).as_posix(), 'initial_freeze_receipt_sha256': bindings['initial_freeze_receipt_sha256'], 'initial_sha256': bindings['initial_sha256'], 'final_ledger_sha256': linkage.sha256(ledger_blob), 'initial_conflicting_fields': len(changes), 'items_with_conflict': len({change['item_id'] for change in changes}), 'deviation_record': {'path': DEVIATION.relative_to(ROOT.resolve()).as_posix(), **linkage.bound(deviation_blob)}, 'signed_final_resolution_obtained': False, 'labels_changed_by_software_or_ai': False, 'conflicts_set_to': UNRESOLVED}
    result = linkage.link(basis, (packet / 'manifest.json').read_bytes(), bindings['analysis_plan_sha256'], ledger_blob, {'items': comparison}, flags, {'changes': changes}, output, packet, data_root)
    for name, value in (('final_ledger.json', ledger), ('initial_comparison.json', {'schema': 'initial-human-resolution-comparison-v1', 'bindings': bindings, 'items': comparison}), ('semantic_review_flags.json', flags), ('change_ledger.json', {'changes': changes})):
        blob = json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8')
        with (output / name).open('xb') as stream:
            stream.write(blob)
    require((output / 'final_ledger.json').read_bytes() == ledger_blob, 'Written ledger differs from the linked ledger')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Link the frozen 25 Oct independent pair, with initial conflicts recorded as unknown, to frozen saved verdicts.')
    parser.add_argument('output', type=Path)
    print(json.dumps(run(parser.parse_args().output), indent=2))
