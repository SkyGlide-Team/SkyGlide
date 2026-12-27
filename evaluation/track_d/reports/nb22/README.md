# NB22 independent evaluation — Track D

## Frozen protocol

Track B reported running NB18 V4 (Qwen3-VL-4B-Instruct) after joint approval at
`ab0826b`. The independently scored prediction file and blind input match
their declared SHA-256 values. All 100 case IDs match the held-out gold.
Scoring uses the existing D v3 scorer aligned to C `e4023a6`; 8 scorer tests
passed. No predictions or gold labels were changed during scoring.

| Metric | Result |
|---|---:|
| Skill recognition | 87/100 |
| Parameter grounding | 79/100 |
| Decision accuracy | 82/100 |
| Joint exact match | 76/100 |
| Known-only joint exact match | 56/80 |
| Unknown joint exact match | 20/20 |
| Exact ready precision | 46/54 (85.19%) |
| False-ready rate among non-ready gold cases | 4/40 (10%) |
| Ready coverage | 54/100 |

| Language | N | Skill | Parameters | Decision | Joint exact |
|---|---:|---:|---:|---:|---:|
| ar-SA | 40 | 90% | 85% | 85% | 82.5% |
| ar | 20 | 85% | 80% | 80% | 75% |
| en | 20 | 75% | 75% | 75% | 70% |
| mul | 20 | 95% | 70% | 85% | 70% |

The sender reported zero invalid rows under its validation. The stricter
C-aligned scorer identifies five decision-slot consistency violations:
`clarify` despite all required slots being supplied. These are counted as
incorrect, not dropped or repaired. The denominator remains 100. The original
run manifest is preserved as submitted and its recognition_scored flag describes
the pre-scoring state of that run, not this report.

The scorer reports semantic recognition and policy decisions, NOT GUI execution,
voice recognition, or production safety. In particular, ready does not authorize
execution. Skills with pending runtime support must not be reported as executed.

## Provenance limits

The B run manifest contains the freeze-receipt, raw-prediction and diagnostic
hashes; the corresponding files were not included in the returned ZIP, so these
three hashes were not independently rechecked in this scoring run. The frozen
C policy matches the local pinned D manifest; live Git was not rechecked here.
No retraining, tuning or rerun on the holdout was performed. Keep gold, blind
commands and row-level predictions private. Only aggregate metrics and hashes are
included in this shareable report.

See score_v3.json, aggregate_diagnostics.json, verification.json, and the
unaltered run_manifest.json for machine-readable evidence.
