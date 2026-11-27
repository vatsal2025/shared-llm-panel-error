import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from lxml import etree

import resolution


ROOT = resolution.ROOT
DEFAULT_PREPARED = ROOT / 'latest/human_assessment/returns/resolution_prepared_2026_10_24_v2'
DEFAULT_MANIFEST = ROOT / '.tools/human_followup_intake_2026_10_24/resolution_docx_manifest.json'
NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
W = '{' + NS['w'] + '}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
PROFILE_FIELDS = ('human_name', 'role', 'qualification_or_affiliation', 'expertise_and_limits', 'conflicts_or_prior_exposure', 'other_initial_assessments_viewed', 'hidden_outcome_exposure')
REVIEW_FIELDS = ('reviewed_on', *resolution.REVIEW_TEXT_FIELDS, *resolution.REVIEW_CHECK_FIELDS)
FIELD_KEYS = tuple('profile.' + field for field in PROFILE_FIELDS) + ('coordinator_outcome_exposure_and_role', 'coverage.confirm_joint_full_scope') + tuple('review.' + field for field in REVIEW_FIELDS) + tuple('attestation.' + field for field in resolution.ATTESTATIONS) + ('decision',) + tuple('correction.' + str(index) + '.' + field for index in (1, 2) for field in ('question_option', 'target_field', 'correction', 'reason_evidence')) + ('signature.signed_name', 'signature.signed_on')
BLOCKED_NODES = {'ins', 'del', 'delText', 'commentRangeStart', 'commentReference', 'altChunk', 'drawing', 'object', 'pict', 'vanish', 'webHidden'}
DISCLOSURE = 'Raw returns and transcription provenance are administrative evidence of the recorded human responses. They are not new factual sources. No scientific ledger content, human response, source inspection or truth judgment was generated. This tool does not freeze labels, authenticate humans or load study outcomes.'


def issue(code, message, field=None, details=None):
    result = {'code': code, 'message': message}
    if field is not None:
        result['field'] = field
    if details is not None:
        result['details'] = details
    return result


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def latest_possible_local_date():
    return (datetime.now(timezone.utc) + timedelta(hours=14)).date()


def captured_binding(path):
    return {'path': Path(path).resolve().relative_to(ROOT.resolve()).as_posix(), **resolution.bound(path)}


def parse_xml(blob):
    return etree.fromstring(blob, etree.XMLParser(resolve_entities=False, no_network=True, remove_blank_text=False))


def raw_text(node):
    if node.tag == W + 't':
        return node.text or ''
    if node.tag in {W + 'br', W + 'cr'}:
        return '\n'
    if node.tag == W + 'tab':
        return '\t'
    value = ''.join(raw_text(child) for child in node)
    return value + ('\n' if node.tag == W + 'p' else '')


def text_content(node):
    value = raw_text(node)
    return value[:-1] if value.endswith('\n') else value


def relationships(archive, part):
    path = str(Path(part).parent / '_rels' / (Path(part).name + '.rels')).replace('\\', '/')
    if path not in archive.namelist():
        return {}
    return {node.get('Id'): {'target': node.get('Target'), 'type': node.get('Type'), 'mode': node.get('TargetMode')} for node in parse_xml(archive.read(path))}


def inline_semantics(node, rels):
    if node.tag == W + 'sdt':
        values = node.xpath('./w:sdtPr/w:tag/@w:val', namespaces=NS)
        return [['response', values[0] if len(values) == 1 else None]]
    if node.tag == W + 't':
        return [['text', node.text or '']]
    if node.tag == W + 'tab':
        return [['text', '\t']]
    if node.tag in {W + 'br', W + 'cr'}:
        return [['break', node.get(W + 'type', 'textWrapping')]]
    if node.tag == W + 'hyperlink':
        reference = rels.get(node.get(R + 'id'), {'anchor': node.get(W + 'anchor')})
        return [['hyperlink', reference, inline_children(node, rels)]]
    if node.tag == W + 'fldSimple':
        instruction = (node.get(W + 'instr') or '').strip()
        visible = inline_children(node, rels)
        if instruction == 'PAGE' and plain_page_cache(visible):
            return [['field', 'PAGE']]
        return [['field_with_visible_content', instruction, visible]]
    if node.tag == W + 'fldChar':
        return [['field_marker', node.get(W + 'fldCharType')]]
    if node.tag == W + 'instrText':
        return [['field_instruction', node.text or '']]
    if node.tag in {W + 'rPr', W + 'pPr', W + 'sdtPr', W + 'tcPr', W + 'tblPr', W + 'tblGrid', W + 'trPr'}:
        return []
    return inline_children(node, rels)


def inline_children(node, rels):
    result = []
    for child in node:
        for value in inline_semantics(child, rels):
            if result and result[-1][0] == 'text' and value[0] == 'text':
                result[-1][1] += value[1]
            else:
                result.append(value)
    return result


def plain_page_cache(tokens):
    if not all(token[0] == 'text' for token in tokens):
        return False
    value = ''.join(token[1] for token in tokens).strip()
    return not value or re.fullmatch(r'[0-9]+', value) is not None


def normalize_display_fields(tokens):
    result = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == ['field_marker', 'begin']:
            end = index + 1
            instructions = []
            display = []
            separated = False
            expected_structure = True
            depth = 1
            while end < len(tokens):
                current = tokens[end]
                if current == ['field_marker', 'begin']:
                    depth += 1
                    expected_structure = False
                elif current == ['field_marker', 'end']:
                    depth -= 1
                    if depth == 0:
                        break
                if current == ['field_marker', 'separate'] and depth == 1 and not separated:
                    separated = True
                elif current[0] == 'field_instruction' and not separated:
                    instructions.append(current[1])
                elif separated:
                    display.append(current)
                else:
                    expected_structure = False
                end += 1
            if depth == 0 and expected_structure and ''.join(instructions).strip() == 'PAGE' and plain_page_cache(display):
                result.append(['field', 'PAGE'])
                index = end + 1
                continue
        result.append(token)
        index += 1
    return result


def block_semantics(node, rels):
    result = []
    for child in node:
        if child.tag == W + 'p':
            value = normalize_display_fields(inline_children(child, rels))
            if value:
                result.append(['paragraph', value])
        elif child.tag == W + 'tbl':
            for row in child.findall('w:tr', NS):
                result.append(['row', [normalize_display_fields(inline_children(cell, rels)) for cell in row.findall('w:tc', NS)]])
        elif child.tag == W + 'sdt':
            result.extend(inline_semantics(child, rels))
        elif child.tag != W + 'sectPr':
            nested = inline_semantics(child, rels)
            if nested:
                result.append(['other', etree.QName(child).localname, nested])
    return result


def extract_docx(blob):
    with ZipFile(io.BytesIO(blob)) as archive:
        names = archive.namelist()
        resolution.require(len(names) == len(set(names)), 'DOCX contains duplicate ZIP members')
        resolution.require('word/document.xml' in names, 'DOCX document part is missing')
        document = parse_xml(archive.read('word/document.xml'))
        tree = document.getroottree()
        rels = relationships(archive, 'word/document.xml')
        controls = []
        for control in document.xpath('//w:sdt', namespaces=NS):
            tag_values = control.xpath('./w:sdtPr/w:tag/@w:val', namespaces=NS)
            content = control.find('w:sdtContent', NS)
            cell = next((parent for parent in control.iterancestors() if parent.tag == W + 'tc'), None)
            controls.append({'tag': tag_values[0] if len(tag_values) == 1 else None, 'tag_values': tag_values, 'control_xpath': tree.getpath(control), 'cell_xpath': tree.getpath(cell) if cell is not None else None, 'literal': text_content(content) if content is not None else '', 'cell_literal': text_content(cell) if cell is not None else None, 'cell_xml': etree.tostring(cell, encoding='unicode') if cell is not None else None, 'nested_control': bool(control.xpath('.//w:sdt', namespaces=NS))})
        semantic_parts = {'word/document.xml': block_semantics(document.find('w:body', NS), rels)}
        blocked = [{'part': 'word/document.xml', 'xpath': tree.getpath(node), 'node': etree.QName(node).localname} for node in document.iter() if etree.QName(node).localname in BLOCKED_NODES]
        auxiliary = []
        for name in names:
            if re.fullmatch(r'word/(header|footer)\d+\.xml', name):
                root = parse_xml(archive.read(name))
                semantic_parts[name] = block_semantics(root, relationships(archive, name))
                blocked.extend({'part': name, 'node': etree.QName(node).localname} for node in root.iter() if etree.QName(node).localname in BLOCKED_NODES)
            elif name in {'word/comments.xml', 'word/footnotes.xml', 'word/endnotes.xml'}:
                root = parse_xml(archive.read(name))
                literal = text_content(root)
                if literal.strip():
                    auxiliary.append({'part': name, 'literal': literal})
            elif name.startswith(('word/embeddings/', 'word/media/')) or name.endswith('vbaProject.bin'):
                auxiliary.append({'part': name, 'sha256': sha(archive.read(name)), 'bytes': len(archive.read(name))})
        return {'sha256': sha(blob), 'bytes': len(blob), 'controls': controls, 'semantic_parts': semantic_parts, 'blocked_nodes': blocked, 'auxiliary_content': auxiliary, 'all_main_document_text': text_content(document.find('w:body', NS)), 'metadata_authorship_inference_performed': False}


def template_bytes(entry):
    path = resolution.workspace_path(ROOT / entry['path'])
    expected = entry['qa']['sha256']
    if path.is_file():
        blob = path.read_bytes()
        if sha(blob) == expected:
            return blob, {'path': path.relative_to(ROOT).as_posix(), 'sha256': expected, 'source': 'exact distributed blank document'}
    pack = path.with_name(path.stem + '_pack.zip')
    resolution.require(pack.is_file(), 'Exact blank template is unavailable; preserve returns and restore the distributed template or pack')
    with ZipFile(pack) as archive:
        resolution.require(archive.namelist().count(path.name) == 1, 'Distributed pack has missing/duplicate blank template')
        blob = archive.read(path.name)
    resolution.require(sha(blob) == expected, 'Pack template does not match the distributed form hash')
    return blob, {'path': pack.relative_to(ROOT).as_posix(), 'member': path.name, 'sha256': expected, 'source': 'exact template recovered from preserved distribution pack'}


def load_context(prepared_path=DEFAULT_PREPARED, manifest_path=DEFAULT_MANIFEST):
    prepared = resolution.load_preparation(prepared_path)
    manifest_path = resolution.workspace_path(manifest_path)
    manifest_blob = manifest_path.read_bytes()
    manifest = json.loads(manifest_blob.decode('utf-8'))
    resolution.require(manifest.get('schema') == 'final-resolution-return-docx-build-v1' and manifest.get('canonical_human_answers_created') is False, 'Use the actual unanswered DOCX build manifest')
    resolution.require(resolution.workspace_path(ROOT / manifest['prepared_workspace']) == prepared['folder'], 'DOCX forms bind a different preparation')
    ledger_path = prepared['folder'] / 'candidate_ledger.json'
    adoption = resolution.adoption_template(prepared['folder'], ledger_path)
    resolution.require(manifest['prepared_bindings'] == adoption['bindings'], 'DOCX forms do not bind the exact current candidate/preparation/schema')
    templates = {}
    for slot in resolution.SLOTS:
        entry = manifest['forms'][slot]
        tags = [item['tag'] for item in entry['fields']]
        resolution.require(tags == ['final_resolution|' + slot + '|' + field for field in FIELD_KEYS], 'Unexpected ordered DOCX field mapping')
        resolution.require(all(item['response_prefilled'] is False for item in entry['fields']), 'The mapped forms are not unanswered templates')
        blob, origin = template_bytes(entry)
        extracted = extract_docx(blob)
        resolution.require([control['tag'] for control in extracted['controls']] == tags, 'Template controls differ from the mapped fields')
        resolution.require(all(control['literal'] == '' and not control['nested_control'] for control in extracted['controls']), 'Template has nonblank or nested response controls')
        resolution.require(not extracted['blocked_nodes'] and not extracted['auxiliary_content'], 'Template has unsupported editable content')
        templates[slot] = {'blob': blob, 'origin': origin, 'extracted': extracted, 'mapping': entry['fields']}
    return {'prepared': prepared, 'ledger_path': ledger_path, 'manifest_path': manifest_path, 'manifest_blob': manifest_blob, 'manifest': manifest, 'templates': templates, 'adoption': adoption}


def compare_return(extraction, template, slot):
    issues = []
    actual = [control['tag'] for control in extraction['controls']]
    expected = [control['tag'] for control in template['controls']]
    if actual != expected:
        issues.append(issue('manual_intake_required', 'Tagged fields were lost, duplicated, moved or added; no answers are guessed from flattened text', details={'expected': expected, 'actual': actual}))
    if extraction['semantic_parts'] != template['semantic_parts']:
        issues.append(issue('immutable_document_changed', 'Instructions, reference bindings, field locations, links or untagged content differ from the distributed document; preserve and inspect manually'))
    if extraction['blocked_nodes']:
        issues.append(issue('unsupported_revision_or_content', 'Tracked changes, comments, hidden text, drawings or embedded content require manual inspection', details=extraction['blocked_nodes']))
    if extraction['auxiliary_content']:
        issues.append(issue('auxiliary_human_content', 'Additional comments, notes or attachments must be reviewed rather than silently omitted', details=extraction['auxiliary_content']))
    if any(control['nested_control'] or control['cell_xpath'] is None for control in extraction['controls']):
        issues.append(issue('unsupported_control_structure', 'Response controls must remain distinct, nonnested fields in their original cells'))
    return issues


def token(value):
    return value.strip().casefold().removesuffix('.').strip()


def parse_person(extraction, slot, credentials):
    values = {control['tag'].split('|', 2)[2]: control['literal'] for control in extraction['controls']}
    result = {'slot': slot, 'resolver': {'resolver_id': slot, 'attestations': {}}, 'review': {'resolver_id': slot}, 'coordinator_account': None, 'decision': None, 'corrections': [], 'normalizations': [], 'issues': []}

    def fail(field, message, code='unresolved_response'):
        result['issues'].append(issue(code, message, field, {'literal': values.get(field, '')}))

    def literal(field):
        value = values.get(field, '')
        cleaned = value.strip()
        if not cleaned:
            fail(field, 'An explicit response is required; blank is not confirmation')
            return None
        if cleaned != value:
            result['normalizations'].append({'field': field, 'operation': 'Trim leading/trailing layout whitespace only', 'literal': value, 'canonical': cleaned})
        return cleaned

    def yes_no(field):
        value = literal(field)
        if value is None:
            return None
        parsed = {'yes': True, 'no': False}.get(token(value))
        if parsed is None:
            fail(field, 'Use an explicit Yes or No; qualified or other prose is preserved for manual review')
            return None
        result['normalizations'].append({'field': field, 'operation': 'Parse explicit Yes/No, case-insensitive with optional final full stop', 'literal': value, 'canonical': parsed})
        if parsed is False:
            fail(field, 'An explicit No prevents full unchanged adoption; it is not changed to Yes', 'explicit_nonconfirmation')
        return parsed

    def person_name(field):
        value = literal(field)
        if value is None:
            return None
        expected = credentials['human_name'].strip()
        if ' '.join(value.split()).casefold() != ' '.join(expected.split()).casefold():
            fail(field, 'Name does not match the frozen initial signer; identity changes require manual review')
            return None
        result['normalizations'].append({'field': field, 'operation': 'Match exact frozen identity after case/layout-whitespace normalization; no identity authentication claimed', 'literal': value, 'canonical': expected})
        return expected

    def date_field(field):
        value = literal(field)
        if value is None:
            return None
        try:
            parsed_date = resolution.exact_date(value, field)
        except ValueError as error:
            fail(field, str(error))
            return None
        if parsed_date > latest_possible_local_date():
            fail(field, 'A review/signature date beyond the latest possible current local calendar day cannot be completed intake yet', 'future_review_or_signature_date')
            return None
        return value

    resolver = result['resolver']
    resolver['human_name'] = person_name('profile.human_name')
    role = literal('profile.role')
    if role is not None and token(role) in {'initial_' + slot, 'initial reviewer ' + slot[-1]}:
        resolver['role'] = 'initial_' + slot
        result['normalizations'].append({'field': 'profile.role', 'operation': 'Map explicitly stated own initial-reviewer role', 'literal': role, 'canonical': resolver['role']})
    else:
        resolver['role'] = None
        if role is not None:
            fail('profile.role', 'Only an explicit matching original-assessor role is imported by this joint-return tool')
    for field in ('qualification_or_affiliation', 'expertise_and_limits', 'conflicts_or_prior_exposure'):
        resolver[field] = literal('profile.' + field)
    if resolver['qualification_or_affiliation'] is not None and token(resolver['qualification_or_affiliation']) in {'as recorded', 'same as recorded', 'confirmed as recorded', 'recorded profile confirmed'}:
        original = resolver['qualification_or_affiliation']
        resolver['qualification_or_affiliation'] = credentials['credential_or_affiliation']
        result['normalizations'].append({'field': 'profile.qualification_or_affiliation', 'operation': 'Apply explicit confirmation to the exact displayed prior qualification field only', 'literal': original, 'canonical': resolver['qualification_or_affiliation']})
    viewed = literal('profile.other_initial_assessments_viewed')
    if viewed is not None and token(viewed) in {'a and b', 'reviewer a and reviewer b', 'reviewer_a and reviewer_b'}:
        resolver['other_initial_assessments_viewed'] = list(resolution.SLOTS)
        result['normalizations'].append({'field': 'profile.other_initial_assessments_viewed', 'operation': 'Map explicit A-and-B scope to the two frozen initial records', 'literal': viewed, 'canonical': list(resolution.SLOTS)})
    else:
        resolver['other_initial_assessments_viewed'] = None
        if viewed is not None:
            fail('profile.other_initial_assessments_viewed', 'Both original assessments must be explicitly named; no viewed scope is inferred')
    exposure = literal('profile.hidden_outcome_exposure')
    if exposure is not None and token(exposure) in {'none', 'none reported', 'no'}:
        resolver['hidden_outcome_exposure'] = 'none reported' if token(exposure) == 'none reported' else 'none'
        result['normalizations'].append({'field': 'profile.hidden_outcome_exposure', 'operation': 'Map explicit absence of hidden-outcome exposure; no independent authentication claimed', 'literal': exposure, 'canonical': resolver['hidden_outcome_exposure']})
    else:
        resolver['hidden_outcome_exposure'] = exposure
        if exposure is not None:
            fail('profile.hidden_outcome_exposure', 'Actual or unclear hidden-outcome exposure requires review; no absence is inferred')
    result['coordinator_account'] = literal('coordinator_outcome_exposure_and_role')
    result['joint_full_scope'] = yes_no('coverage.confirm_joint_full_scope')
    result['review']['reviewed_on'] = date_field('review.reviewed_on')
    for field in resolution.REVIEW_TEXT_FIELDS:
        result['review'][field] = literal('review.' + field)
    for field in resolution.REVIEW_CHECK_FIELDS:
        result['review'][field] = yes_no('review.' + field)
    for field in resolution.ATTESTATIONS:
        resolver['attestations'][field] = yes_no('attestation.' + field)
    decision = literal('decision')
    if decision is not None and token(decision) in {'adopt unchanged', 'request changes', 'not ready'}:
        result['decision'] = token(decision).upper()
        if result['decision'] != 'ADOPT UNCHANGED':
            fail('decision', 'Only unchanged full adoption can produce a canonical record; requests and unfinished review are preserved without changing labels', 'not_unchanged_adoption')
    elif decision is not None:
        fail('decision', 'Decision must explicitly be ADOPT UNCHANGED, REQUEST CHANGES or NOT READY')
    for index in (1, 2):
        row = {field: values['correction.' + str(index) + '.' + field] for field in ('question_option', 'target_field', 'correction', 'reason_evidence')}
        if any(value.strip() for value in row.values()):
            result['corrections'].append({'row': index, 'literal_fields': row})
            result['issues'].append(issue('correction_requires_review', 'A correction/exception row is nonblank; no revised label or evidence is inferred, even if ADOPT UNCHANGED is also selected', 'correction.' + str(index), row))
    resolver['signed_name'] = person_name('signature.signed_name')
    resolver['signed_on'] = date_field('signature.signed_on')
    explicit_conflict = re.compile(r'\b(?:not ready|do not adopt|cannot adopt|have not reviewed|haven.t reviewed|did not review|didn.t review|have not checked|haven.t checked|did not check|didn.t check|have not inspected|haven.t inspected|did not inspect|didn.t inspect|unable to assess|not qualified for|cannot confirm|unchecked items?|not reviewed|not checked)\b|\b(?:reviewed|checked|inspected)\b[^.!?\n]{0,60}\bexcept\b|\bexcept\b[^.!?\n]{0,80}\b(?:Q[\s-]*\d+|Q-[0-9a-f]{12}|questions?\s*\d+|items?\s*\d+|O[1-4])\b', re.I)
    for field in ('profile.expertise_and_limits', 'review.expertise_and_limits_for_items', 'review.common_proposal_adoption_reason'):
        if explicit_conflict.search(values[field]):
            fail(field, 'A literal readiness/coverage qualification needs manual review alongside the affirmative boxes; no semantic repair is applied', 'explicit_scope_qualification')
    return result


def intake(return_paths, output, prepared_path=DEFAULT_PREPARED, manifest_path=DEFAULT_MANIFEST):
    resolution.require(set(return_paths) == set(resolution.SLOTS), 'Explicit Reviewer A and Reviewer B return paths are required')
    output = resolution.workspace_path(output)
    resolution.require(not output.exists(), 'Preserve prior intake outputs; output already exists')
    blobs = {slot: Path(path).read_bytes() for slot, path in return_paths.items()}
    output.mkdir(parents=True)
    (output / 'raw').mkdir()
    raw_bindings = {}
    for slot, blob in blobs.items():
        path = output / 'raw' / (slot + '_final_return.docx')
        with path.open('xb') as stream:
            stream.write(blob)
        raw_bindings[slot] = captured_binding(path)
        resolution.require(raw_bindings[slot]['sha256'] == sha(blob) and raw_bindings[slot]['bytes'] == len(blob), 'Raw return changed during capture')
    receipt = {'schema': 'final-resolution-raw-return-receipt-v1', 'received_at_utc': datetime.now(timezone.utc).isoformat(), 'source_paths_as_supplied': {slot: str(path) for slot, path in return_paths.items()}, 'preserved_raw': raw_bindings, 'answers_interpreted_at_capture': False}
    resolution.write_new(output / 'raw_receipt.json', receipt)
    all_issues = []
    extracted = {}
    parsed = {}
    try:
        context = load_context(prepared_path, manifest_path)
    except (ValueError, KeyError, OSError, BadZipFile, etree.XMLSyntaxError) as error:
        report = {'schema': 'final-resolution-intake-report-v1', 'status': 'MANUAL_INTAKE_REQUIRED', 'issues': [issue('preparation_or_template_binding', str(error))], 'raw_receipt': captured_binding(output / 'raw_receipt.json'), 'canonical_record_created': False, 'final_freeze_created': False, 'outcomes_loaded': False, 'disclosure': DISCLOSURE}
        resolution.write_new(output / 'intake_report.json', report)
        return report
    (output / 'templates').mkdir()
    for slot in resolution.SLOTS:
        path = output / 'templates' / (slot + '_distributed_blank.docx')
        with path.open('xb') as stream:
            stream.write(context['templates'][slot]['blob'])
    with (output / 'docx_field_mapping_manifest.json').open('xb') as stream:
        stream.write(context['manifest_blob'])
    for slot in resolution.SLOTS:
        try:
            extraction = extract_docx(blobs[slot])
            resolution.require(extraction['sha256'] == raw_bindings[slot]['sha256'], 'Extracted answers do not bind the preserved raw return')
            extracted[slot] = extraction
            structural = compare_return(extraction, context['templates'][slot]['extracted'], slot)
            if not structural:
                parsed[slot] = parse_person(extraction, slot, context['prepared']['forms'][slot]['credentials'])
                structural += parsed[slot]['issues']
            all_issues.extend({'reviewer_slot': slot, **entry} for entry in structural)
        except (ValueError, KeyError, BadZipFile, etree.XMLSyntaxError) as error:
            all_issues.append({'reviewer_slot': slot, **issue('unreadable_or_unsupported_docx', str(error))})
    provenance = {'schema': 'final-resolution-transcription-provenance-v1', 'intake_code': captured_binding(Path(__file__)), 'bound_resolution_validator': {'path': str(Path(resolution.__file__).relative_to(ROOT)).replace('\\', '/'), **resolution.bound(Path(resolution.__file__))}, 'signed_scientific_bindings': context['adoption']['bindings'], 'raw_receipt': captured_binding(output / 'raw_receipt.json'), 'raw_returns': raw_bindings, 'distributed_template_origins': {slot: context['templates'][slot]['origin'] for slot in resolution.SLOTS}, 'preserved_blank_templates': {slot: captured_binding(output / 'templates' / (slot + '_distributed_blank.docx')) for slot in resolution.SLOTS}, 'field_mapping_manifest': captured_binding(output / 'docx_field_mapping_manifest.json'), 'extraction': extracted, 'parsed_responses_NOT_A_FINAL_ADOPTION': parsed, 'issues_before_canonical_validation': deepcopy(all_issues), 'administrative_artifact_binding_only': True, 'new_factual_evidence_added': False, 'scientific_ledger_changed': False, 'disclosure': DISCLOSURE}
    provenance_path = output / 'transcription_provenance.json'
    resolution.write_new(provenance_path, provenance)
    canonical_path = None
    validation = None
    if not all_issues:
        artifacts = {'human_return_' + slot: binding for slot, binding in raw_bindings.items()}
        artifacts['human_return_transcription_provenance'] = captured_binding(provenance_path)
        artifacts['human_return_capture_receipt'] = captured_binding(output / 'raw_receipt.json')
        artifacts['human_return_field_mapping'] = captured_binding(output / 'docx_field_mapping_manifest.json')
        for slot in resolution.SLOTS:
            artifacts['distributed_template_' + slot] = captured_binding(output / 'templates' / (slot + '_distributed_blank.docx'))
        record = resolution.adoption_template(context['prepared']['folder'], context['ledger_path'], artifacts)
        record['arrangement'] = 'joint_original_assessors'
        record['resolvers'] = [parsed[slot]['resolver'] for slot in resolution.SLOTS]
        record['coordinator_outcome_exposure_and_role'] = '\n\n'.join('Account by ' + parsed[slot]['resolver']['human_name'] + ':\n' + parsed[slot]['coordinator_account'] for slot in resolution.SLOTS)
        group = record['coverage_groups'][0]
        group['resolver_ids'] = list(resolution.SLOTS)
        group['per_resolver_reviews'] = [parsed[slot]['review'] for slot in resolution.SLOTS]
        group.update(resolution.aggregate_personal_reviews(group['per_resolver_reviews'], {resolver['resolver_id']: resolver for resolver in record['resolvers']}))
        try:
            validation = resolution.validate_record(record, context['prepared'], context['ledger_path'])['summary']
            resolution.require({key: value for key, value in record['bindings'].items() if key != 'additional_evidence_inventory_sha256'} == {key: value for key, value in context['adoption']['bindings'].items() if key != 'additional_evidence_inventory_sha256'}, 'Only the administrative return-artifact inventory may extend the original signed bindings')
            resolution.require(record['new_evidence_links'] == [] and record['change_reasons'] == [], 'This intake cannot change factual evidence or scientific decisions')
            resolution.require(resolution.digest(context['ledger_path']) == context['adoption']['bindings']['candidate_ledger_sha256'], 'Scientific ledger changed during intake')
            resolution.require(all(resolution.bound(ROOT / binding['path']) == {key: binding[key] for key in ('sha256', 'bytes')} for binding in artifacts.values()), 'Administrative evidence changed during intake')
            canonical_path = output / 'canonical_adoption_record_NOT_FROZEN.json'
            resolution.write_new(canonical_path, record)
        except (ValueError, KeyError, OSError) as error:
            all_issues.append(issue('canonical_validation_requires_review', str(error)))
    report = {'schema': 'final-resolution-intake-report-v1', 'status': 'READY_FOR_INDEPENDENT_INTAKE_CHECK_NOT_FROZEN' if canonical_path else 'MANUAL_INTAKE_REQUIRED', 'issues': all_issues, 'raw_receipt': captured_binding(output / 'raw_receipt.json'), 'transcription_provenance': captured_binding(provenance_path), 'canonical_record': captured_binding(canonical_path) if canonical_path else None, 'canonical_record_created': canonical_path is not None, 'original_document_bindings': context['adoption']['bindings'], 'canonical_bindings': record['bindings'] if canonical_path else None, 'only_extended_binding_field': 'additional_evidence_inventory_sha256' if canonical_path else None, 'additional_artifacts_are_administrative_only': True, 'new_factual_evidence_added': False, 'scientific_ledger_changed': False, 'validation': validation, 'final_freeze_created': False, 'outcomes_loaded': False, 'disclosure': DISCLOSURE}
    resolution.write_new(output / 'intake_report.json', report)
    return report


def main():
    parser = argparse.ArgumentParser(description='Preserve and faithfully transcribe explicit final DOCX responses; never freeze labels or load outcomes.')
    parser.add_argument('--reviewer-a', required=True, type=Path)
    parser.add_argument('--reviewer-b', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--prepared', type=Path, default=DEFAULT_PREPARED)
    parser.add_argument('--manifest', type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args()
    report = intake({'reviewer_a': args.reviewer_a, 'reviewer_b': args.reviewer_b}, args.output, args.prepared, args.manifest)
    print(json.dumps({'status': report['status'], 'issues': len(report['issues']), 'canonical_record_created': report['canonical_record_created'], 'final_freeze_created': False, 'outcomes_loaded': False}, indent=2))


if __name__ == '__main__':
    main()
