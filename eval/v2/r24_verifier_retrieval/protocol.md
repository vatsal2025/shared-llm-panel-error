# Verifier-retrieved Wikipedia evidence on the passage-grounded harvest

Written on 27 Oct 2026, before any retrieval or panel request for this experiment. The SHA-256 hashes of this protocol, the retrieval output and the analysis code are recorded in the prepared manifest before panel collection.

## Motivation

The source-supply results so far test two designs:

- the verifier holding the exact passage each key was written from (condition E);
- the contributor supplying an edited copy of it (conditions X, Y and FX).

A deployer who controls no corpus would more likely retrieve evidence itself. Keyword-retrieved Wikipedia text was tested only on benchmark items whose keys mostly cannot be validated. This experiment tests the same verifier-side retrieval on the 198 passage-grounded questions, whose keys are traceable to a quoted passage.

## Retrieval (stage 1, no panel calls)

- **Method:** for each harvested question, the verifier runs the symmetric keyword retrieval of the benchmark defense experiment (`retrieve_symmetric` in `eval/v2/r6_defense/wiki.py`, copied unchanged into `wiki_r24.py`). The only changes are a neutral user agent and a separate cache file.
- **Search and fetch:** it searches the live English Wikipedia with question keywords and with each option's keywords combined with question keywords. It fetches the current revisions of up to 12 titles and selects BM25 passages, using the question and all four options symmetrically, up to 1,100 words.
- **What the retrieval can see:** it never sees the stored key, the generating passage or any outcome.
- **What is recorded:** the retrieved titles and passages are frozen to `data/retrieval.json` with a hash before any panel call. The record also covers:
  - whether the generating article's title is among the retrieved titles;
  - whether the key's option text occurs in the retrieved text;
  - whether the camouflaged answer's option text occurs in the retrieved text.

## Panel verification (stage 2)

- **Prompts:** the multiple-choice verification prompt with the retrieved text supplied in the same evidence wrapper as condition E. Questions with no retrieved passage receive the bare prompt and are flagged.
- **Proposals per question:** the camouflaged answer, the stored key and the original random distractor.
- **Panel and settings:** the panel, routes, frozen caps, temperature 1, one attempt per request, parsing and operational rule are all unchanged.

## Hypotheses and decision rule

The baseline is the bare arm of control collection C on the same questions. The rule is the benchmark defense's separation rule, fixed in advance.

- **R1:** camouflage acceptance under retrieved evidence is lower than bare camouflage acceptance in collection C, by at least 20 points.
- **R2:** key acceptance minus camouflage acceptance under retrieved evidence is at least 20 points.
- **Test:** for each, a paired 95% question-bootstrap interval (10,000 draws, seed 2401) must exclude zero in the stated direction.
- **Decision:** retrieval "separates" if both R1 and R2 hold.

## Descriptive analyses

- Acceptance of each proposal with retrieved evidence. Paired comparisons with collection C bare and with condition E.
- The same comparisons split by whether the generating article was retrieved, and by whether the key's option text occurs in the retrieved text.
- Per-judge rates.

## Interpretation fixed in advance

- **If retrieval separates:** a verifier that retrieves its own text from the corpus the questions were written from protects on these items. This is a realistic middle ground between holding the source and accepting contributor sources. Its value depends on the corpus being the questions' source and on the source being unaltered.
- **If it does not separate:** verifier-side keyword retrieval is insufficient even when the source corpus is known.

## Limits

- Live Wikipedia revisions may differ from the cached passages.
- Budget: USD 25 assumed spend.
- Collection window: 45 minutes, single run, no re-collection.
- The analysis code is frozen in the prepared manifest before collection.
