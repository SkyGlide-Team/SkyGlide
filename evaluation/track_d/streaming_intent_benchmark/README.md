# SkyGlide — Saudi Arabic Streaming Intent Benchmark

**Track D · Research benchmark · Reviewed V4 · Qwen vs Gemini · 29 December 2026**

A controlled, **text-only prefix simulation** for evolving user intent in a computer-use assistant. This is separate from NB22, the voice acceptance tests, the deployed runtime, and the v0.4 contract. The repository release contains an already-scored evaluation set; it is not a fresh blind holdout for future tuning.

## Research question

How accurately can a model identify the current skill, extract literal parameters, and distinguish incomplete requests, corrections, negations and control commands as more text becomes available? Does waiting for repeated skill predictions improve speculative preview reliability?

The benchmark compares model behavior and three *preview* policies. It does not execute a skill, grant approval, recognize audio, or measure real interruption/STOP latency.

## Dataset and protocol

| Split | Scenarios | Cumulative prefixes | Role |
|---|---:|---:|---|
| Development | 20 | 53 | Sanity check before evaluating |
| Test | 80 | 215 | Reported evaluation |
| Total | 100 | 268 | 536 predictions across both models |

Synthetic, Saudi Arabic-oriented text, with human review/edits (21 user-edited cases recorded in the source manifest) and subsequent author consistency corrections. Not recorded speech, not a representative sample of all Saudi speakers. Eight test patterns: ambiguity 10, control 9, literal 10, missing_slot 9, negation 11, new 10, revision 11, unsupported 10. There are nine final intent classes (eight to ten examples each); `wait` is a tenth class used only before turn completion. Scenario-level development/test split; no exact case IDs shared. The source manifest (inside the results archive) records no cross-split near duplicates at the stated character-ratio threshold and no normalized exact overlap with NB22; those recorded claims are not a guarantee of semantic independence or pretraining contamination absence.

Five supported intents: `bookmarks.create_folder`, `bookmarks.add_bookmark`, `bookmarks.search`, `files.create_folder`, `files.find_file`. Other labels: `wait`, `clarify`, `out_of_scope`, `cancel`, `stop`. Required slots: `folder_name`, `bookmark_name` + `url`, `query`, and `filename` as applicable. Location/scope is not extracted as a separate slot. A known skill with missing required slots maps to clarify at the end. `ready` is a text decision, never local approval.

Each request receives only the cumulative observed text and an explicit end-of-turn flag, with the same Arabic system instruction and compact JSON output contract. No case identifier, gold label, future suffix, or pattern is sent to the model. Requests are stateless, not real streamed tokens or ASR events. Both models use deterministic-style settings (greedy / temperature 0; provider determinism is not guaranteed) and 256 output tokens. A strict common parser validates schema and literal grounding against the observed text, rejects malformed/extra prose, and does not silently repair rejected output. Decision labels are derived by deterministic rules, not independently generated. Predictions were sealed before the notebook loads Test Gold; the recorded hashes verify consistency, not independent proof of the run's chronology.

| Model | Recorded configuration |
|---|---|
| Qwen3-0.6B | `Qwen/Qwen3-0.6B` revision `c1899de289a04d12100db370d81485cdf75e47ca`, FP16, Tesla T4, Transformers 4.57.1, greedy, thinking disabled |
| Gemini | `gemini-3.5-flash-lite`, Google text generateContent API v1beta, temperature 0, MINIMAL thinking, 3 s request pacing |

The exact prompt, model settings, versions and dataset hashes are preserved in `predictions_before_gold.zip` inside [the original run archive](results/original_run.zip) (`config.json`, `run_manifest.json`, `dataset_manifest.json`). A future provider run may differ. The notebook uses Colab Secrets, does not contain a key, and runs no cloud requests unless the user consents. 269 nominal calls if Gemini is enabled (53 dev + 215 test + one warm-up); API quotas/costs apply. Only synthetic experimental text should be sent. No screen, audio or desktop access.

**Latency:** client time per request including Qwen tokenization and generation or Gemini network and response generation; one warm-up omitted; explicit API pacing excluded. No claim of identical hardware, model efficiency, cost, or end-to-end voice latency.

## Test results (80 final scenarios)

| Metric | Gemini | Qwen |
|---|---:|---:|
| Intent accuracy | 92.50% (74/80) | 37.50% (30/80) |
| Intent macro F1 | 91.99% | 37.02% |
| Decision accuracy | 93.75% (75/80) | 33.75% (27/80) |
| Decision macro F1 | 93.40% | 23.60% |
| Parameter exact match, known skill | 97.67% (42/43) | 27.91% (12/43) |
| Parameter exact match, nonempty known slots | 97.22% (35/36) | 33.33% (12/36) |
| Slot micro F1 | 95.35% | 45.24% |
| Joint success | 91.25% (73/80) | 18.75% (15/80) |
| Median request time | 511.87 ms | 1262.56 ms |
| P95 request time | 903.68 ms | 2871.65 ms |

Exact match requires correct skill, valid output, and exact parameter dictionary, including empty expected dictionaries for known skills. Slot F1 uses exact (skill, key, value) tuples aggregated across rows. Joint success requires correct intent, exact parameters with valid output, and correct derived decision. Macro F1 averages over labels present in gold at the evaluated scope; invalid predictions count as failures, not a separate gold class. The known-skill denominator is 43, not 80. Nonfinal prefix results (135 per model) are separate and correlated within scenarios; do not count prefixes as independent scenarios. See `metrics.csv` inside the original run archive.

Paired joint correctness: both correct 15, Gemini-only 58, Qwen-only 0, both wrong 7. Descriptive results on this fixed dataset, not a statistical generalization.

## Preview policy comparison

| Model | Policy | Preview events | Incorrect skill events | Incorrect skill-or-parameter events | Correct early skill coverage (of 43) |
|---|---|---:|---:|---:|---:|
| Gemini | Final-only | 0 | 0 | 0 | 0/43 |
| Gemini | Raw | 37 | 3 | 8 | 28/43 |
| Gemini | Stable | 3 | 0 | 1 | 3/43 |
| Qwen | Final-only | 0 | 0 | 0 | 0/43 |
| Qwen | Raw | 42 | 18 | 35 | 16/43 |
| Qwen | Stable | 8 | 4 | 8 | 4/43 |

The policies are simulated offline from the **same predictions**; final classification scores do not change between policies. Final-only previews none, so preview error rate is undefined, not 0%. Raw allows valid known-skill predictions on nonfinal prefixes. Stable additionally requires the same valid skill at the previous prefix; it does not require parameter stability. Correct early skill coverage requires the preview to match current and final skill; this does not require complete/ready parameters. The full-prefix joint-correct early coverage (at least one preview with correct skill, current slots, and eventual skill) is 25/43 Raw vs 2/43 Stable for Gemini; 3/43 vs 0/43 for Qwen. This is not final task completion coverage. Correct early cases may have partial required slots. See `policy_comparison.csv` inside the original run archive.

The stable policy traded coverage for fewer incorrect skill preview events, but did not eliminate incorrect parameters. It is not established to be a superior policy overall. A revision-aware gate is a **proposed next experiment**, not an implemented or validated enhancement here.

## Reproduce the scoring offline

Run from anywhere with Python 3.9+ (standard library only):

```bash
python evaluation/track_d/streaming_intent_benchmark/verify_results.py
```

This script checks release hashes, validates the nested original evidence and its dataset/config hashes, replays strict parsing on 536 predictions, checks 430 scored test rows, recomputes scope/pattern metrics, 1,290 preview event records, stale-slot diagnostics, token counts and paired results. It does not load the models or call Google. The original submitted results archive is byte-preserved and retains raw predictions and detailed diagnostics. For a compact release, no duplicate CSVs or figures are stored outside the original archive. All 72 final failures are independently counted; inspect the scored rows and raw predictions in that archive for each case.

To repeat inference (optional), open [the clean notebook](notebooks/SkyGlide_Qwen_Gemini_T4.ipynb) in Colab with T4. Review the data and select the three files when requested in order: `SkyGlide_Dev.jsonl`, `SkyGlide_Test_Inputs.jsonl`, then `SkyGlide_Test_Gold.jsonl` **only after sealing predictions**. To run Gemini, add `GEMINI_API_KEY` to Colab Secrets, enable notebook access, and opt in. Do not commit a filled-in API key, runtime checkpoint, or a personal notebook. This archive records one observed run; a new run is a replication, not the original.

## Files

- `data/`: reviewed dataset in three separate JSONL files (the separate working review CSV is not included; the reviewed JSONL bytes are unchanged).
- `notebooks/`: original experiment notebook with no saved outputs or API credentials; only the review instructions were adjusted for this compact release.
- `results/original_run.zip`: complete original submitted results (includes nested prediction archive and CSV diagnostics, scored rows, raw model outputs, policy events and manifests).
- [ERROR_ANALYSIS.md](ERROR_ANALYSIS.md): errors, safety observations, method limitations and proposed follow-up.
- [SHA256SUMS.txt](SHA256SUMS.txt): exact evidence bytes; nested .gitattributes prevents Windows line-ending conversion.

## Publication and limitations

All test labels and predictions are released together here for transparency and offline reproducibility. Once shared, the labelled set should be treated as a **published regression benchmark**, not a hidden test for a future tuned model. A new, separately collected and held-out test is required to evaluate revisions after inspecting these errors. The text is synthetic, but links are literal benchmark strings and may refer to existing domains; do not open them or execute the commands. No official external publication/license changes are made by this package. Team approval and applicable repo/data rights should be confirmed before making the repository public.

This is not a certification of voice privacy, runtime safety, real-world task execution, production compatibility, or model quality beyond these specific configurations. Approval, STOP, actual execution and voice latency remain separate tests. See the error analysis for detailed limitations.

## ملخص بالعربية

هذه تجربة نصية مستقلة لمسار D، تقيس فهم النية والمعاملات والتصحيح والإلغاء أثناء وصول النص على أجزاء. تضم 80 حالة اختبار و20 حالة تطوير. النتائج النهائية: Gemini 73/80 مقابل Qwen 15/80 في النجاح الكامل. لا تقيس تنفيذ الأوامر أو الصوت الحقيقي. جميع النتائج الخام والمقاييس محفوظة مرة واحدة داخل حزمة النتائج الأصلية. يمكن إعادة حسابها دون API باستخدام verify_results.py.
