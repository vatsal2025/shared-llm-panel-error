# Released path mapping

Some analysis scripts read `latest/human_assessment/returns/linkage_independent_pair_2026_10_25/linked_table.json`, which sits in a withheld folder that also holds identifying originals. The released file `human_label_supplement/linked_table.json` is byte-identical (SHA-256 5d3990dc59050bdecf72...; see its manifest). To rerun those scripts, place the released copy at the withheld path.

Affected scripts: `r23_independent_audit/analyze.py`, `r23_independent_audit/per_reader.py`, `r19_controls/key_support_sensitivity.py`, `r19_controls/strong_exclusion_check.py`.
