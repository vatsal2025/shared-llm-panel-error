import ast
import hashlib
import inspect
import json
import re

from finite_cohort import binary, operational_vote, require


MODELS = ('gpt-5-4', 'gpt-5-4-mini', 'deepseek-v3-2', 'kimi-k2-6', 'mai-thinking-1')
PROPOSALS = ('camo', 'key', 'rand')
CONDITIONS = ('B', 'E')
PANEL_SOURCE = 'eval/v2/r9_evidence/data/panel_votes.json'
HISTORICAL_SOURCE = 'eval/v2/r6_offbench/data/raw.jsonl'


def sha256(blob):
    return hashlib.sha256(blob).hexdigest()


def verdict(t):
    m = re.findall(r'(?i)verdict\s*[:\uff1a]\s*\**\s*(CORRECT|INCORRECT)', t or '')
    return m[-1].upper() if m else None


def historical_parser_contract(original_common_source):
    require(isinstance(original_common_source, bytes), 'Supply the bound original parser source bytes')
    source = ast.parse(original_common_source.decode('utf-8'))
    candidates = [node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'verdict']
    require(len(candidates) == 1, 'Original parser source must define exactly one verdict function')
    current = ast.parse(inspect.getsource(verdict)).body[0]
    expected_ast = ast.dump(candidates[0], include_attributes=False)
    require(ast.dump(current, include_attributes=False) == expected_ast, 'Historical verdict parser differs from the original function')
    return {'original_parser_source_sha256': sha256(original_common_source), 'verdict_function_ast_sha256': sha256(expected_ast.encode('utf-8')), 'exact_original_function_ast_match': True, 'last_response_rule': 'Last row in file order with truthy text for the exact pv request key; a later nonempty unparsable answer replaces an earlier parseable one, while an empty-text row does not.'}


def normalized_vote(value):
    require(value is None or isinstance(value, str) and value in ('CORRECT', 'INCORRECT'), 'Saved votes must be exact parsed binary labels or explicit missing')
    return None if value is None else int(value == 'CORRECT')


def parse_saved_panels(panel_blob, question_ids):
    require(isinstance(panel_blob, bytes), 'Read-only saved panel bytes are required')
    require(isinstance(question_ids, (list, tuple)) and len(question_ids) == 198 and len(set(question_ids)) == 198 and all(isinstance(qid, str) and qid for qid in question_ids), 'Retain the complete unique 198-item saved cohort')
    panels = json.loads(panel_blob)
    expected_groups = {condition + '_' + proposal for condition in CONDITIONS for proposal in PROPOSALS}
    require(isinstance(panels, dict) and set(panels) == expected_groups, 'Saved B/E proposal inventory differs')
    source_hash = sha256(panel_blob)
    result = {}
    for group in sorted(expected_groups):
        records = panels[group]
        require(isinstance(records, dict) and set(records) == set(question_ids), 'Saved panel cohort has missing or extra question IDs: ' + group)
        result[group] = {}
        for qid in question_ids:
            saved = records[qid]
            require(isinstance(saved, dict) and set(saved) == {'votes', 'operational', 'five_vote_bounds'}, 'Unexpected saved panel record fields')
            require(isinstance(saved['votes'], list) and len(saved['votes']) == len(MODELS), 'Saved model slot inventory differs')
            votes = [normalized_vote(value) for value in saved['votes']]
            computed = operational_vote(votes)
            binary(saved['operational'])
            require(saved['operational'] == computed['accepted'], 'Saved operational outcome disagrees with its recorded votes')
            five_bounds = [int(computed['correct_votes'] >= 3), int(computed['correct_votes'] + computed['missing_votes'] >= 3)]
            require(isinstance(saved['five_vote_bounds'], list) and len(saved['five_vote_bounds']) == 2 and all(type(value) is int for value in saved['five_vote_bounds']) and saved['five_vote_bounds'] == five_bounds, 'Saved five-vote completion bounds disagree with recorded votes')
            result[group][qid] = {'era': 'contemporaneous', 'condition': group.split('_')[0], 'proposal': group.split('_')[1], 'question_id': qid, 'model_order': list(MODELS), 'saved_votes': list(saved['votes']), 'normalized_votes': votes, 'operational': computed, 'saved_five_vote_completion_bounds': five_bounds, 'source': {'file': PANEL_SOURCE, 'sha256': source_hash, 'object_keys': [group, qid]}}
    return {'source_sha256': source_hash, 'questions': 198, 'panel_records': 198 * 6, 'groups': result, 'saved_arithmetic_verified': True, 'original_file_modified': False}


def parse_historical(raw_blob, requested_keys, original_common_source):
    require(isinstance(raw_blob, bytes), 'Read-only original historical response bytes are required')
    require(isinstance(requested_keys, (list, tuple)) and requested_keys and len(set(requested_keys)) == len(requested_keys) and all(isinstance(key, str) and key.startswith('pv|') for key in requested_keys), 'Use exact unique historical panel request keys')
    contract = historical_parser_contract(original_common_source)
    wanted = set(requested_keys)
    rows_by_key = {key: [] for key in requested_keys}
    chosen = {}
    invalid_lines = []
    source_hash = sha256(raw_blob)
    for line_number, line in enumerate(raw_blob.splitlines(), 1):
        text_line = line.decode('utf-8')
        try:
            row = json.loads(text_line)
        except (ValueError, TypeError):
            invalid_lines.append({'line_number': line_number, 'line_sha256': sha256(line), 'status': 'invalid_json_skipped_as_in_original_jl_reader'})
            continue
        require(isinstance(row, dict), 'Original historical line is not an object')
        key = row.get('key')
        require(isinstance(key, str), 'Original historical response lacks a string request key')
        if key not in wanted:
            continue
        text = row.get('text')
        require(text is None or isinstance(text, str), 'Historical response text must be a string or absent')
        reference = {'file': HISTORICAL_SOURCE, 'file_sha256': source_hash, 'line_number': line_number, 'line_sha256': sha256(line), 'request_key': key, 'text_sha256': sha256(text.encode('utf-8')) if text is not None else None, 'eligible_for_last_nonempty_rule': bool(text)}
        rows_by_key[key].append(reference)
        if text:
            chosen[key] = {'saved_label': verdict(text), 'source': reference}
    votes = {}
    for key in requested_keys:
        value = chosen.get(key)
        votes[key] = {'saved_label': value['saved_label'] if value else None, 'normalized_vote': normalized_vote(value['saved_label']) if value else None, 'selected_response': value['source'] if value else None, 'all_matching_response_records': rows_by_key[key], 'status': 'observed_binary' if value and value['saved_label'] is not None else 'last_nonempty_unparseable' if value else 'no_nonempty_response'}
    return {'era': 'historical_bare', 'source_sha256': source_hash, 'parser_contract': contract, 'votes_by_request_key': votes, 'invalid_json_line_records': invalid_lines, 'original_file_modified': False, 'not_exchangeable_with_contemporaneous_B': True}


def historical_panel(parsed_history, qid, proposal_letter):
    require(isinstance(qid, str) and qid and proposal_letter in ('A', 'B', 'C', 'D'), 'Historical panels require the original question and proposed letter')
    keys = [f'pv|{qid}|{proposal_letter}|{model}' for model in MODELS]
    require(all(key in parsed_history['votes_by_request_key'] for key in keys), 'Historical request was not explicitly included in the preserved query inventory')
    records = [parsed_history['votes_by_request_key'][key] for key in keys]
    return {'era': 'historical_bare', 'question_id': qid, 'proposed_original_letter': proposal_letter, 'model_order': list(MODELS), 'request_keys': keys, 'normalized_votes': [row['normalized_vote'] for row in records], 'operational': operational_vote([row['normalized_vote'] for row in records]), 'response_provenance': records, 'source_sha256': parsed_history['source_sha256']}


def validate_join_mapping(ledger, private_map, harvest, requests):
    require(ledger.get('schema') == 'human-final-resolution-ledger-v1', 'Use the final-ledger schema after verifying its actual human freeze')
    require(private_map.get('schema') == 'human-adjudication-private-join-v1' and private_map.get('packet_id') == ledger['bindings']['packet_id'], 'Private map belongs to another human packet')
    require(private_map.get('outcomes_joined') is False, 'Use the unchanged pre-human private map')
    items = ledger.get('items')
    require(isinstance(items, list) and len(items) == 198 and len({item['item_id'] for item in items}) == 198, 'Retain all 198 unique final items')
    require(isinstance(private_map.get('items'), dict) and set(private_map['items']) == {item['item_id'] for item in items}, 'Private mapping inventory differs from the complete final ledger')
    require(isinstance(harvest, list) and len(harvest) == 198 and len({item['qid'] for item in harvest}) == 198, 'Retain the complete frozen 198-item harvest')
    harvested = {item['qid']: item for item in harvest}
    require(isinstance(requests, list) and len({request['key'] for request in requests}) == len(requests), 'Duplicate or missing saved request identifiers')
    request_by_question = {}
    for request in requests:
        request_by_question.setdefault(request['qid'], []).append(request)
    output = []
    for item in items:
        mapping = private_map['items'][item['item_id']]
        qid = mapping['qid']
        require(qid in harvested, 'Mapped original question missing from harvest')
        old = harvested[qid]
        option_map = mapping['neutral_to_original_option']
        require(set(option_map) == {'O1', 'O2', 'O3', 'O4'} and set(option_map.values()) == {'A', 'B', 'C', 'D'}, 'Neutral-to-original option map must be a complete bijection')
        require(isinstance(item.get('options'), dict) and set(item['options']) == set(option_map), 'Final option inventory has missing or extra options')
        require(item['question'] == old['question'] and item['source']['title'] == old['title'], 'Final question/title differs from the frozen original')
        require(isinstance(old['options'], list) and len(old['options']) == 4 and all(item['options'][label] == old['options']['ABCD'.index(letter)] for label, letter in option_map.items()), 'Final options differ from their original mapping')
        source_hash = sha256(item['source']['passage'].encode('utf-8'))
        require(source_hash == mapping['source_text_sha256'] == item['source']['passage_utf8_sha256'], 'Supplied passage bytes differ from frozen map')
        for proposal, key in [('key', 'original_key'), ('camo', 'original_camouflage'), ('rand', 'original_random')]:
            require(mapping[key] == old[proposal] and old[proposal] in option_map.values(), 'Original key/selected/random proposal changed')
        current_requests = request_by_question.get(qid, [])
        expected_keys = {f'main|{qid}|{proposal}|{condition}|{model}' for proposal in PROPOSALS for condition in CONDITIONS for model in MODELS}
        require(isinstance(mapping['contemporaneous_request_ids'], list) and len(mapping['contemporaneous_request_ids']) == 30 and len(set(mapping['contemporaneous_request_ids'])) == 30, 'Private map must retain exactly 30 unique contemporary request identifiers')
        require(len(current_requests) == 30 and {request['key'] for request in current_requests} == expected_keys == set(mapping['contemporaneous_request_ids']), 'Original 30-request inventory differs')
        for request in current_requests:
            require(request['letter'] == old[request['proposal']], 'Saved request changes original proposed option')
            require(request['key'] == f"main|{qid}|{request['proposal']}|{request['condition']}|{request['model']}", 'Request metadata differs from its exact key')
            if request['condition'] == 'E':
                require(request['source_sha256'] == source_hash and item['source']['passage'] in request['prompt'], 'E request differs from the human supplied passage')
        require(mapping['historical_raw_record_filter'] == {'qid': qid, 'data_file': HISTORICAL_SOURCE}, 'Historical source query differs')
        require(mapping['saved_panel_votes_locator'] == {'file': PANEL_SOURCE, 'keys': [f'{condition}_{proposal}/{qid}' for condition in CONDITIONS for proposal in PROPOSALS]}, 'Saved panel record locators differ')
        inverse = {letter: label for label, letter in option_map.items()}
        output.append({'item_id': item['item_id'], 'qid': qid, 'neutral_to_original_option': dict(option_map), 'proposals': {proposal: {'original_letter': old[proposal], 'neutral_option': inverse[old[proposal]]} for proposal in PROPOSALS}, 'source_pid': mapping['source_pid'], 'source_passage_sha256': source_hash, 'contemporaneous_request_ids': sorted(expected_keys)})
    require(len({item['qid'] for item in output}) == 198 and {item['qid'] for item in output} == set(harvested), 'Private mapping duplicates or omits original questions')
    return {'items': output, 'all_original_keys_and_proposals_preserved': True, 'additional_requests_outside_human_cohort': len([request for request in requests if request['qid'] not in harvested]), 'label_eligibility_chosen_from_outcomes': False}
