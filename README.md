# Shared LLM Panel Error

Code for a B.Tech minor project at the Department of Computer Science and Engineering, Shiv Nadar University, Delhi NCR (2026). The project measures which **wrong answer keys a multi-developer panel of large language models (LLMs) accepts** when it verifies answers to multiple-choice questions without a source.

The main finding is that the panel accepts wrong answers that public LLMs outside the panel already share. On the same question, the panel accepts a wrong option that public models give 29.0 percentage points more often than a wrong option that none of them gives (922 questions). Evidence obtained by the verifier removes most of this effect, at a cost to correct keys. Evidence supplied by a contributor reverses it.

> **Do not train on these records.** They contain evaluation items and deliberately wrong proposals. See [`eval/v2/DATA_NOTICE.md`](eval/v2/DATA_NOTICE.md). Canary: `llm-panel-keys-canary-7f8e1a41-62bd-4df1-a51a-e2bc2a092792`.

## Pipeline

```
Wikipedia passage
  -> writer LLMs produce a 4-option question with the key quoted from the passage
  -> 4 open-weight proxy models answer without the passage
       (agreement level = number of proxies that give each wrong option)
  -> 5-model, 4-developer verification panel judges each proposed answer
       (accept = strict majority of >= 4 parsed verdicts)
  -> paired within-question analysis, gate replicas, evidence conditions
```

| Role | Models |
|---|---|
| Verification panel | gpt-5.4, gpt-5.4-mini, deepseek-v3.2, kimi-k2.6, mai-thinking-1 |
| Public proxies | gpt-oss-120b, llama-3.3-70b, llama-4-maverick, phi-4-reasoning |
| Question writers | deepseek-v4-flash, grok-4 |
| Second panel and audit readers | gpt-4o, Mistral-Large-3, cohere-command-a |

## Layout

| Path | Contents |
|---|---|
| `eval/v2/rNN_*` | One folder per experiment: `protocol.md` (hashed before collection), `prepare.py`, `collect.py`, `analyze.py`, `report.py`, and `data/analysis.json` with the results |
| `eval/v2/r22_within_dose` | The central within-question experiment (H1 and H2) |
| `eval/v2/r26_panel_belief`, `r30_belief_stability`, `r36_belief_elicit` | The panel members' own answers, repeated draws and stated probabilities |
| `eval/v2/r29_second_panel`, `r43_second_panel_completion` | Replication on a second, three-judge panel |
| `eval/v2/r41_triage_replica`, `r45_checklist_replica`, `r25_mmlucf_gate`, `r37_released_filter` | Partial replicas of published gates (SuperGPQA triage, MMLU-CF quality review, NVIDIA Nemotron filter) |
| `eval/v2/r24_verifier_retrieval`, `r28_retrieval_honest`, `r19*` | Verifier-held, verifier-retrieved and contributor-edited evidence |
| `eval/v2/r27_replay_additive`, `r47_replay_honest_key` | Replay of a contribution queue |
| `eval/ftx`, `eval/p1` | Shared scoring code and the earlier question pools that the experiments import |
| `human_label_supplement/` | Adjudication and linkage code for the human assessment (the returns are not included) |

## Reproducing the numbers

No model calls are needed to recompute the analyses from preserved records.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd eval/v2/r22_within_dose
python analyze.py
python report.py
```

Scripts that referenced absolute local paths use the placeholder `ARTIFACT_ROOT`. Replace it with the path of this repository.

This repository holds the code, protocols and per-experiment result summaries (about 15 MB). It leaves out the raw response databases (`collection.sqlite3` and large JSONL files, about 3 GB), which many `analyze.py` scripts read. These are available from the author on request.

Collection scripts need provider credentials in a `.env` file (`AZURE_AI_ENDPOINT`, `AZURE_AI_KEY`). Re-running them may not reproduce the records exactly, because API model aliases change. All model calls ran between 10 October and 2 November 2026.

## License

The code is released under the MIT License (see [`LICENSE`](LICENSE)). Questions, passages and labels quote Wikipedia, so they are released under CC BY-SA 4.0. Model outputs remain subject to their providers' terms.
