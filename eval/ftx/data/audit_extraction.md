# Extraction audit
Independent extractor: gpt-5-4-mini; 343 responses stratified by benchmark × model; arms cot/strategies/permutation.
- correctness agreement: 99.4%  (Cohen's κ = 0.982)
- accuracy by our extractor 79.6% vs by independent extractor 79.0%
- our extractor marks wrong but judge marks right: 0
- our extractor marks right but judge marks wrong: 2
- judge says response committed to no answer: 0

## Disagreements by benchmark

- musr: 2

## Disagreement examples

- musr gemma-4-31b-it cot: ours='B' judge=None ours_ok=True judge_ok=False
- musr deepseek-v3-2 cot: ours='B' judge=None ours_ok=True judge_ok=False