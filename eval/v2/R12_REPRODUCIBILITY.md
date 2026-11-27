# Reproduce the v3.11 benchmark-population clarification

The v3.11 reporting supplement reconstructs the populations used by the original A3 benchmark analysis. It adds descriptive counts and membership IDs; it does not recalculate any outcome estimate or run the original analysis.

Extract `paper_v3_9_extensions.zip` into an empty directory, then extract `paper_v3_11_reporting.zip` into that directory. The new supplement includes this document, `eval/v2/r12_reporting/`, and an unchanged copy of `eval/v2/r6a_stream.py`. The latter is read as source and never executed. The six raw-data dependencies come from the base archive. The v3.10 resource-reporting overlay is separate and is not a dependency of this calculation.

From the extracted directory, use Python 3.11 or a compatible version with the standard library:

```text
python -B eval/v2/r12_reporting/benchmark_population.py --output-dir reproduced_benchmark_population
```

No package installation, model credentials, network access, inference or training is required. The reporter verifies all seven input hashes and checks the original population-defining expressions before reading the records. It preserves the original file order, last-record-wins answer handling, key exclusions and parse-coverage predicates. It does not import the original analysis or depend on its unbundled results file.

Compare all four outputs listed in `eval/v2/r12_reporting/benchmark_population_provenance.json`, plus the provenance file itself, with the saved files. All five are deterministic and were reproduced byte for byte from dependencies extracted from the preserved base archive. Independent cross-platform execution has not been certified.

The original frame has 5,314 questions, of which 4,771 have all four non-panel answers parsed. Among the 543 excluded questions, 513 have at least one such answer and 30 have none. The original imputation and weighting code targets the 5,284-question fallback-eligible population, not the entire frame. Its separate excluded-question selection-proxy accuracy uses the 91 questions with all three selection proxies parsed. The report records all seven populations and their memberships. These retrospective clarifications were developed after the original outcomes and counts were known.

The supplement's embedded manifest binds its payloads, six base dependencies and all five reproduction targets. Its adjacent verification receipt records the isolated replay and unchanged inputs. The previously completed v3.9 eight-stage reproduction and v3.10 resource-reporting reproduction remain preserved and were not repeated. Reviewer ratings and author-response material are excluded from this scientific supplement.
