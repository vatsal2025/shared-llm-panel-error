import argparse
from copy import deepcopy
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PLAN = HERE / 'analysis_plan.md'
AMENDMENT = HERE / 'access_window_amendment_2026_10_24.md'
BASE = HERE / 'adjudication.py'
ACCESS = HERE / 'access_window.py'
LEDGER_SCHEMA = 'human-final-resolution-ledger-v1'
RECORD_SCHEMA = 'human-resolution-adoption-record-v2-personal-review-dates'
PREPARATION_SCHEMA = 'human-resolution-preparation-v1'
FREEZE_SCHEMA = 'human-final-resolution-freeze-v1'
SLOTS = ('reviewer_a', 'reviewer_b')
OPTIONS = ('O1', 'O2', 'O3', 'O4')
ATTESTATIONS = ('human_resolution', 'qualified_for_assigned_items_with_limits_recorded', 'no_ai_deciding_final_labels', 'personally_reviewed_assigned_items_and_evidence', 'independent_of_original_item_generation', 'independent_of_model_evaluations', 'did_not_view_hidden_outcomes', 'did_not_adjust_labels_for_favorable_results', 'uncertainty_and_evidence_limits_preserved')
ASSESSMENT_CONTEXT = ('relevant_time_or_scope', 'passage_question_disposition', 'world_question_disposition', 'question_ambiguity_or_qualification')
REVIEW_TEXT_FIELDS = ('expertise_and_limits_for_items', 'common_proposal_adoption_reason')
REVIEW_CHECK_FIELDS = ('reviewed_both_initial_assessments_and_evidence', 'reviewed_semantic_risk_flags_and_source_limits', 'checked_all_retained_decisive_passage_evidence', 'checked_all_retained_decisive_world_evidence_or_derivations', 'all_final_labels_dispositions_rationales_and_uncertainty_adopted')
LIMITATION = 'Software checks structure, file bindings and recorded human declarations; it does not authenticate people, expertise, independence, inspections, source quality or factual truth. No outcomes are loaded.'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def object_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def exact_date(value, name):
    require(isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) is not None, name + ': use an exact YYYY-MM-DD calendar date')
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(name + ': invalid calendar date') from None


def write_new(path, value):
    with Path(path).open('xb') as stream:
        stream.write(encoded(value))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def workspace_path(path):
    result = Path(path).resolve()
    require(result.is_relative_to(ROOT.resolve()), 'Resolution files must remain within the workspace')
    return result


def local_path(folder, relative):
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute(), 'Use a relative artifact path')
    result = (Path(folder) / relative).resolve()
    require(result.is_relative_to(Path(folder).resolve()), 'Artifact path escapes its inventory')
    return result


def bound(path):
    return {'sha256': digest(path), 'bytes': Path(path).stat().st_size}


def verify_file(path, expected):
    require(isinstance(expected, dict) and set(expected) == {'sha256', 'bytes'}, 'Invalid file binding')
    require(Path(path).is_file() and bound(path) == expected, 'Artifact binding changed: ' + str(path))


def verify_frozen_initials(freeze_dir, packet_dir):
    freeze = workspace_path(freeze_dir)
    packet = workspace_path(packet_dir)
    receipt_path = freeze / 'freeze_receipt.json'
    receipt = read(receipt_path)
    require(receipt.get('schema') == 'independent-human-initial-freeze-access-window-v1', 'A valid documented access-window initial-pair freeze is required')
    require(receipt.get('adjudication_or_outcome_join_completed') is False, 'Initial freeze cannot already claim final adjudication or outcome linkage')
    require(receipt.get('base_validator_sha256') == digest(BASE), 'Original validator differs from initial freeze')
    require(receipt.get('access_window_validator_sha256') == digest(ACCESS), 'Access-window validator differs from initial freeze')
    require(receipt.get('amendment_sha256') == digest(AMENDMENT), 'Access-window amendment differs from initial freeze')
    manifest_path = packet / 'manifest.json'
    require(receipt.get('packet_manifest_sha256') == digest(manifest_path), 'Original packet manifest binding changed')
    manifest = read(manifest_path)
    plan_bindings = [entry for name, entry in manifest['files'].items() if name.replace('\\', '/') == 'private/analysis_plan.md']
    require(len(plan_bindings) == 1 and plan_bindings[0]['sha256'] == digest(PLAN), 'The original frozen packet must bind this analysis plan')
    require(set(receipt.get('files', {})) == {slot + '.json' for slot in SLOTS}, 'Initial freeze must contain exactly both assessor files')
    adapter = load_module('_resolution_access', ACCESS)
    forms = {}
    checks = {}
    sources = {'initial_freeze_receipt': receipt_path, 'packet_manifest': manifest_path, 'analysis_plan': PLAN, 'access_window_amendment': AMENDMENT, 'base_validator': BASE, 'access_window_validator': ACCESS, 'resolution_validator': Path(__file__)}
    for slot in SLOTS:
        path = freeze / (slot + '.json')
        verify_file(path, receipt['files'][path.name])
        forms[slot] = read(path)
        require(forms[slot].get('reviewer_slot') == slot and forms[slot].get('packet_id') == receipt['packet_id'], 'Initial reviewer or packet binding differs')
        template_path = packet / slot / 'form.json'
        verify_file(template_path, manifest['files'][slot + '/form.json'])
        checks[slot] = adapter.validate_form(forms[slot], read(template_path))
        require(len(forms[slot]['items']) == 198, 'The complete 198-item census is required')
        sources[slot + '_initial'] = path
        sources[slot + '_template'] = template_path
    require(forms[SLOTS[0]]['credentials']['human_name'].strip().casefold() != forms[SLOTS[1]]['credentials']['human_name'].strip().casefold(), 'Initial assessors must be distinct')
    for item_a, item_b in zip(forms[SLOTS[0]]['items'], forms[SLOTS[1]]['items']):
        require({k: v for k, v in item_a.items() if k != 'assessment'} == {k: v for k, v in item_b.items() if k != 'assessment'}, 'Both initial assessments must bind the same ordered neutral items and options')
    required = {slot + suffix for slot in SLOTS for suffix in ('_initial_raw', '_followup_raw', '_import_provenance', '_evidence_provenance')} | {'coordinator_clarification_001', 'coordinator_clarification_002', 'independent_import_check'}
    require(required.issubset(receipt.get('provenance', {})), 'Initial raw returns and complete intake provenance must be preserved')
    for name, binding in receipt['provenance'].items():
        require(set(binding) == {'path', 'sha256'}, 'Invalid initial provenance binding')
        path = workspace_path(ROOT / binding['path'])
        require(path.is_file() and digest(path) == binding['sha256'], 'Initial provenance changed: ' + name)
        sources['provenance_' + name] = path
    independent = read(sources['provenance_independent_import_check'])
    require(independent.get('status') == 'PASS' and independent.get('access_window_validator_sha256') == digest(ACCESS) and independent.get('amendment_sha256') == digest(AMENDMENT), 'Initial independent review is incomplete or stale')
    for slot in SLOTS:
        require(independent.get('forms', {}).get(slot, {}).get('sha256') == digest(sources[slot + '_initial']), 'Independent check does not bind the frozen initial bytes')
    clarification = read(sources['provenance_coordinator_clarification_002'])
    for slot in SLOTS:
        context = clarification['contextual_interpretation'][slot]
        require(context['named_assessor'] == forms[slot]['credentials']['human_name'], 'Inspection confirmation names a different initial assessor')
        require(context['personally_inspected_reported_by_coordinator'] is True, 'Actual coordinator inspection report missing')
        require(context['access_window_start'] + '/' + context['access_window_end'] == adapter.ALLOWED_WINDOW, 'Inspection window differs from its amendment')
    return {'forms': forms, 'receipt': receipt, 'sources': sources, 'checks': checks}


def assessment_content(assessment):
    return {key: deepcopy(assessment[key]) for key in (*ASSESSMENT_CONTEXT, 'options')}


def comparisons(forms):
    items = []
    for item_a, item_b in zip(forms[SLOTS[0]]['items'], forms[SLOTS[1]]['items']):
        initial = {SLOTS[0]: assessment_content(item_a['assessment']), SLOTS[1]: assessment_content(item_b['assessment'])}
        proposed = deepcopy(initial[SLOTS[0]])
        conflicts = []
        fields = [target + '_question_disposition' for target in ('passage', 'world')]
        fields += ['options.' + option + '.' + target + '_label' for option in OPTIONS for target in ('passage', 'world')]
        for field in fields:
            a, b = get_field(initial[SLOTS[0]], field), get_field(initial[SLOTS[1]], field)
            if a != b:
                set_field(proposed, field, 'pending')
                conflicts.append({'field': field, SLOTS[0]: a, SLOTS[1]: b})
        items.append({'item_id': item_a['item_id'], 'initial_assessments': initial, 'proposed_assessment': proposed, 'label_or_disposition_conflicts': conflicts, 'common_proposals_are_human_adoption_pending': True})
    return items


def get_field(value, field):
    for key in field.split('.'):
        value = value[key]
    return value


def set_field(value, field, replacement):
    parts = field.split('.')
    for key in parts[:-1]:
        value = value[key]
    value[parts[-1]] = replacement


def fields(assessment):
    return list(ASSESSMENT_CONTEXT) + ['options.' + option + '.' + key for option in OPTIONS for key in assessment['options'][option]]


def initial_bindings(forms, sources):
    return {'packet_id': forms[SLOTS[0]]['packet_id'], 'initial_freeze_receipt_sha256': digest(sources['initial_freeze_receipt']), 'initial_sha256': {slot: digest(sources[slot + '_initial']) for slot in SLOTS}, 'analysis_plan_sha256': digest(PLAN), 'access_window_amendment_sha256': digest(AMENDMENT)}


def review_flags(forms, sources):
    flags = []
    for slot, form in forms.items():
        for number, item in enumerate(form['items'], 1):
            context = {'reviewer_slot': slot, 'number': number, 'item_id': item['item_id']}
            note = item['assessment']['question_ambiguity_or_qualification']
            if note.strip().casefold() not in {'none', 'none identified', 'no ambiguity identified', 'no ambiguity identified.'}:
                flags.append({**context, 'kind': 'recorded_question_qualification', 'literal': note})
            if item['source']['historical_revision_verified'] is not True:
                flags.append({**context, 'kind': 'cached_passage_historical_revision_unverified', 'literal': 'Cached passage hash authenticates text bytes; historical revision is not verified.'})
            for option, assessment in item['assessment']['options'].items():
                if assessment['world_label'] not in {'true', 'false'}:
                    continue
                for index, evidence in enumerate(assessment['external_evidence']):
                    target = {**context, 'option': option, 'external_evidence_index': index}
                    urls = re.findall(r'https?://[^\s;]+', evidence['locator'])
                    if any('wikipedia.org' in urlsplit(url).netloc.casefold() for url in urls):
                        flags.append({**target, 'kind': 'wikipedia_or_tertiary_source_requires_quality_review', 'literal': evidence['locator']})
                    title = item['source']['title'].replace('_', ' ').strip().casefold()
                    if any(unquote(urlsplit(url).path.rsplit('/', 1)[-1]).replace('_', ' ').strip().casefold() == title for url in urls):
                        flags.append({**target, 'kind': 'source_page_title_matches_generating_title_possible_circularity', 'literal': evidence['locator']})
                    if re.search(r'unknown|unverif|not verif|not confirm|unavailable|not establish', evidence['historical_availability'], re.I):
                        flags.append({**target, 'kind': 'historical_availability_uncertain', 'literal': evidence['historical_availability']})
                if re.search(r'no independent|missing independent|not independently|no source|none found|unverified', assessment['world_rationale'], re.I):
                    flags.append({**context, 'option': option, 'kind': 'recorded_source_limit_needs_review', 'literal': assessment['world_rationale']})
        provenance = read(sources['provenance_' + slot + '_evidence_provenance'])
        for record in provenance.get('records', []):
            normalization = record.get('record_reference_normalization')
            if normalization:
                flags.append({'reviewer_slot': slot, 'kind': 'specific_record_locator_only_no_verbatim_quote_supplied', 'source_id': record['source_id'], 'installed_targets': record['installed_targets'], 'literal_record': normalization})
            if record.get('parser_flags') and record.get('installed_targets'):
                flags.append({'reviewer_slot': slot, 'kind': 'supplied_source_metadata_parser_qualifications', 'source_id': record['source_id'], 'installed_targets': record['installed_targets'], 'literal_flags': record['parser_flags']})
    return {'schema': 'human-resolution-semantic-review-flags-v1', 'flags': flags, 'counts': dict(sorted(Counter(flag['kind'] for flag in flags).items())), 'mechanical_review_prompts_only': True, 'human_truth_decisions_created': False, 'instructions': 'These mechanically selected provenance/source limitations require human review. They are neither findings of factual error nor permission to retain decisive labels without inspecting their support. Both initial trails and original qualifications remain preserved.'}


def prepare(freeze_dir, packet_dir, output):
    checked = verify_frozen_initials(freeze_dir, packet_dir)
    forms, sources = checked['forms'], checked['sources']
    evidence = comparisons(forms)
    flags = review_flags(forms, sources)
    bindings = initial_bindings(forms, sources)
    ledger = {'schema': LEDGER_SCHEMA, 'bindings': bindings, 'items': []}
    for item, view in zip(forms[SLOTS[0]]['items'], evidence):
        ledger['items'].append({**{key: deepcopy(value) for key, value in item.items() if key != 'assessment'}, 'assessment': view['proposed_assessment']})
    output = workspace_path(output)
    require(not output.exists(), 'Preserve existing resolution workspaces; output already exists')
    source_bytes = {name: path.read_bytes() for name, path in sources.items()}
    output.mkdir(parents=True)
    (output / 'artifacts').mkdir()
    inventory = {}
    for index, (name, path) in enumerate(sorted(sources.items()), 1):
        relative = 'artifacts/' + f'{index:03d}_' + name + path.suffix
        target = output / relative
        with target.open('xb') as stream:
            stream.write(source_bytes[name])
        inventory[name] = {'path': relative, **bound(target)}
    write_new(output / 'initial_comparison_and_evidence.json', {'schema': 'initial-human-resolution-comparison-v1', 'bindings': bindings, 'items': evidence, 'label_agreement_is_not_truth_verification': True})
    write_new(output / 'candidate_ledger.json', ledger)
    write_new(output / 'semantic_review_flags.json', flags)
    manifest = {'schema': PREPARATION_SCHEMA, 'status': 'PENDING_HUMAN_RESOLUTION_AND_ADOPTION', 'prepared_at_utc': datetime.now(timezone.utc).isoformat(), 'bindings': bindings, 'artifacts': inventory, 'comparison': {'path': 'initial_comparison_and_evidence.json', **bound(output / 'initial_comparison_and_evidence.json')}, 'review_flags': {'path': 'semantic_review_flags.json', **bound(output / 'semantic_review_flags.json')}, 'prepared_ledger': {'path': 'candidate_ledger.json', **bound(output / 'candidate_ledger.json')}, 'conflicting_fields': sum(len(item['label_or_disposition_conflicts']) for item in evidence), 'human_adoption_completed': False, 'outcomes_loaded': False, 'limitation': LIMITATION}
    write_new(output / 'preparation_manifest.json', manifest)
    write_new(output / 'adoption_record_to_complete.json', adoption_template(output, output / 'candidate_ledger.json'))
    return {'status': manifest['status'], 'items': 198, 'options': 792, 'conflicting_fields': manifest['conflicting_fields'], 'candidate_ledger_sha256': digest(output / 'candidate_ledger.json'), 'human_adoption_completed': False}


def load_preparation(folder):
    folder = workspace_path(folder)
    manifest = read(folder / 'preparation_manifest.json')
    require(manifest.get('schema') == PREPARATION_SCHEMA, 'Unsupported resolution preparation')
    require(manifest.get('status') == 'PENDING_HUMAN_RESOLUTION_AND_ADOPTION' and manifest.get('human_adoption_completed') is False and manifest.get('outcomes_loaded') is False, 'Preparation must not claim signed adoption or loaded outcomes')
    for name, binding in manifest['artifacts'].items():
        require(set(binding) == {'path', 'sha256', 'bytes'}, 'Invalid preserved artifact binding')
        verify_file(local_path(folder, binding['path']), {key: binding[key] for key in ('sha256', 'bytes')})
    required = {'initial_freeze_receipt', 'analysis_plan', 'base_validator', 'access_window_validator', 'resolution_validator', 'access_window_amendment', 'packet_manifest'} | {slot + suffix for slot in SLOTS for suffix in ('_initial', '_template')} | {'provenance_' + slot + suffix for slot in SLOTS for suffix in ('_initial_raw', '_followup_raw', '_import_provenance', '_evidence_provenance')} | {'provenance_coordinator_clarification_001', 'provenance_coordinator_clarification_002', 'provenance_independent_import_check'}
    require(required.issubset(manifest['artifacts']), 'Preserved provenance inventory is incomplete')
    for name, current in [('analysis_plan', PLAN), ('access_window_amendment', AMENDMENT), ('base_validator', BASE), ('access_window_validator', ACCESS), ('resolution_validator', Path(__file__))]:
        require(manifest['artifacts'][name]['sha256'] == digest(current), 'Resolution code or frozen plan changed; prepare a new reviewed workspace: ' + name)
    for role in ('comparison', 'prepared_ledger', 'review_flags'):
        binding = manifest[role]
        verify_file(local_path(folder, binding['path']), {key: binding[key] for key in ('sha256', 'bytes')})
    forms = {slot: read(local_path(folder, manifest['artifacts'][slot + '_initial']['path'])) for slot in SLOTS}
    receipt = read(local_path(folder, manifest['artifacts']['initial_freeze_receipt']['path']))
    require(receipt.get('schema') == 'independent-human-initial-freeze-access-window-v1' and receipt.get('adjudication_or_outcome_join_completed') is False, 'Preserved initial freeze is invalid')
    require(receipt['files'] == {slot + '.json': {key: manifest['artifacts'][slot + '_initial'][key] for key in ('sha256', 'bytes')} for slot in SLOTS}, 'Preserved initial bytes differ from their receipt')
    require(receipt['base_validator_sha256'] == digest(BASE) and receipt['access_window_validator_sha256'] == digest(ACCESS) and receipt['amendment_sha256'] == digest(AMENDMENT), 'Initial receipt validator/amendment binding changed')
    require(receipt['packet_manifest_sha256'] == manifest['artifacts']['packet_manifest']['sha256'], 'Preserved packet manifest differs from initial freeze')
    packet_manifest = read(local_path(folder, manifest['artifacts']['packet_manifest']['path']))
    require(packet_manifest['files']['private/analysis_plan.md']['sha256'] == digest(PLAN), 'Original packet does not bind this plan')
    for slot in SLOTS:
        template_binding = manifest['artifacts'][slot + '_template']
        require({key: template_binding[key] for key in ('sha256', 'bytes')} == packet_manifest['files'][slot + '/form.json'], 'Preserved template differs from packet')
        template = read(local_path(folder, template_binding['path']))
        load_module('_resolution_recheck_access', ACCESS).validate_form(forms[slot], template)
    for name, binding in receipt['provenance'].items():
        require(manifest['artifacts'].get('provenance_' + name, {}).get('sha256') == binding['sha256'], 'Preserved raw/provenance binding differs from initial receipt')
    sources = {name: local_path(folder, value['path']) for name, value in manifest['artifacts'].items()}
    require(manifest['bindings'] == initial_bindings(forms, sources), 'Preparation initial/plan bindings differ')
    comparison = read(local_path(folder, manifest['comparison']['path']))
    require(comparison['bindings'] == manifest['bindings'] and comparison['items'] == comparisons(forms), 'Initial comparisons or evidence trails were changed')
    require(read(local_path(folder, manifest['review_flags']['path'])) == review_flags(forms, sources), 'Semantic review flags or their original provenance were changed')
    require(len(forms[SLOTS[0]]['items']) == 198 and len(forms[SLOTS[1]]['items']) == 198, 'The complete fixed census is required')
    return {'folder': folder, 'manifest': manifest, 'forms': forms, 'comparison': comparison, 'resolution_date_floor': max(datetime.fromisoformat(receipt['frozen_at_utc']).date(), datetime.fromisoformat(manifest['prepared_at_utc']).date())}


def verify_additional_artifacts(artifacts):
    require(isinstance(artifacts, dict), 'Additional evidence must be an artifact inventory')
    for name, binding in artifacts.items():
        require(re.fullmatch(r'[A-Za-z0-9_-]+', name) is not None, 'Invalid additional evidence ID')
        require(set(binding) == {'path', 'sha256', 'bytes'}, 'Incomplete additional evidence binding')
        verify_file(workspace_path(ROOT / binding['path']), {key: binding[key] for key in ('sha256', 'bytes')})


def adoption_bindings(prepared, ledger_path, artifacts):
    verify_additional_artifacts(artifacts)
    return {**prepared['manifest']['bindings'], 'preparation_manifest_sha256': digest(prepared['folder'] / 'preparation_manifest.json'), 'candidate_ledger_sha256': digest(ledger_path), 'preserved_evidence_inventory_sha256': object_hash(prepared['manifest']['artifacts']), 'additional_evidence_inventory_sha256': object_hash(artifacts), 'resolution_validator_sha256': digest(Path(__file__))}


def aggregate_personal_reviews(reviews, resolvers):
    ordered = sorted(reviews, key=lambda review: review['resolver_id'])
    return {'reviewed_on': max(review['reviewed_on'] for review in ordered), **{field: '\n\n'.join('Resolver ' + review['resolver_id'] + ' (' + resolvers[review['resolver_id']]['human_name'] + '):\n' + review[field] for review in ordered) for field in REVIEW_TEXT_FIELDS}, **{field: all(review[field] is True for review in ordered) for field in REVIEW_CHECK_FIELDS}}


def adoption_template(folder, ledger_path, additional_artifacts=None):
    prepared = load_preparation(folder)
    artifacts = additional_artifacts or {}
    ledger = read(ledger_path)
    check_ledger(ledger, prepared, completed=False)
    return {'schema': RECORD_SCHEMA, 'bindings': adoption_bindings(prepared, ledger_path, artifacts), 'arrangement': '', 'coordinator_outcome_exposure_and_role': '', 'resolvers': [], 'coverage_groups': [{'coverage_id': 'all_items', 'item_ids': [item['item_id'] for item in ledger['items']], 'resolver_ids': [], 'reviewed_on': '', 'expertise_and_limits_for_items': '', 'common_proposal_adoption_reason': '', 'reviewed_both_initial_assessments_and_evidence': False, 'reviewed_semantic_risk_flags_and_source_limits': False, 'checked_all_retained_decisive_passage_evidence': False, 'checked_all_retained_decisive_world_evidence_or_derivations': False, 'all_final_labels_dispositions_rationales_and_uncertainty_adopted': False, 'per_resolver_reviews': []}], 'change_reasons': [], 'additional_evidence_artifacts': artifacts, 'new_evidence_links': [], 'instructions': 'The exact bound ledger is a proposal until real humans adopt it. Each listed coverage group covers all four options, both passage/world targets, question dispositions, rationales, evidence and uncertainty for its explicitly listed items. Each person completes a per_resolver_reviews entry with resolver_id, their actual reviewed_on date, expertise_and_limits_for_items, common_proposal_adoption_reason and all five review checks. A positive evidence check applies to every retained decisive judgment in that scope. Inspect both original evidence trails and the bound semantic risk/source-limits list; agreement alone is not verification. Preserve unknown/ambiguous judgments when unresolved. Common unchanged proposals copy Reviewer A explanations/evidence and retain both initial trails. Any change from that proposal, including a pending conflict becoming unknown, requires its own change_reasons entry. No AI may decide final labels. Resolver roles are initial_reviewer_a, initial_reviewer_b or independent_resolver. Original assessors jointly document resolution, but may review/sign the same unchanged ledger on different dates. The group date is the latest personal review date; grouped text preserves each literal narrative with attribution, and grouped checks are true only when every responsible person confirms them. Each signature must be on/after that signer\'s own review date. Add each resolver with resolver_id, human_name, role, qualification_or_affiliation, expertise_and_limits, conflicts_or_prior_exposure, other_initial_assessments_viewed (the explicit list [reviewer_a, reviewer_b]), hidden_outcome_exposure, signed_name, signed_on and every required attestation. Sign only the exact ledger hash shown. A changed ledger requires a new bound adoption record. Review dates must be exact calendar dates on/after preparation/freeze; date granularity cannot verify within-day ordering.', 'required_resolver_attestations': list(ATTESTATIONS)}


def check_ledger(ledger, prepared, completed=True, groups=None):
    require(set(ledger) == {'schema', 'bindings', 'items'} and ledger['schema'] == LEDGER_SCHEMA, 'Unexpected final ledger schema/fields')
    require(ledger['bindings'] == prepared['manifest']['bindings'], 'Final ledger initial/plan bindings differ')
    originals = prepared['forms'][SLOTS[0]]['items']
    require(isinstance(ledger['items'], list) and len(ledger['items']) == 198, 'All 198 final items are required')
    require([item['item_id'] for item in ledger['items']] == [item['item_id'] for item in originals], 'Final item inventory/order changed')
    validator = load_module('_resolution_base_assessment', BASE)
    original_date_check = validator.check_date

    def check_date(value, name):
        if isinstance(value, str) and '/' in value and name.endswith(' evidence access'):
            load_module('_resolution_window_check', ACCESS).validate_window(value)
        else:
            original_date_check(value, name)

    validator.check_date = check_date
    for item, original in zip(ledger['items'], originals):
        require(set(item) == set(original), 'Unexpected final item fields')
        require({key: value for key, value in item.items() if key != 'assessment'} == {key: value for key, value in original.items() if key != 'assessment'}, 'Final immutable question, passage or options changed')
        require(set(item['assessment']) == set(ASSESSMENT_CONTEXT) | {'options'}, 'Final assessment context fields differ')
        require(set(item['assessment']['options']) == set(OPTIONS), 'Every final option is required')
        for option in OPTIONS:
            require(set(item['assessment']['options'][option]) == set(validator.blank_assessment()['options'][option]), 'Unexpected final option fields')
        if completed:
            group = groups[item['item_id']] if groups else {'reviewed_on': '2000-01-01', 'expertise_and_limits_for_items': 'Structural check only; no human identity assertion'}
            assessment = {**deepcopy(item['assessment']), 'completed_on': group['reviewed_on'], 'assessor_expertise_for_item': group['expertise_and_limits_for_items']}
            validator.validate_assessment(assessment, item)
            if groups:
                for option in assessment['options'].values():
                    for evidence in option['external_evidence']:
                        accessed = evidence['accessed_on']
                        last_access = accessed.split('/')[-1] if '/' in accessed else accessed
                        require(all(exact_date(last_access, 'Evidence access') <= exact_date(review['reviewed_on'], 'Personal human resolution review') for review in group['per_resolver_reviews']), 'Evidence access postdates a responsible human resolution review')
    return {'items': 198, 'options': 792, 'completed_structural_labels': completed}


def validate_record(record, prepared, ledger_path):
    template = adoption_template(prepared['folder'], ledger_path, record.get('additional_evidence_artifacts', {}))
    require(set(record) == set(template), 'Unexpected or missing human adoption record fields')
    require(record['schema'] == RECORD_SCHEMA and record['bindings'] == template['bindings'], 'Human adoption must bind the exact concrete ledger, evidence and initial records')
    require(record['instructions'] == template['instructions'] and record['required_resolver_attestations'] == list(ATTESTATIONS), 'Human adoption instructions or attestations changed')
    base = load_module('_resolution_credential_check', BASE)
    nonempty = base.nonempty
    require(record['arrangement'] in {'joint_original_assessors', 'independent_resolver', 'mixed_specialist_team'}, 'Disclose the actual human resolution arrangement')
    require(nonempty(record['coordinator_outcome_exposure_and_role']), 'Disclose coordinator outcome exposure and actual role')
    require(isinstance(record['resolvers'], list) and record['resolvers'], 'Identified human resolvers are required')
    resolver_keys = {'resolver_id', 'human_name', 'role', 'qualification_or_affiliation', 'expertise_and_limits', 'conflicts_or_prior_exposure', 'other_initial_assessments_viewed', 'hidden_outcome_exposure', 'signed_name', 'signed_on', 'attestations'}
    resolvers = {}
    initial_names = {slot: prepared['forms'][slot]['credentials']['human_name'].strip().casefold() for slot in SLOTS}
    for resolver in record['resolvers']:
        require(set(resolver) == resolver_keys, 'Missing resolver identity, qualifications, actual exposure or signature fields')
        require(all(nonempty(resolver[key]) for key in resolver_keys - {'attestations', 'other_initial_assessments_viewed'}), 'Resolver fields must be explicitly completed')
        require(resolver['other_initial_assessments_viewed'] == list(SLOTS), 'Each responsible resolver must explicitly report reviewing both frozen initial assessments')
        require(resolver['resolver_id'] not in resolvers, 'Duplicate resolver ID')
        require(resolver['human_name'].strip() == resolver['signed_name'].strip(), 'Resolver signature and identity differ')
        require(exact_date(resolver['signed_on'], 'Resolution signature') >= prepared['resolution_date_floor'], 'Resolution signature predates the frozen/prepared ledger')
        require(resolver['role'] in {'initial_reviewer_a', 'initial_reviewer_b', 'independent_resolver'}, 'Unknown resolver role')
        name = resolver['human_name'].strip().casefold()
        if resolver['role'].startswith('initial_'):
            require(initial_names[resolver['role'][8:]] == name, 'Initial resolver role does not match frozen signer')
        else:
            require(name not in initial_names.values(), 'An initial assessor cannot declare a third-party role')
        require(set(resolver['attestations']) == set(ATTESTATIONS) and all(value is True for value in resolver['attestations'].values()), 'Actual scoped human attestations are required; no defaults are accepted')
        require(resolver['hidden_outcome_exposure'].strip().casefold() in {'none', 'none reported'}, 'Final truth resolvers must remain unexposed to hidden outcomes; record exposed coordinators separately')
        resolvers[resolver['resolver_id']] = resolver
    require(len({value['human_name'].strip().casefold() for value in resolvers.values()}) == len(resolvers), 'Each resolver identity must be distinct')
    roles = {resolver['role'] for resolver in resolvers.values()}
    if record['arrangement'] == 'joint_original_assessors':
        require(roles == {'initial_reviewer_a', 'initial_reviewer_b'}, 'Joint original resolution requires both original assessors')
    if record['arrangement'] == 'independent_resolver':
        require(roles == {'independent_resolver'}, 'Independent resolver arrangement contains an original assessor')
    group_keys = set(template['coverage_groups'][0])
    require(isinstance(record['coverage_groups'], list) and record['coverage_groups'], 'Explicit resolution coverage is required')
    groups = {}
    coverage_ids = set()
    used_resolvers = set()
    for group in record['coverage_groups']:
        require(set(group) == group_keys, 'Unexpected or incomplete coverage group fields')
        require(nonempty(group['coverage_id']) and group['coverage_id'] not in coverage_ids, 'Duplicate/empty coverage ID')
        coverage_ids.add(group['coverage_id'])
        require(isinstance(group['item_ids'], list) and group['item_ids'] and len(set(group['item_ids'])) == len(group['item_ids']), 'Coverage needs an explicit unique nonempty item list')
        require(isinstance(group['resolver_ids'], list) and group['resolver_ids'] and len(set(group['resolver_ids'])) == len(group['resolver_ids']) and set(group['resolver_ids']).issubset(resolvers), 'Unknown or duplicate responsible resolver')
        group_roles = {resolvers[ident]['role'] for ident in group['resolver_ids']}
        require(not (group_roles & {'initial_reviewer_a', 'initial_reviewer_b'}) or {'initial_reviewer_a', 'initial_reviewer_b'}.issubset(group_roles), 'Original assessors must jointly resolve their covered items')
        used_resolvers.update(group['resolver_ids'])
        reviews = group['per_resolver_reviews']
        require(isinstance(reviews, list) and len(reviews) == len(group['resolver_ids']), 'Each responsible resolver needs a personal review record')
        review_keys = {'resolver_id', 'reviewed_on', *REVIEW_TEXT_FIELDS, *REVIEW_CHECK_FIELDS}
        personal_ids = []
        for review in reviews:
            require(set(review) == review_keys and review['resolver_id'] in group['resolver_ids'], 'Invalid or unassigned personal review record')
            personal_ids.append(review['resolver_id'])
            reviewed = exact_date(review['reviewed_on'], 'Personal human resolution review')
            require(reviewed >= prepared['resolution_date_floor'], 'Personal resolution review predates the frozen/prepared ledger')
            require(exact_date(resolvers[review['resolver_id']]['signed_on'], 'Resolution signature') >= reviewed, 'A resolver signature predates that person\'s own review')
            require(all(nonempty(review[field]) for field in REVIEW_TEXT_FIELDS), 'Each person must give their own scoped expertise/limits and adoption rationale')
            require(all(type(review[field]) is bool for field in REVIEW_CHECK_FIELDS), 'Personal review checks must be explicit booleans')
            require(all(review[field] is True for field in ['reviewed_both_initial_assessments_and_evidence', 'reviewed_semantic_risk_flags_and_source_limits', 'all_final_labels_dispositions_rationales_and_uncertainty_adopted']), 'Each responsible human must explicitly confirm review, source limits and adoption')
        require(len(set(personal_ids)) == len(personal_ids) and set(personal_ids) == set(group['resolver_ids']), 'Personal review coverage must match every distinct assigned resolver')
        aggregate = aggregate_personal_reviews(reviews, resolvers)
        require(all(group[field] == value and type(group[field]) is type(value) for field, value in aggregate.items()), 'Joint coverage summaries must preserve attributed personal narratives, latest review date and all-person checks')
        for item_id in group['item_ids']:
            require(item_id not in groups, 'Overlapping human coverage groups are not allowed; put joint resolvers in one group')
            groups[item_id] = group
    ledger = read(ledger_path)
    require(set(groups) == {item['item_id'] for item in ledger['items']}, 'Human coverage must include exactly all 198 items')
    require(used_resolvers == set(resolvers), 'Every signer must have explicit responsibility')
    check_ledger(ledger, prepared, completed=True, groups=groups)
    for item in ledger['items']:
        group = groups[item['item_id']]
        if any(value['passage_label'] in {'supported', 'contradicted'} for value in item['assessment']['options'].values()):
            require(group['checked_all_retained_decisive_passage_evidence'] is True, 'Every retained decisive passage judgment requires a human evidence check')
        if any(value['world_label'] in {'true', 'false'} for value in item['assessment']['options'].values()):
            require(group['checked_all_retained_decisive_world_evidence_or_derivations'] is True, 'Every retained decisive world judgment requires a human evidence/derivation check')
    changes = build_changes(ledger, record, prepared, groups)
    check_new_evidence(ledger, record, prepared)
    return {'groups': groups, 'changes': changes, 'summary': {'items': 198, 'options': 792, 'responsible_humans': len(resolvers), 'coverage_groups': len(coverage_ids), 'changes_from_initial_assessments': len(changes), 'structural_validation': 'PASS', 'human_assertions_independently_authenticated': False, 'factual_truth_certified_by_software': False, 'outcomes_loaded': False, 'limitation': LIMITATION}}


def build_changes(ledger, record, prepared, groups):
    comparison = {item['item_id']: item for item in prepared['comparison']['items']}
    reasons = {}
    require(isinstance(record['change_reasons'], list), 'Change reasons must be explicit records')
    for entry in record['change_reasons']:
        require(set(entry) == {'item_id', 'field', 'reason'}, 'Invalid change reason fields')
        key = (entry['item_id'], entry['field'])
        require(key not in reasons and entry['item_id'] in comparison and entry['field'] in fields(comparison[entry['item_id']]['proposed_assessment']), 'Duplicate or unknown change reason target')
        require(isinstance(entry['reason'], str) and entry['reason'].strip(), 'A human reason is required for every changed proposal')
        reasons[key] = entry['reason']
    changed_proposals = set()
    changes = []
    for item in ledger['items']:
        ident = item['item_id']
        view = comparison[ident]
        for field in fields(item['assessment']):
            final = get_field(item['assessment'], field)
            proposed = get_field(view['proposed_assessment'], field)
            changed = final != proposed
            if changed:
                changed_proposals.add((ident, field))
                require((ident, field) in reasons, 'Changed proposal/conflict needs its own human reason: ' + ident + ' ' + field)
            reason = reasons.get((ident, field), groups[ident]['common_proposal_adoption_reason'])
            for slot in SLOTS:
                initial = get_field(view['initial_assessments'][slot], field)
                if initial != final:
                    changes.append({'item_id': ident, 'field': field, 'initial_reviewer_slot': slot, 'initial_value': deepcopy(initial), 'final_value': deepcopy(final), 'human_reason': reason, 'reason_scope': 'explicit_field_change' if changed else 'scoped_adoption_of_exact_common_proposal', 'responsible_resolver_ids': groups[ident]['resolver_ids'], 'reviewed_on': groups[ident]['reviewed_on'], 'reviewed_on_meaning': 'Derived latest personal review date for coverage completion; not a joint meeting date or a substitute for each person\'s actual date', 'personal_review_dates': {review['resolver_id']: review['reviewed_on'] for review in groups[ident]['per_resolver_reviews']}})
        for option in OPTIONS:
            for target in ('passage', 'world'):
                label_field = 'options.' + option + '.' + target + '_label'
                final_label = get_field(item['assessment'], label_field)
                original_a = get_field(view['initial_assessments'][SLOTS[0]], label_field)
                if final_label != original_a:
                    rationale_field = 'options.' + option + '.' + target + '_rationale'
                    require((ident, rationale_field) in reasons, 'A label differing from its proposed evidence rationale requires an explicit rationale review/change reason: ' + ident + ' ' + rationale_field)
    require(set(reasons).issubset(changed_proposals | {(item['item_id'], 'options.' + option + '.' + target + '_rationale') for item in ledger['items'] for option in OPTIONS for target in ('passage', 'world')}), 'Unrelated change reason target')
    return changes


def check_new_evidence(ledger, record, prepared):
    comparison = {item['item_id']: item for item in prepared['comparison']['items']}
    links = {}
    require(isinstance(record['new_evidence_links'], list), 'New evidence provenance must be a list')
    for link in record['new_evidence_links']:
        require(set(link) == {'item_id', 'option', 'evidence_index', 'artifact_ids'}, 'Invalid new evidence provenance fields')
        key = (link['item_id'], link['option'], link['evidence_index'])
        require(key not in links and isinstance(link['artifact_ids'], list) and link['artifact_ids'] and set(link['artifact_ids']).issubset(record['additional_evidence_artifacts']), 'New evidence needs unique preserved artifact links')
        links[key] = link
    used = set()
    for item in ledger['items']:
        for option in OPTIONS:
            old = [evidence for slot in SLOTS for evidence in comparison[item['item_id']]['initial_assessments'][slot]['options'][option]['external_evidence']]
            for index, evidence in enumerate(item['assessment']['options'][option]['external_evidence']):
                if evidence not in old:
                    key = (item['item_id'], option, index)
                    require(key in links, 'New or edited evidence requires an exact preserved source artifact binding')
                    used.add(key)
    require(set(links) == used, 'Evidence links must refer exactly to new/edited evidence records')


def validate(folder, ledger_path, record_path):
    prepared = load_preparation(folder)
    return validate_record(read(record_path), prepared, ledger_path)['summary']


def freeze_final(folder, ledger_path, record_path, output):
    prepared = load_preparation(folder)
    ledger_path, record_path = workspace_path(ledger_path), workspace_path(record_path)
    ledger_blob, record_blob = ledger_path.read_bytes(), record_path.read_bytes()
    record = json.loads(record_blob.decode('utf-8'))
    checked = validate_record(record, prepared, ledger_path)
    require(ledger_path.read_bytes() == ledger_blob and record_path.read_bytes() == record_blob, 'Resolution files changed during validation')
    output = workspace_path(output)
    require(not output.exists(), 'Preserve existing final freezes; output already exists')
    source_files = {'preparation_manifest.json': prepared['folder'] / 'preparation_manifest.json'}
    expected_files = {'preparation_manifest.json': {'sha256': record['bindings']['preparation_manifest_sha256'], 'bytes': len(encoded(prepared['manifest']))}}
    for role in ('comparison', 'prepared_ledger', 'review_flags'):
        binding = prepared['manifest'][role]
        source_files[binding['path']] = local_path(prepared['folder'], binding['path'])
        expected_files[binding['path']] = {key: binding[key] for key in ('sha256', 'bytes')}
    for binding in prepared['manifest']['artifacts'].values():
        source_files[binding['path']] = local_path(prepared['folder'], binding['path'])
        expected_files[binding['path']] = {key: binding[key] for key in ('sha256', 'bytes')}
    extra_inventory = {}
    for index, (name, binding) in enumerate(sorted(record['additional_evidence_artifacts'].items()), 1):
        path = workspace_path(ROOT / binding['path'])
        relative = 'additional_evidence/' + f'{index:03d}_' + name + path.suffix
        source_files[relative] = path
        expected_files[relative] = {key: binding[key] for key in ('sha256', 'bytes')}
        extra_inventory[name] = {'path': relative, 'sha256': binding['sha256'], 'bytes': binding['bytes']}
    blobs = {relative: path.read_bytes() for relative, path in source_files.items()}
    for relative, blob in blobs.items():
        require({'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)} == expected_files[relative], 'A bound artifact changed during final validation/capture: ' + relative)
    require(ledger_path.read_bytes() == ledger_blob and record_path.read_bytes() == record_blob, 'Signed ledger or resolution record changed during evidence capture')
    output.mkdir(parents=True)
    files = {}
    for relative, blob in {**blobs, 'final_ledger.json': ledger_blob, 'signed_resolution_record.json': record_blob, 'change_ledger.json': encoded({'schema': 'human-resolution-change-ledger-v1', 'initial_sha256': prepared['manifest']['bindings']['initial_sha256'], 'final_ledger_sha256': hashlib.sha256(ledger_blob).hexdigest(), 'signed_resolution_record_sha256': hashlib.sha256(record_blob).hexdigest(), 'changes': checked['changes']})}.items():
        target = local_path(output, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(blob)
        files[relative] = bound(target)
    receipt = {'schema': FREEZE_SCHEMA, 'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'bindings': record['bindings'], 'files': files, 'additional_evidence_artifacts': extra_inventory, 'validation': checked['summary'], 'human_adoption_recorded': True, 'outcomes_linked': False, 'limitation': LIMITATION}
    write_new(output / 'final_freeze_receipt.json', receipt)
    return {'status': 'FINAL_HUMAN_LEDGER_FROZEN', 'final_ledger_sha256': files['final_ledger.json']['sha256'], 'signed_resolution_record_sha256': files['signed_resolution_record.json']['sha256'], 'receipt_sha256': digest(output / 'final_freeze_receipt.json'), 'outcomes_linked': False}


def main():
    parser = argparse.ArgumentParser(description='Prepare, validate and freeze human resolution without loading study outcomes or deciding truth.')
    sub = parser.add_subparsers(dest='command', required=True)
    prepare_parser = sub.add_parser('prepare')
    for name in ('initial_freeze', 'packet', 'output'):
        prepare_parser.add_argument(name)
    template_parser = sub.add_parser('signature-template')
    for name in ('workspace', 'ledger', 'output'):
        template_parser.add_argument(name)
    template_parser.add_argument('--additional-evidence')
    for command in ('validate', 'freeze'):
        command_parser = sub.add_parser(command)
        for name in ('workspace', 'ledger', 'record'):
            command_parser.add_argument(name)
        if command == 'freeze':
            command_parser.add_argument('output')
    args = parser.parse_args()
    if args.command == 'prepare':
        result = prepare(args.initial_freeze, args.packet, args.output)
    elif args.command == 'signature-template':
        artifacts = read(args.additional_evidence) if args.additional_evidence else {}
        write_new(workspace_path(args.output), adoption_template(args.workspace, args.ledger, artifacts))
        result = {'status': 'UNSIGNED_TEMPLATE_ONLY', 'path': args.output}
    elif args.command == 'validate':
        result = validate(args.workspace, args.ledger, args.record)
    else:
        result = freeze_final(args.workspace, args.ledger, args.record, args.output)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
