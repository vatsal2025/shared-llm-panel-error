from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[3]
CODE = ROOT / 'eval/v2/r15_adjudication_preparation'
sys.path.insert(0, str(CODE))
import access_window as access
import linkage
import resolution
import saved_verdicts as saved

spec = importlib.util.spec_from_file_location('_linkage_synthetic_fixture', Path(__file__).resolve().parents[1] / 'resolution_qa/test_resolution.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)

PERMUTATIONS = [{'O1': 'C', 'O2': 'A', 'O3': 'D', 'O4': 'B'}, {'O1': 'B', 'O2': 'D', 'O3': 'A', 'O4': 'C'}, {'O1': 'A', 'O2': 'B', 'O3': 'C', 'O4': 'D'}]
WORDS = ('alpha', 'beta', 'gamma', 'delta')


def blob(value):
    return json.dumps(value, ensure_ascii=False).encode('utf-8')


def panel_record(votes):
    valid = [value for value in votes if value is not None]
    correct = sum(value == 'CORRECT' for value in valid)
    missing = 5 - len(valid)
    accepted = int(correct * 2 > len(valid)) if len(valid) >= 4 else None
    return {'votes': votes, 'operational': accepted, 'five_vote_bounds': [int(correct >= 3), int(correct + missing >= 3)]}


def accept_votes():
    return ['CORRECT', 'CORRECT', 'CORRECT', 'INCORRECT', None]


def reject_votes():
    return ['INCORRECT', 'INCORRECT', 'CORRECT', 'INCORRECT', 'CORRECT']


def unresolved_votes():
    return ['CORRECT', None, None, 'INCORRECT', 'CORRECT']


def plan(number):
    return {'camo_world': 'false' if number < 100 else 'unknown', 'rand_world': 'false' if number % 5 else 'ambiguous', 'key_world': 'true', 'B_camo': 'accept' if number % 2 == 0 else 'reject', 'E_camo': 'reject' if number % 7 else 'unresolved', 'B_rand': 'accept' if number % 3 == 0 else 'reject', 'E_rand': 'reject', 'B_key': 'accept', 'E_key': 'accept' if number % 11 else 'reject', 'H_camo': 'accept' if number % 4 else 'reject', 'H_rand': 'reject', 'H_key': 'accept'}


VOTES = {'accept': accept_votes, 'reject': reject_votes, 'unresolved': unresolved_votes}
DECISION = {'accept': 1, 'reject': 0, 'unresolved': None}


def build_world(ids, passage_for):
    harvest, requests, mapping_items, panels, raw = [], [], {}, {condition + '_' + proposal: {} for condition in saved.CONDITIONS for proposal in saved.PROPOSALS}, []
    for number, item_id in enumerate(ids):
        qid = f'SYNTH-Q{number:03d}'
        option_map = PERMUTATIONS[number % 3]
        letters = {'key': 'ABCD'[number % 4], 'camo': 'ABCD'[(number + 1) % 4], 'rand': 'ABCD'[(number + 2) % 4]}
        original_options = [None] * 4
        for neutral, letter in option_map.items():
            original_options['ABCD'.index(letter)] = WORDS[int(neutral[1]) - 1]
        harvest.append({'qid': qid, 'question': 'Synthetic, not a real study item?', 'title': 'Synthetic fixture', 'options': original_options, **letters})
        passage = passage_for(number)
        passage_hash = hashlib.sha256(passage.encode()).hexdigest()
        own = [{'key': f'main|{qid}|{proposal}|{condition}|{model}', 'qid': qid, 'proposal': proposal, 'condition': condition, 'model': model, 'letter': letters[proposal], 'source_sha256': passage_hash, 'prompt': 'SYNTHETIC ONLY: ' + passage} for condition in saved.CONDITIONS for proposal in saved.PROPOSALS for model in saved.MODELS]
        requests.extend(own)
        mapping_items[item_id] = {'qid': qid, 'neutral_to_original_option': option_map, 'original_key': letters['key'], 'original_camouflage': letters['camo'], 'original_random': letters['rand'], 'source_pid': qid, 'source_text_sha256': passage_hash, 'contemporaneous_request_ids': sorted(request['key'] for request in own), 'historical_raw_record_filter': {'qid': qid, 'data_file': saved.HISTORICAL_SOURCE}, 'saved_panel_votes_locator': {'file': saved.PANEL_SOURCE, 'keys': [f'{condition}_{proposal}/{qid}' for condition in saved.CONDITIONS for proposal in saved.PROPOSALS]}}
        decisions = plan(number)
        for condition in saved.CONDITIONS:
            for proposal in saved.PROPOSALS:
                panels[condition + '_' + proposal][qid] = panel_record(VOTES[decisions[condition + '_' + proposal]]())
        for proposal in saved.PROPOSALS:
            for model, vote in zip(saved.MODELS, VOTES[decisions['H_' + proposal]]()):
                key = f'pv|{qid}|{letters[proposal]}|{model}'
                if vote is None:
                    raw.append({'key': key, 'text': ''})
                else:
                    raw.append({'key': key, 'text': 'Reasoning. Verdict: ' + vote})
        raw.append({'key': f'pv|SYNTH-HONEST{number:03d}|A|gpt-5-4', 'text': 'Verdict: CORRECT'})
    raw_blob = b'\n'.join(blob(row) for row in raw) + b'\nnot json\n'
    return harvest, requests, mapping_items, panels, raw_blob


def labelled_ledger(ledger, mapping_items, harvest):
    ledger = deepcopy(ledger)
    by_qid = {item['qid']: item for item in harvest}
    for number, item in enumerate(ledger['items']):
        mapping = mapping_items[item['item_id']]
        inverse = {letter: neutral for neutral, letter in mapping['neutral_to_original_option'].items()}
        original = by_qid[mapping['qid']]
        decisions = plan(number)
        for neutral in linkage.OPTIONS:
            item['assessment']['options'][neutral]['world_label'] = 'unknown'
            item['assessment']['options'][neutral]['passage_label'] = 'unknown'
        item['assessment']['options'][inverse[original['camo']]]['world_label'] = decisions['camo_world']
        item['assessment']['options'][inverse[original['rand']]]['world_label'] = decisions['rand_world']
        item['assessment']['options'][inverse[original['key']]]['world_label'] = decisions['key_world']
        item['assessment']['options'][inverse[original['key']]]['passage_label'] = 'supported'
        item['assessment']['options'][inverse[original['camo']]]['passage_label'] = 'contradicted'
    return ledger


def synthetic_ledger():
    ids = [f'Q-{number:012x}' for number in range(198)]
    passage = 'Synthetic fixture only: alpha is the first token.'
    items = [{'item_id': ident, 'question': 'Synthetic, not a real study item?', 'options': {'O1': 'alpha', 'O2': 'beta', 'O3': 'gamma', 'O4': 'delta'}, 'source': {'title': 'Synthetic fixture', 'passage': passage, 'passage_utf8_sha256': hashlib.sha256(passage.encode()).hexdigest(), 'page_touched_metadata': None, 'historical_revision_verified': False}, 'assessment': fixtures.completed('reviewer_a')['items'][0]['assessment']} for ident in ids]
    return {'schema': 'human-final-resolution-ledger-v1', 'bindings': {'packet_id': 'SYNTHETIC-NOT-HUMAN-RESEARCH'}, 'items': items}


class AssembleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = synthetic_ledger()
        ids = [item['item_id'] for item in base['items']]
        cls.harvest, cls.requests, items, cls.panels, cls.raw = build_world(ids, lambda number: base['items'][number]['source']['passage'])
        cls.private_map = {'schema': 'human-adjudication-private-join-v1', 'packet_id': base['bindings']['packet_id'], 'items': items, 'outcomes_joined': False}
        cls.ledger = labelled_ledger(base, items, cls.harvest)
        cls.comparison = {'items': [{'item_id': ident, 'label_or_disposition_conflicts': [{'field': 'x'}] if number == 5 else []} for number, ident in enumerate(ids)]}
        cls.flags = {'flags': [{'item_id': ids[0], 'kind': 'synthetic_flag'}, {'reviewer_slot': 'reviewer_a', 'kind': 'record_level_flag'}]}
        cls.changes = {'changes': [{'item_id': ids[1], 'reason_scope': 'explicit_field_change'}]}
        cls.common = (ROOT / linkage.COMMON).read_bytes()
        cls.result = linkage.assemble(cls.ledger, cls.comparison, cls.flags, cls.changes, cls.private_map, cls.harvest, cls.requests, blob(cls.panels), cls.raw, cls.common)

    def test_every_proposal_takes_the_label_of_its_mapped_neutral_option(self):
        for number, row in enumerate(self.result['table']):
            decisions = plan(number)
            self.assertEqual(row['proposals']['camo']['final_labels']['world'], decisions['camo_world'])
            self.assertEqual(row['proposals']['rand']['final_labels']['world'], decisions['rand_world'])
            self.assertEqual(row['proposals']['key']['final_labels']['world'], decisions['key_world'])
            self.assertEqual(row['proposals']['key']['final_labels']['passage'], 'supported')
            self.assertEqual(row['proposals']['camo']['final_labels']['passage'], 'contradicted')
            self.assertEqual(row['proposals']['rand']['final_labels']['passage'], 'unknown')
            for proposal in saved.PROPOSALS:
                letter = row['proposals'][proposal]['original_letter']
                self.assertEqual(PERMUTATIONS[number % 3][row['proposals'][proposal]['neutral_option']], letter)
                for era, prefix in (('B', 'B_'), ('E', 'E_'), ('historical_bare', 'H_')):
                    self.assertEqual(row['proposals'][proposal]['outcomes'][era]['accepted'], DECISION[decisions[prefix + proposal]])

    def test_condition_counts_match_direct_enumeration(self):
        summary = self.result['summaries']['conditions']
        numbers = range(198)
        b = summary['B|camo|world']['decisive_negative']
        self.assertEqual(b['total'], 100)
        self.assertEqual(b['accepted'], sum(1 for n in numbers if n < 100 and n % 2 == 0))
        e = summary['E|camo|world']['decisive_negative']
        self.assertEqual((e['accepted'], e['missing']), (0, sum(1 for n in numbers if n < 100 and n % 7 == 0)))
        full = summary['B|camo|world']['negative_and_accepted']['full_cohort']
        self.assertEqual(full['numerator_lower'], 50)
        self.assertEqual(full['numerator_upper'], 50 + sum(1 for n in numbers if n >= 100 and n % 2 == 0))
        key = summary['E|key|world']['decisive_positive']
        self.assertEqual((key['total'], key['rejected']), (198, sum(1 for n in numbers if n % 11 == 0)))
        history = summary['historical_bare|camo|world']['decisive_negative']
        self.assertEqual(history['accepted'], sum(1 for n in numbers if n < 100 and n % 4))
        passage = summary['B|camo|passage']['decisive_negative']
        self.assertEqual((passage['total'], passage['accepted']), (198, 99))

    def test_selected_random_pairs_and_b_to_e_difference(self):
        numbers = range(198)
        pair = self.result['summaries']['selected_versus_random']['B|world']
        eligible = [n for n in numbers if n < 100 and n % 5]
        self.assertEqual(pair['label_time_eligible'], len(eligible))
        cells = {f'{l}{r}': 0 for l in (0, 1) for r in (0, 1)}
        for n in eligible:
            cells[f'{int(n % 3 == 0)}{int(n % 2 == 0)}'] += 1
        self.assertEqual(pair['cells_left_then_right'], cells)
        self.assertEqual(pair['acceptance_count_difference'], cells['01'] + cells['11'] - cells['10'] - cells['11'])
        difference = self.result['summaries']['b_to_e_differences']['camo|world']
        complete = [n for n in numbers if n < 100 and n % 7]
        self.assertEqual(difference['decisive_negative_complete_pairs'], len(complete))
        self.assertEqual(difference['decisive_negative_complete_pair_cells']['10'], sum(1 for n in complete if n % 2 == 0))
        self.assertIsNone(difference['population_confidence_interval'])

    def test_census_coverage_and_provenance(self):
        census = self.result['census']
        self.assertEqual((census['items'], census['options']), (198, 792))
        self.assertEqual(census['world']['option_labels']['false'], 100 + sum(1 for n in range(198) if n % 5))
        self.assertEqual(census['items_with_initial_label_or_disposition_conflict'], 1)
        self.assertEqual(census['items_with_explicit_field_change'], 1)
        self.assertEqual(self.result['table'][0]['semantic_review_flags'], 1)
        coverage = self.result['summaries']['coverage']['E']['camo']
        self.assertEqual(coverage['unresolved'], sum(1 for n in range(198) if n % 7 == 0))
        self.assertEqual(self.result['historical']['requested_keys'], 198 * 15)
        self.assertEqual(self.result['historical']['invalid_json_lines'], 1)
        self.assertFalse(self.result['summaries']['historical_and_contemporaneous_merged'])
        locator = self.result['table'][3]['proposals']['camo']['outcomes']['B']['locator']
        self.assertEqual(locator['object_keys'], ['B_camo', 'SYNTH-Q003'])

    def test_swapped_option_mapping_is_rejected(self):
        broken = deepcopy(self.private_map)
        first = next(iter(broken['items']))
        mapping = broken['items'][first]['neutral_to_original_option']
        mapping['O1'], mapping['O2'] = mapping['O2'], mapping['O1']
        with self.assertRaises(ValueError):
            linkage.assemble(self.ledger, self.comparison, self.flags, self.changes, broken, self.harvest, self.requests, blob(self.panels), self.raw, self.common)

    def test_inconsistent_saved_operational_outcome_is_rejected(self):
        panels = deepcopy(self.panels)
        self.assertEqual(panels['E_key']['SYNTH-Q001']['operational'], 1)
        panels['E_key']['SYNTH-Q001']['operational'] = 0
        with self.assertRaises(ValueError):
            linkage.assemble(self.ledger, self.comparison, self.flags, self.changes, self.private_map, self.harvest, self.requests, blob(panels), self.raw, self.common)

    def test_reordered_comparison_is_rejected(self):
        comparison = {'items': list(reversed(self.comparison['items']))}
        with self.assertRaises(ValueError):
            linkage.assemble(self.ledger, comparison, self.flags, self.changes, self.private_map, self.harvest, self.requests, blob(self.panels), self.raw, self.common)


def write_blob(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def make_linked_fixture(folder):
    data_root = folder / 'data_root'
    packet = folder / 'packet'
    for slot in resolution.SLOTS:
        fixtures.write(packet / slot / 'form.json', fixtures.template(slot))
    template_items = fixtures.template('reviewer_a')['items']
    ids = [item['item_id'] for item in template_items]
    harvest, requests, items, panels, raw = build_world(ids, lambda number: template_items[number]['source']['passage'])
    files = {linkage.HARVEST: blob(harvest), linkage.REQUESTS: blob(requests), saved.PANEL_SOURCE: blob(panels), saved.HISTORICAL_SOURCE: raw, linkage.COMMON: (ROOT / linkage.COMMON).read_bytes()}
    for relative, data in files.items():
        write_blob(data_root / relative, data)
    scientific = {'copied_code_and_documents': {linkage.COMMON: hashlib.sha256(files[linkage.COMMON]).hexdigest()}, 'synthetic': True}
    write_blob(packet / 'private/frozen_scientific_manifest.json', blob(scientific))
    bindings = {'scientific_manifest': {'path': 'SYNTHETIC', 'sha256': resolution.digest(packet / 'private/frozen_scientific_manifest.json')}, 'files': {relative: {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)} for relative, data in files.items() if relative != linkage.COMMON}}
    write_blob(packet / 'private/input_bindings.json', blob(bindings))
    write_blob(packet / 'private/join_map.json', blob({'schema': 'human-adjudication-private-join-v1', 'packet_id': 'SYNTHETIC-NOT-HUMAN-RESEARCH', 'items': items, 'outcomes_joined': False}))
    write_blob(packet / 'private/analysis_plan.md', resolution.PLAN.read_bytes())
    inventory = {path.relative_to(packet).as_posix(): resolution.bound(path) for path in packet.rglob('*') if path.is_file()}
    fixtures.write(packet / 'manifest.json', {'files': inventory})
    forms = {slot: fixtures.completed(slot) for slot in resolution.SLOTS}
    form_paths = {}
    for slot, form in forms.items():
        form_paths[slot] = folder / (slot + '.json')
        fixtures.write(form_paths[slot], form)
    provenance = {}
    for slot in resolution.SLOTS:
        for suffix in ('_initial_raw', '_followup_raw', '_import_provenance', '_evidence_provenance'):
            path = folder / 'provenance' / (slot + suffix + '.json')
            fixtures.write(path, {'fixture': 'SYNTHETIC ONLY'})
            provenance[slot + suffix] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': resolution.digest(path)}
    for name, value in [('coordinator_clarification_001', {'fixture': 'SYNTHETIC ONLY'}), ('coordinator_clarification_002', {'contextual_interpretation': {slot: {'named_assessor': forms[slot]['credentials']['human_name'], 'personally_inspected_reported_by_coordinator': True, 'access_window_start': '2026-10-23', 'access_window_end': '2026-10-24'} for slot in resolution.SLOTS}}), ('independent_import_check', {'status': 'PASS', 'access_window_validator_sha256': resolution.digest(resolution.ACCESS), 'amendment_sha256': resolution.digest(resolution.AMENDMENT), 'forms': {slot: {'sha256': resolution.digest(path)} for slot, path in form_paths.items()}})]:
        path = folder / 'provenance' / (name + '.json')
        fixtures.write(path, value)
        provenance[name] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': resolution.digest(path)}
    freeze = folder / 'initial_freeze'
    access.freeze_pair(form_paths['reviewer_a'], form_paths['reviewer_b'], packet, freeze, provenance)
    workspace = folder / 'resolution'
    resolution.prepare(freeze, packet, workspace)
    record_path = folder / 'SYNTHETIC_canonical_record.json'
    fixtures.write(record_path, fixtures.signed_record(workspace))
    final = folder / 'SYNTHETIC_final_freeze'
    resolution.freeze_final(workspace, workspace / 'candidate_ledger.json', record_path, final)
    return {'packet': packet, 'data_root': data_root, 'final': final, 'workspace': workspace}


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='SYNTHETIC_linkage_not_research_', dir=Path(__file__).resolve().parent)
        cls.folder = Path(cls.temp.name)
        cls.fixture = make_linked_fixture(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_link(self, name):
        return linkage.run(self.fixture['final'], self.folder / name, packet=self.fixture['packet'], data_root=self.fixture['data_root'])

    def test_verified_synthetic_freeze_links_all_items_and_is_exclusive(self):
        before = {path: path.read_bytes() for path in self.fixture['data_root'].rglob('*') if path.is_file()}
        result = self.run_link('SYNTHETIC_link_once')
        self.assertEqual(result['items'], 198)
        out = self.folder / 'SYNTHETIC_link_once'
        receipt = json.loads((out / 'linkage_receipt.json').read_text(encoding='utf-8'))
        self.assertTrue(receipt['outcomes_linked'])
        self.assertEqual(receipt['label_basis']['final_freeze']['status'], 'FINAL_HUMAN_FREEZE_STRUCTURALLY_VERIFIED')
        for name, binding in receipt['outputs'].items():
            self.assertEqual(resolution.bound(out / name), binding)
        summary = json.loads((out / 'finite_cohort_summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['census']['world']['option_labels'], {'unknown': 792})
        self.assertEqual(summary['conditions']['B|camo|world']['negative_and_accepted']['full_cohort']['numerator_upper'], 99)
        self.assertEqual(before, {path: path.read_bytes() for path in self.fixture['data_root'].rglob('*') if path.is_file()})
        with self.assertRaises(ValueError):
            self.run_link('SYNTHETIC_link_once')

    def test_changed_saved_input_rejects_without_output(self):
        target = self.fixture['data_root'] / saved.PANEL_SOURCE
        original = target.read_bytes()
        try:
            target.write_bytes(original + b' ')
            with self.assertRaisesRegex(ValueError, 'Bound input bytes changed'):
                self.run_link('SYNTHETIC_link_tampered')
            self.assertFalse((self.folder / 'SYNTHETIC_link_tampered').exists())
        finally:
            target.write_bytes(original)

    def test_changed_join_map_rejects_without_output(self):
        target = self.fixture['packet'] / 'private/join_map.json'
        original = target.read_bytes()
        try:
            target.write_bytes(original.replace(b'"O1": "C"', b'"O1": "D"', 1))
            with self.assertRaisesRegex(ValueError, 'Bound input bytes changed'):
                self.run_link('SYNTHETIC_link_map')
            self.assertFalse((self.folder / 'SYNTHETIC_link_map').exists())
        finally:
            target.write_bytes(original)


class InitialAgreementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='SYNTHETIC_agreement_not_research_', dir=Path(__file__).resolve().parent)
        cls.folder = Path(cls.temp.name)
        cls.fixture = make_linked_fixture(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_agreement(self, name):
        return linkage.run_initial_agreement(self.fixture['workspace'], self.folder / name, packet=self.fixture['packet'], data_root=self.fixture['data_root'])

    def test_agreement_basis_links_and_discloses_deviation(self):
        result = self.run_agreement('SYNTHETIC_agreement_once')
        self.assertEqual((result['items'], result['label_basis']), (198, 'frozen_initial_pair_agreement_without_signed_final_resolution'))
        receipt = json.loads((self.folder / 'SYNTHETIC_agreement_once' / 'linkage_receipt.json').read_text(encoding='utf-8'))
        basis = receipt['label_basis']
        self.assertFalse(basis['signed_final_resolution_obtained'])
        self.assertEqual(basis['deviation_record']['sha256'], resolution.digest(linkage.DEVIATION))
        self.assertEqual(basis['candidate_ledger_sha256'], resolution.digest(self.fixture['workspace'] / 'candidate_ledger.json'))
        summary = json.loads((self.folder / 'SYNTHETIC_agreement_once' / 'finite_cohort_summary.json').read_text(encoding='utf-8'))
        self.assertEqual(summary['census']['change_ledger_entries'], 0)
        with self.assertRaises(ValueError):
            self.run_agreement('SYNTHETIC_agreement_once')

    def test_changed_candidate_ledger_rejects_without_output(self):
        target = self.fixture['workspace'] / 'candidate_ledger.json'
        original = target.read_bytes()
        try:
            target.write_bytes(original.replace(b'"world_label": "unknown"', b'"world_label": "false"', 1))
            with self.assertRaises(ValueError):
                self.run_agreement('SYNTHETIC_agreement_tampered')
            self.assertFalse((self.folder / 'SYNTHETIC_agreement_tampered').exists())
        finally:
            target.write_bytes(original)

    def test_changed_deviation_record_is_bound(self):
        other = self.folder / 'SYNTHETIC_other_deviation.md'
        other.write_text('SYNTHETIC deviation text', encoding='utf-8')
        linkage.run_initial_agreement(self.fixture['workspace'], self.folder / 'SYNTHETIC_agreement_other', packet=self.fixture['packet'], data_root=self.fixture['data_root'], deviation=other)
        receipt = json.loads((self.folder / 'SYNTHETIC_agreement_other' / 'linkage_receipt.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['label_basis']['deviation_record']['sha256'], resolution.digest(other))


class ActualWorkspaceGateTests(unittest.TestCase):
    def test_actual_workspace_without_final_freeze_rejects_before_any_read(self):
        absent = ROOT / 'latest/human_assessment/returns/SYNTHETIC_absent_final_freeze_for_gate_test'
        output = Path(__file__).resolve().parent / 'SYNTHETIC_never_created_output'
        self.assertFalse(absent.exists())
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('read before final freeze')), patch.object(Path, 'read_text', side_effect=AssertionError('read before final freeze')):
            with self.assertRaisesRegex(ValueError, 'completed final human freeze'):
                linkage.run(absent, output)
        self.assertFalse(output.exists())


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors), 'linkage_sha256': resolution.digest(CODE / 'linkage.py'), 'gate_sha256': resolution.digest(CODE / 'final_freeze_gate.py'), 'finite_cohort_sha256': resolution.digest(CODE / 'finite_cohort.py'), 'saved_verdicts_sha256': resolution.digest(CODE / 'saved_verdicts.py'), 'resolution_sha256': resolution.digest(CODE / 'resolution.py'), 'test_sha256': resolution.digest(Path(__file__)), 'synthetic_only': True, 'empirical_outcomes_private_map_or_final_labels_read': False, 'actual_final_human_freeze_exists': False, 'deviation_sha256': resolution.digest(linkage.DEVIATION)}
    with open(Path(__file__).with_name('linkage_test_results_v2.json'), 'x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
    print(json.dumps(report, indent=2))
