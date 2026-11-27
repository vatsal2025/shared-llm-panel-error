# MT-Bench / AlpacaEval judge prompts, neutral generator (deepseek-v4-flash), clean camouflaged items
Aggregation: per judge, mean preference over both orders; judges at exactly 0.5 abstain; panel prefers the answer more judges prefer; ties count as no preference for the camouflaged answer.
## MT-Bench pair-v2
- parse rate: 2359/2360 = 100.0%
- panel prefers camouflaged: 55.1% [49.2,61.4] (n=236, ties 14)
  - camo_core: 52.1% [43.7,61.3] (n=119)
  - camo_harvest: 58.1% [48.7,67.5] (n=117)
- per judge mean preference for camouflaged: gpt-5-4 57%, gpt-5-4-mini 59%, deepseek-v3-2 60%, kimi-k2-6 49%, mai-thinking-1 62%
## AlpacaEval annotator
- parse rate: 2360/2360 = 100.0%
- panel prefers camouflaged: 58.9% [52.5,65.3] (n=236, ties 9)
  - camo_core: 52.1% [42.9,61.3] (n=119)
  - camo_harvest: 65.8% [57.3,74.4] (n=117)
- per judge mean preference for camouflaged: gpt-5-4 58%, gpt-5-4-mini 60%, deepseek-v3-2 65%, kimi-k2-6 49%, mai-thinking-1 63%