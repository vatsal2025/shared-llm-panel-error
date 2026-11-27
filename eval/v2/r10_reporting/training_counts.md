The frozen inputs reproduce every saved training statistic and evaluation membership for all 16 saved trained arms. This reconstruction runs no training or model inference and changes no original input, result, estimate, or scientific summary.

The assigned full-dose split has 165 camouflaged and 600 ordinary pairs per seed. Gold retains all 765. Panel drops unresolved panel ties and retains 732--740. The saved name `camo_trained` means dose-assigned camouflage, including ties skipped by panel training; it does not mean every evaluated item entered the optimizer.

| Arm | Assigned camo / ordinary | Kept camo / ordinary | Kept total | Dropped ties camo / ordinary | Inverted camo / ordinary | Audited |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| panel_s0 | 165 / 600 | 146 / 588 | 734 | 19 / 12 | 93 / 13 | 0 |
| gold_s0 | 165 / 600 | 165 / 600 | 765 | 0 / 0 | 0 / 0 | 0 |
| panel_s1 | 165 / 600 | 145 / 587 | 732 | 20 / 13 | 89 / 12 | 0 |
| gold_s1 | 165 / 600 | 165 / 600 | 765 | 0 / 0 | 0 / 0 | 0 |
| panel_s2 | 165 / 600 | 154 / 586 | 740 | 11 / 14 | 98 / 14 | 0 |
| gold_s2 | 165 / 600 | 165 / 600 | 765 | 0 / 0 | 0 / 0 | 0 |
| panel_s3 | 165 / 600 | 147 / 586 | 733 | 18 / 14 | 96 / 14 | 0 |
| gold_s3 | 165 / 600 | 165 / 600 | 765 | 0 / 0 | 0 / 0 | 0 |
| panel_s4 | 165 / 600 | 150 / 589 | 739 | 15 / 11 | 96 / 16 | 0 |
| gold_s4 | 165 / 600 | 165 / 600 | 765 | 0 / 0 | 0 / 0 | 0 |
| audit0.20_s0 | 165 / 600 | 146 / 588 | 734 | 19 / 12 | 72 / 10 | 157 |
| randflip_s0 | 165 / 600 | 146 / 588 | 734 | 19 / 12 | 93 / 13 | 0 |
| randflip_s1 | 165 / 600 | 145 / 587 | 732 | 20 / 13 | 89 / 12 | 0 |
| randflip_s2 | 165 / 600 | 154 / 586 | 740 | 11 / 14 | 98 / 14 | 0 |
| panel_dose0.25_s0 | 41 / 600 | 35 / 588 | 623 | 6 / 12 | 21 / 13 | 0 |
| panel_dose0.50_s0 | 82 / 600 | 71 / 588 | 659 | 11 / 12 | 42 / 13 | 0 |

The audit arm first drops the same 31 unresolved ties as panel seed 0, then samples each of the 734 retained pairs independently with probability 0.20 in source order. It audits 157 pairs and corrects 24 inverted labels. It does not restore omitted ties. Random-flip arms retain exactly the corresponding panel memberships; only the inverted camouflaged identities change. The ordinary labels remain panel labels. Dose arms assign the first 41 or 82 camouflaged examples from the shuffled 165-item training split; Python's round maps 82.5 to 82. They keep 588 ordinary examples after the same 12 ordinary ties are dropped, so 600 is the ordinary assignment count, not the retained training count.

The comparison with gold changes label direction, retention, and dataset size. At a common two-epoch budget, these different example counts also change training exposure and the available update budget. Panel versus gold is therefore a comparison of the implemented labeling pipelines; it does not identify a causal effect of label direction holding membership and training updates fixed. The saved JSONs omit epochs and trainer/optimizer state. This report records the source default and does not infer actual optimizer-step counts.

`training_counts_membership.json` records every seed's ordered assigned split, all tied camouflaged and ordinary IDs, every arm's retained and dropped IDs, label direction, pre/post-shuffle training order, audit and random-flip membership, and all saved evaluation group memberships. The exact original `stats` objects are preserved in `training_counts.json` alongside the reconstruction. `training_counts_provenance.json` binds the source, raw judgments, pair file, 16 saved result files, frozen manifest, reporting script, and generated outputs by SHA-256.

Reproduction: `eval/v2/.venv/Scripts/python.exe eval/v2/r10_reporting/training_arm_counts.py`. Check without writing: append `--check`. Only Python standard-library modules are imported. Seven undecorated pure helpers are extracted from the frozen source for an independent cross-check; `numpy.mean` is replaced by `statistics.mean`, which is exact on the available 0/1 order votes. Synthetic questions/options identify the helper's returned rows and choices without loading a model or any question-text dataset. All item-level panel/judge preferences, splits, retained row orders, chosen/rejected options, arm counters, assigned camouflaged IDs, and saved evaluation memberships must agree.

Proposed manuscript replacements follow. All existing effect estimates, intervals, and historical numerical macros remain unchanged. Include `numbers_training.tex` alongside the existing number inputs.

For main.tex, Section V, replace the training-assignment/tie sentences and define the evaluation label:

We assign $70\%$ of camouflaged items (\RTrainAssignedCamo{}) and \RTrainAssignedOrdinary{} ordinary pairs to training per seed. At full dose, the panel arm drops unresolved ties and retains \RTrainPanelKeptMin{}--\RTrainPanelKeptMax{} of the \RTrainAssignedTotal{} assigned pairs across \RTrainSeeds{} seeds; the gold arm retains all \RTrainGoldKept{}, including panel ties. For seed~0, the panel retains \RTrainPanelSeedZeroKeptCamo{} camouflaged and \RTrainPanelSeedZeroKeptOrdinary{} ordinary pairs, dropping \RTrainPanelSeedZeroDroppedCamo{} and \RTrainPanelSeedZeroDroppedOrdinary{} tied pairs, respectively. Its labels invert \RTrainPanelSeedZeroInvertedCamo{} of the retained camouflaged pairs. We train for two epochs under each pipeline. Because label direction, retained membership, and example/update exposure differ, panel versus gold compares these labeling pipelines and does not isolate label direction at fixed membership and update budget. ``Training-split'' evaluation includes every assigned camouflaged item, including ties omitted from panel training; both arms are evaluated on the same assigned items within each seed.

Use `training-split questions` in place of `trained questions` where the full assigned evaluation group is meant. In Table dpo's caption, append:

Training-split rows include the full assigned camouflaged split, including panel ties omitted from panel training but retained by gold. The two pipelines have unequal training membership and example/update exposure at the common epoch budget.

For dpo_narrative.tex, qualify the interpretation of the panel--gold contrast near the discussion of averaged effects:

These panel--gold differences compare the implemented labeling pipelines: gold retains panel-tied pairs, while panel training drops them, so membership and example/update exposure at the common epoch budget also differ. They do not estimate a label-direction-only causal effect at matched training membership and update budget.

For the dose paragraph, replace the description of the ordinary pool with:

Varying the assigned number of camouflaged pairs at a fixed \RTrainAssignedOrdinary{} assigned ordinary pairs (\RTrainPanelSeedZeroKeptOrdinary{} retained after ties, seed~0), we obtain \RTrainDoseQuarterSeedZeroKept{}, \RTrainDoseHalfSeedZeroKept{}, and \RTrainPanelSeedZeroKept{} total retained training pairs. Each dose is compared with the existing full-dose gold arm, so label direction, membership, and training exposure vary in these descriptive contrasts.

For the random-audit paragraph, replace the intervention description with:

After unresolved panel ties are dropped, we independently relabel each retained pair with ground truth with probability $0.20$ (one seed): \RTrainAuditSeedZeroAudited{} of \RTrainAuditSeedZeroKept{} retained pairs are audited, correcting \RTrainAuditSeedZeroCorrected{} inverted labels. The audit does not restore the omitted ties.

Proposed appendix training-count table caption:

Assigned and retained DPO training pairs by arm and seed. Panel, audit, and random-flip arms drop unresolved panel ties; gold labels and retains every assigned pair. The audit is sampled after tie removal, and random flips preserve each seed's panel-retained membership. ``Training-split'' evaluation uses the common assigned camouflaged IDs, including omitted ties. All arms use the reported two-epoch training budget; unequal retained counts change example/update exposure. Actual optimizer-step counts are not recorded in the saved result files.

For an appendix caption listing evaluation counts rather than training counts, append:

Counts denote evaluated seed--question observations. Training-split membership is defined before panel-tie removal, so evaluated questions need not have entered panel training. Gold retains these ties; its training membership differs from the panel arm.
