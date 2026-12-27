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

## Final freeze verification — 27 December 2026

D received the original approved NB18 receipt separately after scoring.
The exact file SHA-256 matches run_manifest.json:
`5f30d2815d51693f7ef0a71d5f2efdd0690c4d5d91b1f3aa76e05ea64a466980`.
The receipt records approved_final_freeze, the original manifest digest, and
agreement references. D checked the original manifest hash, all 11/11 frozen
artifact hashes, all original manifest fields except approval metadata, and the
development validation summary digest against the previously supplied B archive.
Model revision, V4 predictor, generation, retrieval, output and runtime settings
matched. The team confirmation reference is recorded; the underlying referenced
confirmation document was not independently rehashed. B reports final-report
update at 86df246. NB22 is approved for independent text recognition evaluation;
metrics remain unchanged at 25d93a9. This is not an execution acceptance.

## Provenance limits

B reported a separate reproducibility run at [9c77a60](https://github.com/SkyGlide-Team/SkyGlide/commit/9c77a609f84e32c0d490cec708139f5e022ee48a). D verified the supplied ZIP without rerunning the model: predictions.csv is byte-identical to the original scored predictions (100 cases), partial_diagnostics.jsonl matches the original manifest digest (7 rows), and all three reproduction artifact digests match the reproduction manifest. The regenerated raw JSONL has 100 unique case IDs and its 100 projected predictions match the CSV exactly. Input and freeze receipt digests are unchanged. The original and reproduction run manifests differ only in raw_predictions_sha256.

The regenerated raw hash differs from the original, whose bytes remain unavailable. This is evidence of repeatability of the scored outputs, not byte-identical raw model output or proof of the cause of raw-byte differences. The original scored run, score and manifest remain unchanged. D did not independently run B's model. The receipt was verified from supplied original bytes, not a fresh download of the GitHub blob. The frozen
C policy matches the local pinned D manifest; live Git was not rechecked here.
No retraining, tuning or rerun on the holdout was performed. Keep gold, blind
commands and row-level predictions private. Only aggregate metrics and hashes are
included in this shareable report.

See score_v3.json, aggregate_diagnostics.json, verification.json, and the
unaltered run_manifest.json for machine-readable evidence.
