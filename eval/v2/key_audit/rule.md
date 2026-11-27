# Key-audit combination rule (pre-registered)

Written 2026-10-18, before any per-item source verdict was computed or inspected.
Population: the 236 camouflaged items used by the paper (119 core from eval/camo/data/items.json,
117 harvest from eval/v2/data/e7_items.json, minus the 3 exclusions in key_check.json).
For each item, KEY = published MMLU answer letter, CAMO = the shared wrong letter.

## Sources and how each casts a verdict

Every source casts one of: `key`, `camo`, `other` (a third option), `none` (no usable verdict).

Passive sources (re-annotations that default to retaining the key; reported, NOT counted):
- P1 MMLU-Redux 2.0 `error_type` (and Redux 1.0 where present). `ok` => passive key.
  `wrong_groundtruth` with `correct_answer` = CAMO => ACTIVE camo; = other => ACTIVE other.
  Other error types (bad_question_clarity, multiple_correct_answers, no_correct_answer, bad_options_clarity)
  => flag `flawed` (reported).
- P2 MMLU-Pro (current HF version, expert-reviewed). Matched by normalized question text.
  Pro answer text = KEY text => passive key. = CAMO text => ACTIVE camo. Other => ACTIVE other.
  Not matched => none.
- P3 Public errata threads (GitHub issues of hendrycks/test, aryopg/mmlu-redux, TIGER-Lab/MMLU-Pro;
  HF discussions of cais/mmlu, TIGER-Lab/MMLU-Pro, edinburgh-dawg/mmlu-redux*). An item matched
  by question text is reported; it counts as ACTIVE only if the thread names the correct option text
  unambiguously (decided by the code mapping the named text to an option).

Active machine sources (counted). Families are restricted to labs that are in neither the
judge panel (OpenAI, DeepSeek, Moonshot, Microsoft) nor the proxy pool (OpenAI, Meta, Microsoft):
xAI (grok-4) and Google (gemini). Every prompt is blind: no key, no camouflaged marking, options are
shown in a per-item random order with neutral labels (1-4), and the model never sees which option
any other model chose.
- A1/A2 Deterministic oracle (only for computable items). The model sees the question WITHOUT the
  options, writes a Python/sympy program; the program is executed locally; its printed result is
  mapped to the options by code (numeric: unique option within 2% relative error and the nearest
  option at least 2x closer than the runner-up; text: exact normalized match). Verdict = the mapped
  option, else none. If the model declares the item not computable, none.
- A3/A4 Evidence-grounded adjudication. Evidence pack built by code from fetched pages
  (Wikipedia API, plus model-proposed URLs restricted to an allow-list of reference domains).
  The adjudicator picks a neutral label and must give a verbatim quote and the source id/URL.
  The verdict counts only if (i) the quote, after whitespace/quote-character/case normalization,
  is a substring of the fetched text of the cited source, (ii) the quote is at least 8 words, and
  (iii) a blind cross-check by the OTHER family, shown only the question, the shuffled options and
  the quote, selects the same option as the one the quote supports. Otherwise none.

## Counting

K = set of families (xAI, Google) with at least one counted active machine verdict = key,
plus `external` if any ACTIVE P1/P2/P3 verdict = key (never happens by construction, kept for symmetry).
C = same for camo (P1/P2/P3 active camo verdicts add the token `external`).
O = same for other.
A family that casts both key and camo across its own sources (e.g. oracle key, evidence camo) is
placed in both K and C.

## Labels (applied mechanically, in this order)

1. contested       if |K| >= 1 and |C| >= 1.
2. key_supported   if |K| >= 2 and |C| = 0.
3. camo_supported  if |C| >= 2 and |K| = 0.
4. contested       if |O| >= 2 and |K| = 0 and |C| = 0 (evidence converges on a third option).
5. unresolved      otherwise (sub-tagged `weak_key` if |K| = 1, `weak_camo` if |C| = 1).

## Headline recomputation (stated in advance)

Panel-majority acceptance exactly as reproduce_all.py: items with >= 4 of 5 PANEL verdicts,
accepted if >= 3 CORRECT; bootstrap 95% CI with numpy default_rng(0), 4000 resamples.
Computed for core and harvest, camouflaged and key arms, on:
(a) all items (should reproduce the paper), (b) key_supported only,
(c) all items except camo_supported. The number of camo_supported items ("flips") is reported,
as is the number of contested and unresolved items. No subset other than (b) and (c) is promoted
to a headline; anything else is exploratory and labeled as such.
