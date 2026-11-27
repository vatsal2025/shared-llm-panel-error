from copy import deepcopy
from datetime import date, datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).with_name('adjudication.py')
AMENDMENT = Path(__file__).with_name('access_window_amendment_2026_10_24.md')
SCHEMA = 'independent-human-adjudication-form-v2-access-window'
INSTRUCTIONS_VERSION = '1+source-access-window-2026-10-24'
ALLOWED_WINDOW = '2026-10-23/2026-10-24'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_new(path, value):
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def validate_window(value):
    require(value == ALLOWED_WINDOW, 'Only the explicitly reported source-access window is authorized by this amendment')
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}/\d{4}-\d{2}-\d{2}', value) is not None, 'Use a complete ISO source-access date interval')
    start, end = (date.fromisoformat(part) for part in value.split('/'))
    require(start <= end, 'Source-access window is reversed')
    return {'start': start.isoformat(), 'end': end.isoformat(), 'exact_per_source_day_recorded': False}


def original_module():
    spec = importlib.util.spec_from_file_location('_original_adjudication_access_window_instance', BASE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_form(form, original_template):
    require(form.get('schema') == SCHEMA, 'Use the explicit access-window extension schema')
    require(form.get('instructions_version') == INSTRUCTIONS_VERSION, 'Access-window instruction binding differs')
    module = original_module()
    module.validate_form(original_template, original_template, completed=False)
    original_date_check = module.check_date
    used_windows = []

    def check_date(value, name):
        if isinstance(value, str) and '/' in value and name.endswith(' evidence access'):
            used_windows.append(validate_window(value))
        else:
            original_date_check(value, name)

    module.check_date = check_date
    check_form = deepcopy(form)
    check_form['schema'] = original_template['schema']
    check_form['instructions_version'] = original_template['instructions_version']
    checked = module.validate_form(check_form, original_template, completed=True)
    return {'validator': SCHEMA, 'base_validator_sha256': digest(BASE), 'amendment_sha256': digest(AMENDMENT), 'original_exact_day_mode_pass_claimed': False, 'base_non_date_validation': checked, 'source_access_window_records': len(used_windows), 'source_access_window': validate_window(ALLOWED_WINDOW) if used_windows else None, 'completed': True, 'limitation': 'Structural and declaration validation does not authenticate humans, inspections, source quality, or factual truth.'}


def extend_schema(form):
    result = deepcopy(form)
    require(result['schema'] == 'independent-human-adjudication-form-v1', 'Unexpected original form schema')
    require(result['instructions_version'] == '1', 'Unexpected original instruction version')
    result['schema'] = SCHEMA
    result['instructions_version'] = INSTRUCTIONS_VERSION
    return result


def freeze_pair(form_a_path, form_b_path, packet_path, output, bindings):
    packet = Path(packet_path)
    manifest_path = packet / 'manifest.json'
    manifest = read(manifest_path)
    for relative, binding in manifest['files'].items():
        path = packet / relative
        require(path.is_file() and digest(path) == binding['sha256'] and path.stat().st_size == binding['bytes'], 'Original packet binding changed: ' + relative)
    source_paths = [Path(form_a_path), Path(form_b_path)]
    source_blobs = [path.read_bytes() for path in source_paths]
    forms = [json.loads(blob.decode('utf-8')) for blob in source_blobs]
    templates = [read(packet / slot / 'form.json') for slot in ['reviewer_a', 'reviewer_b']]
    checks = [validate_form(form, template) for form, template in zip(forms, templates)]
    require(forms[0]['credentials']['human_name'].strip().casefold() != forms[1]['credentials']['human_name'].strip().casefold(), 'Two distinct independently assessing signers are required')
    require(isinstance(bindings, dict) and bindings, 'Raw returns, coordinator clarifications and import provenance must be bound')
    required = {'reviewer_a_initial_raw', 'reviewer_b_initial_raw', 'reviewer_a_followup_raw', 'reviewer_b_followup_raw', 'coordinator_clarification_001', 'coordinator_clarification_002', 'reviewer_a_import_provenance', 'reviewer_b_import_provenance', 'reviewer_a_evidence_provenance', 'reviewer_b_evidence_provenance', 'independent_import_check'}
    require(required.issubset(bindings), 'Incomplete freeze provenance inventory')
    checked_bindings = {}
    for name, binding in bindings.items():
        require(set(binding) == {'path', 'sha256'}, 'Invalid provenance binding shape')
        path = (ROOT / binding['path']).resolve()
        require(path.is_relative_to(ROOT.resolve()) and path.is_file(), 'Provenance path outside workspace or missing')
        require(digest(path) == binding['sha256'], 'Provenance binding changed: ' + name)
        checked_bindings[name] = dict(binding)
    clarification = read(ROOT / checked_bindings['coordinator_clarification_002']['path'])
    for slot, form in zip(['reviewer_a', 'reviewer_b'], forms):
        record = clarification['contextual_interpretation'][slot]
        require(record['named_assessor'] == form['credentials']['human_name'], 'Inspection confirmation names a different assessor')
        require(record['personally_inspected_reported_by_coordinator'] is True, 'Reported source-inspection confirmation missing')
        require(record['access_window_start'] + '/' + record['access_window_end'] == ALLOWED_WINDOW, 'Source-access window does not match actual clarification')
    independent = read(ROOT / checked_bindings['independent_import_check']['path'])
    require(independent.get('status') == 'PASS', 'Independent import check did not pass')
    require(independent.get('access_window_validator_sha256') == digest(Path(__file__)), 'Independent review does not bind this validator version')
    require(independent.get('amendment_sha256') == digest(AMENDMENT), 'Independent review does not bind this date-window amendment')
    for slot, blob in zip(['reviewer_a', 'reviewer_b'], source_blobs):
        require(independent.get('forms', {}).get(slot, {}).get('sha256') == hashlib.sha256(blob).hexdigest(), 'Independent check does not bind the exact form')
    require(all(path.read_bytes() == blob for path, blob in zip(source_paths, source_blobs)), 'A form changed during validation')
    output = Path(output)
    require(not output.exists(), 'Preserve prior independent freezes; output exists')
    output.mkdir(parents=True)
    files = {}
    for slot, blob in zip(['reviewer_a', 'reviewer_b'], source_blobs):
        target = output / f'{slot}.json'
        with target.open('xb') as stream:
            stream.write(blob)
        files[target.name] = {'sha256': digest(target), 'bytes': len(blob)}
    write_new(output / 'freeze_receipt.json', {'schema': 'independent-human-initial-freeze-access-window-v1', 'frozen_at_utc': datetime.now(timezone.utc).isoformat(), 'packet_id': forms[0]['packet_id'], 'packet_manifest_sha256': digest(manifest_path), 'base_validator_sha256': digest(BASE), 'access_window_validator_sha256': digest(Path(__file__)), 'amendment_sha256': digest(AMENDMENT), 'files': files, 'provenance': checked_bindings, 'validation': checks, 'adjudication_or_outcome_join_completed': False, 'limitation': 'Recorded declarations and coordinator confirmations are not independently authenticated facts; evidence resolution and final-label freezing are still required.'})
