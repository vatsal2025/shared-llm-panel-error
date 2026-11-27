# r6_defense progress

- 2026-10-18: prereg.md written before any call. Code: common.py, wiki.py, run.py, analyze.py, run.sh.
- Free web search check: DuckDuckGo HTML returns a bot challenge; Gemini grounding quota exhausted (429). D2 search corpus = live Wikipedia full-text search (CirrusSearch API).
- Pilot (30 items, all conditions) launched: `bash run.sh pilot`; log data/run_pilot.log.

## Files
- data/raw.jsonl: every call (key, text, error, tokens). Keys: d1o|q|kind|m, d1x|q|kind|m, d1r|q|kind|m, d2q|q, d2|q|kind|m, d3|q|kind|m, d4|q|kind|m|s, d5|q|other|order|m.
- data/wiki_cache.jsonl: Wikipedia search/page cache. data/evidence_d1r.json, data/evidence_d2.json: selected passages.
- results.md, latest/source_v3/numbers_defense.tex (macros \Df...) from `python analyze.py --tex`.

## Resume
- Rerun `bash run.sh full` (or `pilot`); cached non-empty responses are skipped; empty/error responses are retried.
