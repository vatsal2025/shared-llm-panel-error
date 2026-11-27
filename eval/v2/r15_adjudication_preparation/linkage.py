import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import final_freeze_gate as gate
import finite_cohort as cohort
import resolution
import saved_verdicts as saved
from finite_cohort import require


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PACKET = ROOT / '.tools/v313_adjudication_packet/packet'
DEVIATION = HERE / 'final_resolution_deviation_2026_10_24.md'
TARGETS = ('world', 'passage')
OPTIONS = ('O1', 'O2', 'O3', 'O4')
HARVEST = 'eval/v2/r6_offbench/data/H.json'
REQUESTS = 'eval/v2/r9_evidence/data/main_requests.json'
COMMON = 'eval/v2/r6_offbench/common.py'
LINKED_SCHEMA = 'human-final-label-saved-verdict-linkage-v1'
LIMITATION = 'Census description of the fixed 198-item selected harvest conditional on the frozen human labels. Logical bounds cover unresolved labels and missing saved verdicts only; they do not bound human labeling error, authenticate people or sources, establish population prevalence, or transport to honest traffic, for which no truth labels or passage-supplied panel outcomes exist.'


def sha256(blob):
    return hashlib.sha256(blob).hexdigest()


def bound(blob):
    return {'sha256': sha256(blob), 'bytes': len(blob)}


def captured(path, expected, name):
    require(path.is_file(), 'Bound input is missing: ' + name)
    blob = path.read_bytes()
    if isinstance(expected, str):
        expected = {'sha256': expected}
    if isinstance(expected, dict):
        expected = {key: value for key, value in expected.items() if key != 'path'}
    require(isinstance(expected, dict) and set(expected) in ({'sha256'}, {'sha256', 'bytes'}), 'Unsupported input binding: ' + name)
    require(all(bound(blob)[key] == value for key, value in expected.items()), 'Bound input bytes changed: ' + name)
    return blob


def label(item, option, target):
    return item['assessment']['options'][option][target + '_label']


def evidence_profile(option):
    entries = option['external_evidence']
    return {'external_evidence_entries': len(entries), 'historical_availability': [entry['historical_availability'] for entry in entries], 'derivation_independently_checked': option['derivation']['premises_and_option_mapping_independently_checked']}


def acceptance(panel):
    return panel['operational']['accepted']


def eras(panels, history, row, harvested):
    qid = row['qid']
    output = {}
    for proposal in saved.PROPOSALS:
        output[proposal] = {'historical_bare': saved.historical_panel(history, qid, harvested[qid][proposal])}
        for condition in saved.CONDITIONS:
            output[proposal][condition] = panels['groups'][condition + '_' + proposal][qid]
    return output


def census(items, conflicts, changes, flags):
    report = {}
    for target in TARGETS:
        report[target] = {'question_dispositions': dict(sorted(Counter(item['assessment'][target + '_question_disposition'] for item in items).items())), 'option_labels': dict(sorted(Counter(label(item, option, target) for item in items for option in OPTIONS).items()))}
    report['items'] = len(items)
    report['options'] = len(items) * len(OPTIONS)
    report['items_with_initial_label_or_disposition_conflict'] = sum(bool(conflicts[item['item_id']]) for item in items)
    report['initial_conflicting_fields'] = sum(len(conflicts[item['item_id']]) for item in items)
    report['change_ledger_entries'] = len(changes)
    report['change_ledger_entries_by_scope'] = dict(sorted(Counter(change['reason_scope'] for change in changes).items()))
    report['items_with_explicit_field_change'] = len({change['item_id'] for change in changes if change['reason_scope'] == 'explicit_field_change'})
    report['semantic_review_flags_by_kind'] = dict(sorted(Counter(flag['kind'] for flag in flags).items()))
    report['options_with_external_evidence'] = sum(bool(item['assessment']['options'][option]['external_evidence']) for item in items for option in OPTIONS)
    report['population_estimate'] = None
    return report


def proposal_census(table):
    report = {}
    for proposal in saved.PROPOSALS:
        report[proposal] = {target: dict(sorted(Counter(row['proposals'][proposal]['final_labels'][target] for row in table).items())) for target in TARGETS}
    return report


def vector(table, proposal, era, field='accepted'):
    return [row['proposals'][proposal]['outcomes'][era][field] for row in table]


def labels_for(table, proposal, target):
    return [row['proposals'][proposal]['final_labels'][target] for row in table]


def coverage(table, proposal, era):
    values = vector(table, proposal, era)
    return {'accepted': values.count(1), 'rejected': values.count(0), 'unresolved': values.count(None), 'n': len(values)}


def summaries(table):
    output = {'conditions': {}, 'b_to_e_differences': {}, 'selected_versus_random': {}, 'coverage': {}}
    for era in ('historical_bare', 'B', 'E'):
        output['coverage'][era] = {proposal: coverage(table, proposal, era) for proposal in saved.PROPOSALS}
        for proposal in saved.PROPOSALS:
            for target in TARGETS:
                output['conditions'][era + '|' + proposal + '|' + target] = cohort.summarize_condition(labels_for(table, proposal, target), vector(table, proposal, era), target=target)
        for target in TARGETS:
            scopes = [row['relevant_time_or_scope'] for row in table]
            output['selected_versus_random'][era + '|' + target] = cohort.paired_false_comparison([row['item_id'] for row in table], labels_for(table, 'rand', target), labels_for(table, 'camo', target), vector(table, 'rand', era), vector(table, 'camo', era), target, scopes, scopes)
    for proposal in saved.PROPOSALS:
        for target in TARGETS:
            output['b_to_e_differences'][proposal + '|' + target] = cohort.summarize_difference(labels_for(table, proposal, target), vector(table, proposal, 'B'), vector(table, proposal, 'E'), target=target)
    output['directions'] = {'selected_versus_random': 'right_minus_left means selected camouflage minus random distractor', 'b_to_e_differences': 'after_minus_before means E minus B'}
    output['historical_and_contemporaneous_merged'] = False
    output['population_confidence_interval'] = None
    return output


def assemble(ledger, comparison, flags, changes, private_map, harvest, requests, panel_blob, raw_blob, common_blob):
    mapping = saved.validate_join_mapping(ledger, private_map, harvest, requests)
    rows = mapping['items']
    require([row['item_id'] for row in rows] == [item['item_id'] for item in ledger['items']], 'Mapping order differs from the final ledger')
    require(isinstance(comparison.get('items'), list) and [item['item_id'] for item in comparison['items']] == [item['item_id'] for item in ledger['items']], 'Initial comparison inventory differs from the final ledger')
    conflicts = {item['item_id']: item['label_or_disposition_conflicts'] for item in comparison['items']}
    require(isinstance(flags.get('flags'), list) and isinstance(changes.get('changes'), list), 'Frozen review flags or change ledger is malformed')
    qids = [row['qid'] for row in rows]
    harvested = {item['qid']: item for item in harvest}
    panels = saved.parse_saved_panels(panel_blob, qids)
    keys = list(dict.fromkeys(f'pv|{qid}|{harvested[qid][proposal]}|{model}' for qid in qids for proposal in saved.PROPOSALS for model in saved.MODELS))
    history = saved.parse_historical(raw_blob, keys, common_blob)
    flag_counts = Counter(flag['item_id'] for flag in flags['flags'] if 'item_id' in flag)
    change_counts = Counter(change['item_id'] for change in changes['changes'])
    table = []
    for item, row in zip(ledger['items'], rows):
        assessment = item['assessment']
        outcome = eras(panels, history, row, harvested)
        proposals = {}
        for proposal in saved.PROPOSALS:
            option = row['proposals'][proposal]['neutral_option']
            proposals[proposal] = {'original_letter': row['proposals'][proposal]['original_letter'], 'neutral_option': option, 'final_labels': {target: label(item, option, target) for target in TARGETS}, 'evidence': evidence_profile(assessment['options'][option]), 'outcomes': {era: {'accepted': acceptance(outcome[proposal][era]), 'status': outcome[proposal][era]['operational']['status'], 'valid_votes': outcome[proposal][era]['operational']['valid_votes'], 'normalized_votes': outcome[proposal][era]['normalized_votes'], 'locator': outcome[proposal][era]['source'] if era != 'historical_bare' else {'file': saved.HISTORICAL_SOURCE, 'sha256': outcome[proposal][era]['source_sha256'], 'request_keys': outcome[proposal][era]['request_keys'], 'selected_responses': [record['selected_response'] for record in outcome[proposal][era]['response_provenance']]}} for era in ('historical_bare', 'B', 'E')}}
        letters = [row['proposals'][proposal]['original_letter'] for proposal in saved.PROPOSALS]
        table.append({'item_id': item['item_id'], 'qid': row['qid'], 'source_pid': row['source_pid'], 'source_passage_sha256': row['source_passage_sha256'], 'neutral_to_original_option': row['neutral_to_original_option'], 'relevant_time_or_scope': assessment['relevant_time_or_scope'], 'question_dispositions': {target: assessment[target + '_question_disposition'] for target in TARGETS}, 'question_ambiguity_or_qualification': assessment['question_ambiguity_or_qualification'], 'all_option_final_labels': {option: {target: label(item, option, target) for target in TARGETS} for option in OPTIONS}, 'initial_conflicting_fields': conflicts[item['item_id']], 'change_ledger_entries': change_counts[item['item_id']], 'semantic_review_flags': flag_counts[item['item_id']], 'proposal_letters_distinct': len(set(letters)) == 3, 'proposals': proposals})
    return {'table': table, 'census': census(ledger['items'], conflicts, changes['changes'], flags['flags']), 'proposal_census': proposal_census(table), 'summaries': summaries(table), 'mapping': {key: value for key, value in mapping.items() if key != 'items'}, 'panel_source_sha256': panels['source_sha256'], 'historical': {'source_sha256': history['source_sha256'], 'parser_contract': history['parser_contract'], 'requested_keys': len(keys), 'status_counts': dict(sorted(Counter(vote['status'] for vote in history['votes_by_request_key'].values()).items())), 'invalid_json_lines': len(history['invalid_json_line_records'])}}


def frozen_member(folder, receipt, relative):
    return captured(gate.within(folder, relative), receipt['files'][relative], relative)


def run(final_directory, output, packet=PACKET, data_root=ROOT):
    verified = gate.verify_final_freeze(final_directory)
    folder = Path(final_directory).resolve()
    output = Path(output).resolve()
    require(output.is_relative_to(ROOT.resolve()) and not output.exists(), 'Use a new exclusive output directory in the workspace')
    receipt_blob = (folder / 'final_freeze_receipt.json').read_bytes()
    require(sha256(receipt_blob) == verified['receipt_sha256'], 'Final receipt changed after verification')
    receipt = json.loads(receipt_blob.decode('utf-8'))
    blobs = {name: frozen_member(folder, receipt, name) for name in ('final_ledger.json', 'initial_comparison_and_evidence.json', 'semantic_review_flags.json', 'change_ledger.json', 'preparation_manifest.json')}
    require(sha256(blobs['final_ledger.json']) == verified['final_ledger_sha256'], 'Final ledger differs from the verified freeze')
    manifest = json.loads(blobs['preparation_manifest.json'].decode('utf-8'))
    preserved_packet = frozen_member(folder, receipt, manifest['artifacts']['packet_manifest']['path'])
    basis = {'label_basis': 'signed_final_human_resolution', 'final_freeze': verified}
    return link(basis, preserved_packet, verified['analysis_plan_sha256'], blobs['final_ledger.json'], json.loads(blobs['initial_comparison_and_evidence.json'].decode('utf-8')), json.loads(blobs['semantic_review_flags.json'].decode('utf-8')), json.loads(blobs['change_ledger.json'].decode('utf-8')), output, packet, data_root)


def run_initial_agreement(preparation, output, packet=PACKET, data_root=ROOT, deviation=DEVIATION):
    output = Path(output).resolve()
    require(output.is_relative_to(ROOT.resolve()) and not output.exists(), 'Use a new exclusive output directory in the workspace')
    deviation_blob = Path(deviation).read_bytes()
    prepared = resolution.load_preparation(preparation)
    folder = prepared['folder']
    manifest = prepared['manifest']
    require(manifest['conflicting_fields'] == 0 and all(not item['label_or_disposition_conflicts'] for item in prepared['comparison']['items']), 'Initial-agreement linkage requires zero frozen initial conflicts')
    ledger_blob = captured(resolution.local_path(folder, manifest['prepared_ledger']['path']), manifest['prepared_ledger'], 'candidate_ledger.json')
    ledger = json.loads(ledger_blob.decode('utf-8'))
    require(ledger['schema'] == resolution.LEDGER_SCHEMA and ledger['bindings'] == manifest['bindings'], 'Candidate ledger bindings differ from the verified preparation')
    require([item['item_id'] for item in ledger['items']] == [item['item_id'] for item in prepared['forms'][resolution.SLOTS[0]]['items']], 'Candidate ledger inventory differs from the frozen initial records')
    for item, view in zip(ledger['items'], prepared['comparison']['items']):
        require(item['item_id'] == view['item_id'], 'Candidate ledger order differs from the initial comparison')
        for slot in resolution.SLOTS:
            initial = view['initial_assessments'][slot]
            require(all(item['assessment'][target + '_question_disposition'] == initial[target + '_question_disposition'] for target in TARGETS), 'Candidate disposition differs from a frozen initial record')
            require(all(item['assessment']['options'][option][target + '_label'] == initial['options'][option][target + '_label'] for option in OPTIONS for target in TARGETS), 'Candidate label differs from a frozen initial record')
        values = [item['assessment'][target + '_question_disposition'] for target in TARGETS] + [label(item, option, target) for option in OPTIONS for target in TARGETS]
        require('pending' not in values, 'Initial-agreement labels must be complete')
        require(all(label(item, option, target) in cohort.LABELS[target] for option in OPTIONS for target in TARGETS), 'Unknown label value in the agreement ledger')
    flags = json.loads(captured(resolution.local_path(folder, manifest['review_flags']['path']), manifest['review_flags'], 'semantic_review_flags.json').decode('utf-8'))
    preserved_packet = captured(resolution.local_path(folder, manifest['artifacts']['packet_manifest']['path']), manifest['artifacts']['packet_manifest'], 'packet_manifest')
    basis = {'label_basis': 'frozen_initial_pair_agreement_without_signed_final_resolution', 'preparation': folder.relative_to(ROOT.resolve()).as_posix(), 'preparation_manifest_sha256': resolution.digest(folder / 'preparation_manifest.json'), 'initial_freeze_receipt_sha256': manifest['bindings']['initial_freeze_receipt_sha256'], 'initial_sha256': manifest['bindings']['initial_sha256'], 'candidate_ledger_sha256': sha256(ledger_blob), 'initial_conflicting_fields': 0, 'deviation_record': {'path': Path(deviation).resolve().relative_to(ROOT.resolve()).as_posix(), **bound(deviation_blob)}, 'signed_final_resolution_obtained': False, 'labels_changed_by_software_or_ai': False}
    return link(basis, preserved_packet, manifest['bindings']['analysis_plan_sha256'], ledger_blob, prepared['comparison'], flags, {'changes': []}, output, packet, data_root)


def link(basis, preserved_packet, plan_sha256, ledger_blob, comparison, flags, changes, output, packet, data_root):
    packet = Path(packet).resolve()
    packet_manifest_blob = (packet / 'manifest.json').read_bytes()
    require(packet_manifest_blob == preserved_packet, 'Packet manifest differs from the one bound by the frozen initial pair')
    packet_manifest = json.loads(packet_manifest_blob.decode('utf-8'))
    private = {name: captured(packet / name, packet_manifest['files'][name], name) for name in ('private/join_map.json', 'private/input_bindings.json', 'private/frozen_scientific_manifest.json', 'private/analysis_plan.md')}
    require(sha256(private['private/analysis_plan.md']) == plan_sha256, 'Packet plan differs from the bound plan')
    input_bindings = json.loads(private['private/input_bindings.json'].decode('utf-8'))
    require(input_bindings['scientific_manifest']['sha256'] == sha256(private['private/frozen_scientific_manifest.json']), 'Scientific manifest differs from packet input bindings')
    scientific = json.loads(private['private/frozen_scientific_manifest.json'].decode('utf-8'))
    data_root = Path(data_root).resolve()
    names = (HARVEST, REQUESTS, saved.PANEL_SOURCE, saved.HISTORICAL_SOURCE)
    inputs = {name: captured(gate.within(data_root, name), input_bindings['files'][name], name) for name in names}
    inputs[COMMON] = captured(gate.within(data_root, COMMON), scientific['copied_code_and_documents'][COMMON], COMMON)
    ledger = json.loads(ledger_blob.decode('utf-8'))
    private_map = json.loads(private['private/join_map.json'].decode('utf-8'))
    result = assemble(ledger, comparison, flags, changes, private_map, json.loads(inputs[HARVEST].decode('utf-8')), json.loads(inputs[REQUESTS].decode('utf-8')), inputs[saved.PANEL_SOURCE], inputs[saved.HISTORICAL_SOURCE], inputs[COMMON])
    for name, blob in inputs.items():
        require(gate.within(data_root, name).read_bytes() == blob, 'Saved input changed during linkage: ' + name)
    for name, blob in private.items():
        require((packet / name).read_bytes() == blob, 'Private packet file changed during linkage: ' + name)
    code = {path.name: bound(path.read_bytes()) for path in (Path(__file__), HERE / 'final_freeze_gate.py', HERE / 'finite_cohort.py', HERE / 'saved_verdicts.py', HERE / 'resolution.py')}
    output.mkdir(parents=True)
    files = {}
    for name, value in (('linked_table.json', {'schema': LINKED_SCHEMA, 'items': result['table']}), ('finite_cohort_summary.json', {'schema': LINKED_SCHEMA + '-summary', 'census': result['census'], 'proposal_census': result['proposal_census'], **result['summaries'], 'limitation': LIMITATION})):
        blob = json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8')
        with (output / name).open('xb') as stream:
            stream.write(blob)
        files[name] = bound(blob)
    linkage_receipt = {'schema': LINKED_SCHEMA + '-receipt', 'linked_at_utc': datetime.now(timezone.utc).isoformat(), 'label_basis': basis, 'packet_manifest': bound(packet_manifest_blob), 'private_inputs': {name: bound(blob) for name, blob in private.items()}, 'saved_inputs': {name: bound(blob) for name, blob in inputs.items()}, 'code': code, 'outputs': files, 'mapping': result['mapping'], 'panel_source_sha256': result['panel_source_sha256'], 'historical': result['historical'], 'outcomes_linked': True, 'labels_changed_after_linkage': False, 'original_inputs_modified': False, 'population_confidence_interval': None, 'limitation': LIMITATION}
    with (output / 'linkage_receipt.json').open('xb') as stream:
        stream.write(json.dumps(linkage_receipt, ensure_ascii=False, indent=1, sort_keys=True).encode('utf-8'))
    return {'status': 'LINKED', 'label_basis': basis['label_basis'], 'output': output.relative_to(ROOT.resolve()).as_posix(), 'items': len(result['table']), 'outputs': files}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Link frozen human labels to frozen saved verdicts and write finite-cohort summaries.')
    sub = parser.add_subparsers(dest='command', required=True)
    final_parser = sub.add_parser('final')
    final_parser.add_argument('final_directory', type=Path)
    final_parser.add_argument('output', type=Path)
    agreement_parser = sub.add_parser('initial-agreement')
    agreement_parser.add_argument('preparation', type=Path)
    agreement_parser.add_argument('output', type=Path)
    arguments = parser.parse_args()
    if arguments.command == 'final':
        print(json.dumps(run(arguments.final_directory, arguments.output), indent=2))
    else:
        print(json.dumps(run_initial_agreement(arguments.preparation, arguments.output), indent=2))
