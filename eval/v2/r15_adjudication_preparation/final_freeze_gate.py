import argparse
from datetime import date, datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
RESOLUTION = Path(__file__).with_name('resolution.py')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def bound(blob):
    return {'sha256': hashlib.sha256(blob).hexdigest(), 'bytes': len(blob)}


def within(folder, relative):
    require(isinstance(relative, str) and relative and not Path(relative).is_absolute(), 'Frozen artifact locator must be relative')
    target = (folder / relative).resolve()
    require(target.is_relative_to(folder.resolve()), 'Frozen artifact locator escapes its directory')
    return target


def moment(value):
    require(isinstance(value, str), 'Freeze/preparation timestamp must be an explicit string')
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo is not None and stamp.utcoffset() is not None, 'Freeze/preparation timestamp requires its time zone')
    return stamp.astimezone(timezone.utc)


def verify_final_freeze(final_directory):
    folder = Path(final_directory).resolve()
    require(folder.is_relative_to(ROOT.resolve()), 'Final freeze must remain in the workspace')
    receipt_path = folder / 'final_freeze_receipt.json'
    require(receipt_path.is_file(), 'A completed final human freeze is required before saved outcomes may be opened')
    receipt_blob = receipt_path.read_bytes()
    receipt = json.loads(receipt_blob.decode('utf-8'))
    require(receipt.get('schema') == 'human-final-resolution-freeze-v1', 'Unsupported final human freeze schema')
    require(receipt.get('human_adoption_recorded') is True and receipt.get('outcomes_linked') is False, 'Require the human-adopted pre-outcome freeze')
    require(isinstance(receipt.get('files'), dict), 'Final freeze requires a complete bound inventory')
    core = {'final_ledger.json', 'signed_resolution_record.json', 'change_ledger.json', 'preparation_manifest.json', 'candidate_ledger.json', 'initial_comparison_and_evidence.json', 'semantic_review_flags.json'}
    require(core.issubset(receipt['files']), 'Final freeze is missing ledger, signatures, original proposal or evidence')
    blobs = {}

    def capture(relative):
        binding = receipt['files'][relative]
        require(isinstance(binding, dict) and set(binding) == {'sha256', 'bytes'}, 'Incomplete frozen-file binding')
        path = within(folder, relative)
        require(path.is_file(), 'Frozen artifact is missing: ' + relative)
        blob = path.read_bytes()
        require(bound(blob) == binding, 'Frozen artifact bytes changed: ' + relative)
        blobs[relative] = blob

    for relative in ('signed_resolution_record.json', 'preparation_manifest.json'):
        capture(relative)
    signed = json.loads(blobs['signed_resolution_record.json'].decode('utf-8'))
    require(signed.get('bindings') == receipt.get('bindings'), 'Final receipt differs from the signed canonical record bindings')
    require(signed.get('schema') == 'human-resolution-adoption-record-v2-personal-review-dates', 'Use the actually distributed personal-review-date schema')
    require(signed['bindings']['resolution_validator_sha256'] == bound(RESOLUTION.read_bytes())['sha256'], 'Signed resolution validator version changed')
    manifest = json.loads(blobs['preparation_manifest.json'].decode('utf-8'))
    require(bound(blobs['preparation_manifest.json'])['sha256'] == signed['bindings']['preparation_manifest_sha256'], 'Prepared manifest differs from signed adoption')
    require(isinstance(receipt.get('additional_evidence_artifacts'), dict), 'Missing copied additional evidence inventory')
    extras = signed.get('additional_evidence_artifacts')
    require(isinstance(extras, dict) and set(extras) == set(receipt['additional_evidence_artifacts']), 'Additional artifact names differ from the signed record')
    require(isinstance(manifest.get('artifacts'), dict), 'Prepared artifact inventory is missing')
    expected_names = core | {entry['path'] for entry in manifest['artifacts'].values()} | {entry['path'] for entry in receipt['additional_evidence_artifacts'].values()}
    require(set(receipt['files']) == expected_names, 'Final freeze inventory has missing or unexplained files')
    for relative in expected_names:
        within(folder, relative)
    for relative in receipt['files']:
        if relative not in blobs:
            capture(relative)
    aliases = {}
    for name, original in extras.items():
        require(set(original) == {'path', 'sha256', 'bytes'}, 'Incomplete signed additional-artifact binding')
        copied = receipt['additional_evidence_artifacts'][name]
        require(set(copied) == {'path', 'sha256', 'bytes'}, 'Incomplete copied additional-artifact binding')
        original_path = within(ROOT, original['path'])
        copied_path = within(folder, copied['path'])
        require(copied['path'] in blobs and bound(blobs[copied['path']]) == {key: original[key] for key in ('sha256', 'bytes')} == {key: copied[key] for key in ('sha256', 'bytes')}, 'Copied additional evidence differs from signed bytes')
        if original_path in aliases:
            require(aliases[original_path].read_bytes() == copied_path.read_bytes(), 'One original path names incompatible additional artifacts')
        aliases[original_path] = copied_path
    spec = importlib.util.spec_from_file_location('_verified_final_resolution_instance', RESOLUTION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_workspace_path = module.workspace_path

    def workspace_path(path):
        resolved = original_workspace_path(path)
        return aliases.get(resolved, resolved)

    module.workspace_path = workspace_path
    prepared = module.load_preparation(folder)
    checked = module.validate_record(signed, prepared, folder / 'final_ledger.json')
    require(receipt.get('validation') == checked['summary'], 'Stored final validation differs from a fresh full schema check')
    expected_changes = {'schema': 'human-resolution-change-ledger-v1', 'initial_sha256': manifest['bindings']['initial_sha256'], 'final_ledger_sha256': bound(blobs['final_ledger.json'])['sha256'], 'signed_resolution_record_sha256': bound(blobs['signed_resolution_record.json'])['sha256'], 'changes': checked['changes']}
    require(json.loads(blobs['change_ledger.json'].decode('utf-8')) == expected_changes, 'Frozen change ledger differs from the original-to-final reconstruction')
    initial_receipt_path = manifest['artifacts']['initial_freeze_receipt']['path']
    initial_receipt = json.loads(blobs[initial_receipt_path].decode('utf-8'))
    initial_time = moment(initial_receipt['frozen_at_utc'])
    prepared_time = moment(manifest['prepared_at_utc'])
    final_time = moment(receipt['frozen_at_utc'])
    require(initial_time <= prepared_time <= final_time <= datetime.now(timezone.utc), 'Recorded initial/preparation/final-freeze times are out of order or in the future')
    latest_personal_date = (final_time + timedelta(hours=14)).date()
    for resolver in signed['resolvers']:
        require(date.fromisoformat(resolver['signed_on']) <= latest_personal_date, 'A personal signature date is after every possible local final-freeze date')
    for group in signed['coverage_groups']:
        for review in group['per_resolver_reviews']:
            require(date.fromisoformat(review['reviewed_on']) <= latest_personal_date, 'A personal review date is after every possible local final-freeze date')
    require(receipt_path.read_bytes() == receipt_blob, 'Final receipt changed during verification')
    for relative, blob in blobs.items():
        require(within(folder, relative).read_bytes() == blob, 'Final artifact changed during verification: ' + relative)
    return {'status': 'FINAL_HUMAN_FREEZE_STRUCTURALLY_VERIFIED', 'final_directory': folder.relative_to(ROOT).as_posix(), 'receipt_sha256': bound(receipt_blob)['sha256'], 'final_ledger_sha256': bound(blobs['final_ledger.json'])['sha256'], 'signed_resolution_record_sha256': bound(blobs['signed_resolution_record.json'])['sha256'], 'initial_sha256': receipt['bindings']['initial_sha256'], 'analysis_plan_sha256': receipt['bindings']['analysis_plan_sha256'], 'verified_files': len(blobs), 'copied_additional_artifacts_used': len(aliases), 'items': checked['summary']['items'], 'options': checked['summary']['options'], 'outcome_files_opened': False, 'human_identity_expertise_or_truth_authenticated': False, 'limitation': receipt['limitation']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Verify a complete final human freeze without opening scientific outcomes.')
    parser.add_argument('final_directory', type=Path)
    print(json.dumps(verify_final_freeze(parser.parse_args().final_directory), indent=2))
