# FTX: where ensemble independence comes from

This is the code for the study in `paper/main.tex`. Hypotheses, success bars and every deviation are recorded in `PREREGISTRATION.md`. That file was committed before any intervention result was looked at; check `git log -- eval/ftx/PREREGISTRATION.md`.

## Pipeline

| Step | Command | Output |
|---|---|---|
| Build items (13 benchmarks, seed 42) | `python eval/ftx/bench.py all` | `data/items.jsonl` |
| Scoring unit tests | `python eval/ftx/test_scoring.py` | 15/15 pass |
| Collect one arm | `python eval/ftx/collect.py --arm cot [--k 5] [--per-bench 100] [--models a,b] [--tag x]` | `data/raw/<arm>[__tag].jsonl` |
| Re-run length-capped calls | `python eval/ftx/collect.py --arm cot --models kimi-k2-6 --retry-length 64000 --tag len64k` | `data/raw/cot__len64k.jsonl` |
| Main analysis | `python eval/ftx/analyze.py [--models all]` | `data/report.{md,json}` |
| Law + selection (H7/H8) | `python eval/ftx/law.py [--estimator mm\|phi]` | `data/law_report.{md,json}` |
| Extraction audit | `python eval/ftx/audit_extraction.py` | `data/audit_extraction.md` |
| Figures | `python eval/ftx/figures.py` | `paper/figs/*.pdf` |

Set `FTX_EXCLUDE_TAGS=len64k` to reproduce the analysis without the length re-runs. Set `FTX_ALIASES=grok-4=grok-4|grok-4-b` to spread one model's calls over several deployments; results are still recorded under the model name.

## Arms

| Arm | What changes | Scope |
|---|---|---|
| `cot` | baseline step-by-step reasoning; `--k 5` adds independent samples | all items; k=5 on the 100/bench subset |
| `strat_backward`, `strat_elimination`, `strat_formal`, `strat_decompose`, `strat_skeptic` | assigned reasoning method | all items |
| `pot` | model writes a Python program; we execute it (`python -I`, 15 s timeout, temp dir) | all items |
| `perm` | option order shuffled per model and sample | multiple-choice items |
| `debate` | Du et al. round 2 over the five round-1 answers | 100/bench subset |
| `moa` | GPT-5.4 aggregates the five responses | 100/bench subset |

## Record format (`data/raw/*.jsonl`)

Each line has these fields:
- `qid`, `bench`, `model`, `arm`, `s`: sample index
- `perm`: option permutation, if any
- `text`: full response
- `ans`: extracted, canonical answer
- `tokens`, `completion_tokens`, `latency`
- `finish`: `stop`, `length` or `content_filter`
- `error`: on failure
- `exec_out`: PoT only

## Scoring rules

- Every prompt asks for a final `Answer: X` line. Extraction falls back to `\boxed{}`, bold text, `<solution>` tags, and repeated-letter answers.
- Math answers are compared and vote-clustered with math-verify.
- Missing, refused, filtered or truncated responses count as wrong.
- The independent audit (GPT-5.4-mini re-extraction on 343 stratified responses) agrees on correctness 99.4% of the time, κ = 0.982.

## Models

| Model | Deployment |
|---|---|
| GPT-5.4, gpt-oss-120b, DeepSeek-V3.2, Kimi-K2.6, Grok-4, Llama-3.3-70B, Llama-4-Maverick, Phi-4-reasoning, MAI-Thinking-1 | Azure AI Foundry deployments |
| Gemma-4-31B | Google Generative Language API |

Every model gets the same system prompt and the same user prompt, at temperature 1.0. Providers' default reasoning settings are used. Token caps are 12k (24k for hard math/science); Kimi gets 32k, plus a 64k re-run for calls that hit the cap.

## Known limitations

- Kimi-K2.6 hits its token cap on about 7% of calls. These are reported, then re-run at 64k.
- Azure content filtering blocks about 1% of some models' calls.
- The LiveBench release on the hub dates from 2024 and pre-dates every model. `fresh2026` (AIME 2026, HMMT Feb 2026) is the contamination control.
- Claude and Mistral models are not in the pool because the subscription's credits did not cover them.
