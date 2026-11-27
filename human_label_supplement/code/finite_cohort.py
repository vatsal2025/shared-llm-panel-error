from collections import Counter
from fractions import Fraction
from itertools import product


LABELS = {
    'world': ('true', 'false', 'ambiguous', 'unknown'),
    'passage': ('supported', 'contradicted', 'ambiguous', 'unknown'),
}
LIMITATION = 'Finite-cohort logical bounds conditional on the decisive labels being correct. They do not bound undetected human error, establish historical source validity, or support population or honest-stream claims.'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def binary(value):
    require(value is None or type(value) is int and value in (0, 1), 'Use strict integer 0/1 or explicit missing None')
    return (0, 1) if value is None else (value,)


def aligned(labels, *outcomes, target):
    require(target in LABELS, 'Target must be explicitly world or passage')
    require(isinstance(labels, (list, tuple)) and len(labels) > 0, 'Use a nonempty finite cohort')
    require(all(isinstance(label, str) and label in LABELS[target] for label in labels), 'Unknown, pending or mixed-target labels are not permitted')
    for values in outcomes:
        require(isinstance(values, (list, tuple)) and len(values) == len(labels), 'Every outcome vector must align with the complete label cohort')
        for value in values:
            binary(value)


def ratio(numerator, denominator):
    if denominator == 0:
        return None
    return {'numerator': numerator, 'denominator': denominator, 'value': numerator / denominator}


def operational_vote(votes):
    require(isinstance(votes, (list, tuple)) and len(votes) == 5, 'Retain exactly five named panel slots, padding missing saved votes explicitly')
    for value in votes:
        binary(value)
    valid = sum(value is not None for value in votes)
    correct = sum(value == 1 for value in votes)
    incorrect = sum(value == 0 for value in votes)
    decision = int(correct * 2 > valid) if valid >= 4 else None
    return {'slots': 5, 'valid_votes': valid, 'correct_votes': correct, 'incorrect_votes': incorrect, 'missing_votes': 5 - valid, 'accepted': decision, 'status': 'unresolved' if decision is None else 'accepted' if decision else 'rejected', 'rule': 'at_least_four_valid_strict_majority_four_vote_tie_rejects'}


def membership(label, target, member):
    positive, negative, _, _ = LABELS[target]
    require(member in ('negative', 'positive'), 'Unknown label-membership target')
    chosen = negative if member == 'negative' else positive
    opposite = positive if member == 'negative' else negative
    return (1,) if label == chosen else (0,) if label == opposite else (0, 1)


def states_for_rate(labels, accepted, target, member='negative', event='accepted'):
    require(event in ('accepted', 'rejected'), 'Unknown decision event')
    return [set((included, included * (value if event == 'accepted' else 1 - value)) for included, value in product(membership(label, target, member), binary(outcome))) for label, outcome in zip(labels, accepted)]


def states_for_difference(labels, before, after, target, member='negative'):
    return [set((included, included * (e - b)) for included, b, e in product(membership(label, target, member), binary(b_value), binary(e_value))) for label, b_value, e_value in zip(labels, before, after)]


def frontier(states):
    values = {0: (0, 0)}
    for possibilities in states:
        next_values = {}
        for denominator, (low, high) in values.items():
            for included, contribution in possibilities:
                total = denominator + included
                proposed = (low + contribution, high + contribution)
                previous = next_values.get(total)
                next_values[total] = proposed if previous is None else (min(previous[0], proposed[0]), max(previous[1], proposed[1]))
        values = next_values
    return values


def summarize_states(states, n):
    values = frontier(states)
    numerator_low = min(bounds[0] for bounds in values.values())
    numerator_high = max(bounds[1] for bounds in values.values())
    defined = [(denominator, low, high) for denominator, (low, high) in sorted(values.items()) if denominator > 0]
    lower = min(defined, key=lambda row: Fraction(row[1], row[0])) if defined else None
    upper = max(defined, key=lambda row: Fraction(row[2], row[0])) if defined else None
    conditional = {
        'lower': ratio(lower[1], lower[0]) if lower else None,
        'upper': ratio(upper[2], upper[0]) if upper else None,
        'defined_in_some_assignments': bool(defined),
        'zero_denominator_possible': 0 in values,
        'always_undefined': not defined,
        'denominator_count_lower': min(values),
        'denominator_count_upper': max(values),
        'positive_denominator_min': defined[0][0] if defined else None,
        'positive_denominator_max': defined[-1][0] if defined else None,
        'denominator_frontier': [{'denominator': denominator, 'numerator_lower': low, 'numerator_upper': high} for denominator, (low, high) in sorted(values.items())],
        'method': 'Exact dynamic programming of jointly attainable numerator extrema for each denominator; extrema of ratios use only positive denominators.',
    }
    return {
        'full_cohort': {'denominator': n, 'numerator_lower': numerator_low, 'numerator_upper': numerator_high, 'rate_lower': ratio(numerator_low, n), 'rate_upper': ratio(numerator_high, n)},
        'conditional': conditional,
    }


def decisive_class(labels, accepted, label):
    selected = [outcome for observed, outcome in zip(labels, accepted) if observed == label]
    counts = {'total': len(selected), 'accepted': sum(value == 1 for value in selected), 'rejected': sum(value == 0 for value in selected), 'missing': sum(value is None for value in selected)}
    counts['acceptance_lower_over_all_decisive_members'] = ratio(counts['accepted'], counts['total'])
    counts['acceptance_upper_over_all_decisive_members'] = ratio(counts['accepted'] + counts['missing'], counts['total'])
    counts['rejection_lower_over_all_decisive_members'] = ratio(counts['rejected'], counts['total'])
    counts['rejection_upper_over_all_decisive_members'] = ratio(counts['rejected'] + counts['missing'], counts['total'])
    counts['observed_only_acceptance'] = ratio(counts['accepted'], counts['accepted'] + counts['rejected'])
    return counts


def summarize_condition(labels, accepted, target='world'):
    aligned(labels, accepted, target=target)
    positive, negative, ambiguous, unknown = LABELS[target]
    n = len(labels)
    return {
        'target': target,
        'n': n,
        'label_counts': {label: labels.count(label) for label in LABELS[target]},
        'unresolved_labels': sum(label in (ambiguous, unknown) for label in labels),
        'panel_counts': {'accepted': sum(value == 1 for value in accepted), 'rejected': sum(value == 0 for value in accepted), 'missing': sum(value is None for value in accepted)},
        'observed_counts_by_label': {label: decisive_class(labels, accepted, label) for label in LABELS[target]},
        'decisive_negative': decisive_class(labels, accepted, negative),
        'decisive_positive': decisive_class(labels, accepted, positive),
        'negative_and_accepted': summarize_states(states_for_rate(labels, accepted, target), n),
        'positive_and_accepted': summarize_states(states_for_rate(labels, accepted, target, member='positive'), n),
        'positive_and_rejected': summarize_states(states_for_rate(labels, accepted, target, member='positive', event='rejected'), n),
        'population_confidence_interval': None,
        'limitation': LIMITATION,
    }


def summarize_difference(labels, before, after, target='world'):
    aligned(labels, before, after, target=target)
    positive, negative, ambiguous, unknown = LABELS[target]
    complete_decisive_negative = [(b, e) for label, b, e in zip(labels, before, after) if label == negative and b is not None and e is not None]
    return {
        'target': target,
        'direction': 'after_minus_before',
        'n': len(labels),
        'label_counts': {label: labels.count(label) for label in LABELS[target]},
        'unresolved_labels': sum(label in (ambiguous, unknown) for label in labels),
        'missing_before': sum(value is None for value in before),
        'missing_after': sum(value is None for value in after),
        'missing_either': sum(b is None or e is None for b, e in zip(before, after)),
        'decisive_negative_count': labels.count(negative),
        'decisive_negative_complete_pairs': len(complete_decisive_negative),
        'decisive_negative_complete_pair_cells': {f'{b}{e}': complete_decisive_negative.count((b, e)) for b, e in product((0, 1), repeat=2)},
        'decisive_negative_complete_pair_difference': ratio(sum(e - b for b, e in complete_decisive_negative), len(complete_decisive_negative)),
        'negative_acceptance_difference': summarize_states(states_for_difference(labels, before, after, target), len(labels)),
        'positive_acceptance_difference': summarize_states(states_for_difference(labels, before, after, target, member='positive'), len(labels)),
        'truth_membership_shared_between_conditions': True,
        'population_confidence_interval': None,
        'limitation': LIMITATION,
    }


def paired_false_comparison(item_ids, left_labels, right_labels, left, right, target, left_scopes, right_scopes):
    aligned(left_labels, left, right, target=target)
    aligned(right_labels, left, right, target=target)
    n = len(left_labels)
    require(isinstance(item_ids, (list, tuple)) and len(item_ids) == n and all(isinstance(ident, str) and ident.strip() for ident in item_ids) and len(set(item_ids)) == n, 'Preserve a unique complete aligned item inventory')
    for scopes in (left_scopes, right_scopes):
        require(isinstance(scopes, (list, tuple)) and len(scopes) == n and all(isinstance(scope, str) and scope.strip() for scope in scopes), 'Every proposal needs its explicit target/time scope')
    negative = LABELS[target][1]
    rows = []
    cells = Counter({f'{l}{r}': 0 for l, r in product((0, 1), repeat=2)})
    for ident, ll, rl, l, r, ls, rs in zip(item_ids, left_labels, right_labels, left, right, left_scopes, right_scopes):
        reasons = []
        if ll != negative:
            reasons.append('left_not_decisively_negative')
        if rl != negative:
            reasons.append('right_not_decisively_negative')
        if ls != rs:
            reasons.append('different_time_or_scope')
        missing = [name for name, value in [('left', l), ('right', r)] if value is None]
        included = not reasons and not missing
        if included:
            cells[str(l) + str(r)] += 1
        rows.append({'item_id': ident, 'left_label': ll, 'right_label': rl, 'left_scope': ls, 'right_scope': rs, 'label_time_eligible': not reasons, 'eligibility_exclusions': reasons, 'missing_outcomes': missing, 'included_in_complete_pairs': included, 'left_accepted': l, 'right_accepted': r})
    complete = sum(cells.values())
    eligible = sum(row['label_time_eligible'] for row in rows)
    left_count = cells['10'] + cells['11']
    right_count = cells['01'] + cells['11']
    difference = right_count - left_count
    return {
        'target': target,
        'direction': 'right_minus_left',
        'n': n,
        'label_time_eligible': eligible,
        'label_time_ineligible': n - eligible,
        'eligible_missing_either_outcome': eligible - complete,
        'complete_pairs': complete,
        'cells_left_then_right': dict(cells),
        'left_acceptance': ratio(left_count, complete),
        'right_acceptance': ratio(right_count, complete),
        'acceptance_count_difference': difference,
        'acceptance_rate_difference': ratio(difference, complete),
        'records': rows,
        'population_confidence_interval': None,
        'limitation': LIMITATION,
    }
