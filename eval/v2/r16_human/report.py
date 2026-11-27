import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[3]
LINKED = ROOT / 'latest/human_assessment/returns/linkage_independent_pair_2026_10_25'
OUT = ROOT / 'latest/source_v3_16_draft/numbers_human.tex'
RECEIPT = Path(__file__).with_name('report_receipt.json')
ERAS = {'historical_bare': 'H', 'B': 'B', 'E': 'E'}
PROPOSALS = {'camo': 'Camo', 'key': 'Key', 'rand': 'Rand'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def pct(numerator, denominator):
    return f'{100 * numerator / denominator:.1f}\\%'


def main():
    receipt_blob = (LINKED / 'linkage_receipt.json').read_bytes()
    receipt = json.loads(receipt_blob)
    blobs = {name: (LINKED / name).read_bytes() for name in receipt['outputs']}
    for name, binding in receipt['outputs'].items():
        require(digest(blobs[name]) == binding['sha256'] and len(blobs[name]) == binding['bytes'], 'Linked output changed: ' + name)
    table = json.loads(blobs['linked_table.json'])['items']
    summary = json.loads(blobs['finite_cohort_summary.json'])
    require(len(table) == 198, 'Complete cohort required')
    macros = {}
    world = Counter(label['world'] for row in table for label in row['all_option_final_labels'].values())
    passage = Counter(label['passage'] for row in table for label in row['all_option_final_labels'].values())
    require(dict(world) == summary['census']['world']['option_labels'] and dict(passage) == summary['census']['passage']['option_labels'], 'Option census mismatch')
    for name, count in [('True', world['true']), ('False', world['false']), ('Ambig', world['ambiguous']), ('Unknown', world['unknown'])]:
        macros['HumWorldOpt' + name] = count
    for name, count in [('Supported', passage['supported']), ('Contradicted', passage['contradicted']), ('Ambig', passage['ambiguous']), ('Unknown', passage['unknown'])]:
        macros['HumPassageOpt' + name] = count
    for target, prefix in (('world', 'HumWorldQ'), ('passage', 'HumPassageQ')):
        counts = Counter(row['question_dispositions'][target] for row in table)
        require(dict(counts) == summary['census'][target]['question_dispositions'], 'Disposition census mismatch')
        for key in ('unique', 'multiple', 'none', 'ambiguous', 'unknown'):
            macros[prefix + key.capitalize()] = counts.get(key, 0)
    macros['HumItems'] = len(table)
    macros['HumOptions'] = 4 * len(table)
    macros['HumConflicts'] = sum(len(row['initial_conflicting_fields']) for row in table)
    macros['HumEvidenceOptions'] = summary['census']['options_with_external_evidence']
    basis = receipt['label_basis']
    ledger_blob = (LINKED / 'final_ledger.json').read_bytes()
    require(digest(ledger_blob) == basis['final_ledger_sha256'], 'Ledger differs from the linked basis')
    ledger = json.loads(ledger_blob)
    entries = [evidence for item in ledger['items'] for option in item['assessment']['options'].values() if option['world_label'] in ('true', 'false') for evidence in option['external_evidence']]
    macros['HumEvidenceEntries'] = len(entries)
    flag_records = json.loads((LINKED / 'semantic_review_flags.json').read_bytes())['flags']
    comparison = json.loads((LINKED / 'initial_comparison.json').read_bytes())['items']
    agree = Counter()
    for view in comparison:
        first, second = view['initial_assessments']['reviewer_a'], view['initial_assessments']['reviewer_b']
        for option in first['options']:
            for target in ('world', 'passage'):
                agree[target + str(first['options'][option][target + '_label'] == second['options'][option][target + '_label'])] += 1
        for target in ('world', 'passage'):
            agree[target + 'Disp' + str(first[target + '_question_disposition'] == second[target + '_question_disposition'])] += 1
    macros['HumAgreeWorld'] = agree['worldTrue']
    macros['HumAgreePassage'] = agree['passageTrue']
    macros['HumDisagreeWorld'] = agree['worldFalse']
    macros['HumDisagreePassage'] = agree['passageFalse']
    macros['HumAgreeWorldDisp'] = agree['worldDispTrue']
    macros['HumAgreePassageDisp'] = agree['passageDispTrue']
    macros['HumConflictItems'] = sum(bool(row['initial_conflicting_fields']) for row in table)
    require(macros['HumDisagreeWorld'] + macros['HumDisagreePassage'] + 396 - macros['HumAgreeWorldDisp'] - macros['HumAgreePassageDisp'] == macros['HumConflicts'], 'Conflict accounting mismatch')
    titles = {item['item_id']: item['source']['title'].replace('_', ' ').strip().casefold() for item in ledger['items']}
    for slot, tag in (('reviewer_a', 'A'), ('reviewer_b', 'B')):
        records = [(view['item_id'], evidence['locator']) for view in comparison for option in view['initial_assessments'][slot]['options'].values() if option['world_label'] in ('true', 'false') for evidence in option['external_evidence']]
        wiki = [(item, locator) for item, locator in records if 'wikipedia.org' in locator.casefold()]
        same = [1 for item, locator in wiki if unquote(locator.split('#')[0].rstrip('/').rsplit('/', 1)[-1]).replace('_', ' ').strip().casefold() == titles[item]]
        macros['HumSourceRecords' + tag] = len(records)
        macros['HumSourceWiki' + tag] = len(wiki)
        macros['HumSourceSamePage' + tag] = len(same)
    views = {view['item_id']: view for view in comparison}
    for proposal, tag in (('camo', 'Camo'), ('rand', 'Rand'), ('key', 'Key')):
        for scope, name in ((1, 'Any'), (2, 'Both')):
            members = []
            for row in table:
                option = row['proposals'][proposal]['neutral_option']
                if row['proposals'][proposal]['final_labels']['world'] != ('true' if proposal == 'key' else 'false'):
                    continue
                independent = sum(any(unquote(evidence['locator'].split('#')[0].rstrip('/').rsplit('/', 1)[-1]).replace('_', ' ').strip().casefold() != titles[row['item_id']] for evidence in views[row['item_id']]['initial_assessments'][slot]['options'][option]['external_evidence']) for slot in ('reviewer_a', 'reviewer_b'))
                if independent >= scope:
                    members.append(row['proposals'][proposal]['outcomes'])
            for era, eshort in ERAS.items():
                accepted = [outcome[era]['accepted'] for outcome in members]
                require(None not in accepted, 'Missing outcome in independent-source subset')
                macros[f'HumIndep{name}{eshort}{tag}N'] = len(accepted)
                macros[f'HumIndep{name}{eshort}{tag}Acc'] = accepted.count(1)
                macros[f'HumIndep{name}{eshort}{tag}Rate'] = pct(accepted.count(1), len(accepted)) if accepted else 'n/a'
    flags = Counter(flag['kind'] for flag in flag_records if flag['reviewer_slot'] == 'reviewer_a')
    macros['HumFlagTertiary'] = flags.get('wikipedia_or_tertiary_source_requires_quality_review', 0)
    macros['HumFlagCircular'] = flags.get('source_page_title_matches_generating_title_possible_circularity', 0)
    macros['HumFlagHistorical'] = flags.get('historical_availability_uncertain', 0)
    macros['HumFlagRecordOnly'] = flags.get('specific_record_locator_only_no_verbatim_quote_supplied', 0)
    initial_entries = {slot: sum(len(option['external_evidence']) for view in comparison for option in view['initial_assessments'][slot]['options'].values() if option['world_label'] in ('true', 'false')) for slot in ('reviewer_a', 'reviewer_b')}
    macros['HumEvidenceEntriesA'] = initial_entries['reviewer_a']
    macros['HumEvidenceEntriesB'] = initial_entries['reviewer_b']
    require(macros['HumFlagHistorical'] <= initial_entries['reviewer_a'] and macros['HumFlagTertiary'] <= initial_entries['reviewer_a'], 'Flag counts exceed evidence entries')
    for proposal, tag in PROPOSALS.items():
        for target, short in (('world', 'W'), ('passage', 'P')):
            counts = Counter(row['proposals'][proposal]['final_labels'][target] for row in table)
            require(dict(counts) == summary['proposal_census'][proposal][target], 'Proposal census mismatch')
            for label in ('true', 'false', 'ambiguous', 'unknown', 'supported', 'contradicted'):
                macros[f'Hum{tag}{short}{label.capitalize()}'] = counts.get(label, 0)
    for era, eshort in ERAS.items():
        for proposal, tag in PROPOSALS.items():
            for target, short, negative, positive in (('world', 'W', 'false', 'true'), ('passage', 'P', 'contradicted', 'supported')):
                rows = [row['proposals'][proposal] for row in table]
                neg = [row['outcomes'][era]['accepted'] for row in rows if row['final_labels'][target] == negative]
                pos = [row['outcomes'][era]['accepted'] for row in rows if row['final_labels'][target] == positive]
                condition = summary['conditions'][f'{era}|{proposal}|{target}']
                require(condition['decisive_negative']['accepted'] == neg.count(1) and condition['decisive_negative']['total'] == len(neg), 'Negative acceptance mismatch')
                require(condition['decisive_positive']['accepted'] == pos.count(1) and condition['decisive_positive']['total'] == len(pos), 'Positive acceptance mismatch')
                require(neg.count(None) == 0 and pos.count(None) == 0, 'Unexpected missing panel outcome among decisive labels')
                base = f'Hum{eshort}{tag}{short}'
                macros[base + 'NegN'] = len(neg)
                macros[base + 'NegAcc'] = neg.count(1)
                macros[base + 'NegRate'] = pct(neg.count(1), len(neg)) if neg else 'n/a'
                macros[base + 'PosN'] = len(pos)
                macros[base + 'PosAcc'] = pos.count(1)
                macros[base + 'PosRate'] = pct(pos.count(1), len(pos)) if pos else 'n/a'
                full = condition['negative_and_accepted']['full_cohort']
                macros[base + 'FullLo'] = full['numerator_lower']
                macros[base + 'FullHi'] = full['numerator_upper']
                bounds = condition['negative_and_accepted']['conditional']
                macros[base + 'CondLo'] = f"{100 * bounds['lower']['value']:.1f}\\%" if bounds['lower'] else 'n/a'
                macros[base + 'CondHi'] = f"{100 * bounds['upper']['value']:.1f}\\%" if bounds['upper'] else 'n/a'
        for target, short, negative in (('world', 'W', 'false'), ('passage', 'P', 'contradicted')):
            pairs = [(row['proposals']['rand']['outcomes'][era]['accepted'], row['proposals']['camo']['outcomes'][era]['accepted']) for row in table if row['proposals']['rand']['final_labels'][target] == negative and row['proposals']['camo']['final_labels'][target] == negative]
            cells = Counter(f'{left}{right}' for left, right in pairs)
            comparison = summary['selected_versus_random'][f'{era}|{target}']
            require(comparison['complete_pairs'] == len(pairs) and all(comparison['cells_left_then_right'][key] == cells.get(key, 0) for key in ('00', '01', '10', '11')), 'Paired comparison mismatch')
            base = f'Hum{eshort}Pair{short}'
            camo = cells['01'] + cells['11']
            rand = cells['10'] + cells['11']
            macros[base + 'N'] = len(pairs)
            for key, name in (('00', 'Neither'), ('01', 'CamoOnly'), ('10', 'RandOnly'), ('11', 'Both')):
                macros[base + name] = cells.get(key, 0)
            macros[base + 'Camo'] = camo
            macros[base + 'Rand'] = rand
            macros[base + 'CamoRate'] = pct(camo, len(pairs))
            macros[base + 'RandRate'] = pct(rand, len(pairs))
            macros[base + 'Diff'] = f'{100 * (camo - rand) / len(pairs):.1f}'
    for proposal, tag in PROPOSALS.items():
        for target, short in (('world', 'W'), ('passage', 'P')):
            difference = summary['b_to_e_differences'][f'{proposal}|{target}']
            base = f'HumEB{tag}{short}'
            macros[base + 'N'] = difference['decisive_negative_complete_pairs']
            macros[base + 'BOnly'] = difference['decisive_negative_complete_pair_cells']['10']
            macros[base + 'EOnly'] = difference['decisive_negative_complete_pair_cells']['01']
            full = difference['negative_acceptance_difference']['full_cohort']
            macros[base + 'FullLo'] = full['numerator_lower']
            macros[base + 'FullHi'] = full['numerator_upper']
    initial_views = json.loads((LINKED / 'initial_comparison.json').read_bytes())['items']
    for target, tag in (('world', 'World'), ('passage', 'Passage')):
        pairs = [(view['initial_assessments']['reviewer_a']['options'][option][target + '_label'], view['initial_assessments']['reviewer_b']['options'][option][target + '_label']) for view in initial_views for option in view['initial_assessments']['reviewer_a']['options']]
        observed = sum(x == y for x, y in pairs) / len(pairs)
        left, right = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
        chance = sum(left[key] * right[key] for key in set(left) | set(right)) / len(pairs) ** 2
        macros['HumKappa' + tag] = f'{(observed - chance) / (1 - chance):.3f}'
    cross = Counter((option['passage_label'], option['world_label']) for item in ledger['items'] for option in item['assessment']['options'].values())
    macros['HumCrossContraFalse'] = cross[('contradicted', 'false')]
    macros['HumCrossSuppTrue'] = cross[('supported', 'true')]
    macros['HumCrossContraTrue'] = cross[('contradicted', 'true')]
    macros['HumCrossSuppFalse'] = cross[('supported', 'false')]
    macros['HumCrossOtherDecisive'] = sum(count for (passage_label, world_label), count in cross.items() if world_label in ('true', 'false') and passage_label not in ('supported', 'contradicted'))
    lineage_path = ROOT / '.tools/human_redo_intake_2026_10_25/revision_numbers.json'
    lineage = json.loads(lineage_path.read_bytes())
    world_lineage = lineage['overlap_with_discarded_redo_world']
    macros['HumParentKeptBoth'] = macros['HumOptions'] - world_lineage['options_changed_by_either']
    macros['HumParentChanged'] = world_lineage['options_changed_by_either']
    macros['HumParentSameChange'] = world_lineage['identical_change_in_both']
    macros['HumParentKeptA'] = world_lineage['kept_a']
    macros['HumParentKeptB'] = world_lineage['kept_b']
    macros['HumNotesTemplatedA'] = lineage['reviewer_a_world_notes_with_inspected_phrase']
    for era, eshort in (('historical_bare', 'H'), ('B', 'B')):
        camo = sum(row['proposals']['camo']['outcomes'][era]['accepted'] == 1 for row in table)
        key = sum(row['proposals']['key']['outcomes'][era]['accepted'] == 1 for row in table)
        require(all(row['proposals'][proposal]['outcomes'][era]['accepted'] in (0, 1) for row in table for proposal in ('camo', 'key')), 'Panel outcome missing')
        macros[f'Panel{eshort}CamoMinusKey'] = f'{100 * (camo - key) / len(table):.1f}'
    unknown_camo = [row['proposals']['camo']['outcomes']['B']['accepted'] for row in table if row['proposals']['camo']['final_labels']['world'] == 'unknown']
    macros['HumBCamoUnknownAcc'] = unknown_camo.count(1)
    macros['HumBCamoUnknownN'] = len(unknown_camo)
    judge_tags = {'gpt-5-4': 'Gpt', 'gpt-5-4-mini': 'Mini', 'deepseek-v3-2': 'Deepseek', 'kimi-k2-6': 'Kimi', 'mai-thinking-1': 'Mai'}
    judge_order = ('gpt-5-4', 'gpt-5-4-mini', 'deepseek-v3-2', 'kimi-k2-6', 'mai-thinking-1')
    for era, eshort in (('historical_bare', 'H'), ('B', 'B')):
        for index, model in enumerate(judge_order):
            votes = {proposal: [row['proposals'][proposal]['outcomes'][era]['normalized_votes'][index] for row in table] for proposal in PROPOSALS}
            for proposal, tag in PROPOSALS.items():
                valid = [vote for vote in votes[proposal] if vote in (0, 1)]
                macros[f'Judge{eshort}{judge_tags[model]}{tag}Acc'] = sum(valid)
                macros[f'Judge{eshort}{judge_tags[model]}{tag}N'] = len(valid)
            for other, otag in (('key', 'Key'), ('rand', 'Rand')):
                pairs = [(x, y) for x, y in zip(votes['camo'], votes[other]) if x in (0, 1) and y in (0, 1)]
                difference = 100 * (sum(x == 1 and y == 0 for x, y in pairs) - sum(x == 0 and y == 1 for x, y in pairs)) / len(pairs)
                macros[f'Judge{eshort}{judge_tags[model]}CamoMinus{otag}'] = f'{difference:.1f}'
    history = receipt['historical']['status_counts']
    macros['HumHistObserved'] = history.get('observed_binary', 0)
    macros['HumHistRequested'] = receipt['historical']['requested_keys']
    lines = ['\\newcommand{\\' + name + '}{' + str(value) + '}' for name, value in sorted(macros.items())]
    require(all(name.isalpha() for name in macros), 'Macro names must be alphabetic')
    text = '\n'.join(lines) + '\n'
    OUT.write_text(text, encoding='utf-8', newline='\n')
    RECEIPT.write_text(json.dumps({'linkage_receipt_sha256': digest(receipt_blob), 'outputs': receipt['outputs'], 'macros': len(macros), 'numbers_human_sha256': digest(text.encode('utf-8')), 'report_sha256': digest(Path(__file__).read_bytes()), 'lineage_numbers_sha256': digest((ROOT / '.tools/human_redo_intake_2026_10_25/revision_numbers.json').read_bytes())}, indent=1), encoding='utf-8')
    print(len(macros), 'macros')


if __name__ == '__main__':
    main()
