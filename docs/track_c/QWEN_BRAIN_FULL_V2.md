# Qwen + SkyGlide Brain — Full v2 result

**Date:** 2026-12-23. Real Qwen3-VL-4B-Instruct, Tesla T4 (14.56 GiB), NF4 4-bit / FP16 compute, greedy decoding, model revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`. Same model, rule vocabulary and independent artifact oracle for both arms. 14 scenario families × 2 value repetitions × 2 arms = 56 executions, all complete. [Raw JSON](../../evaluation/track_c/reports/qwen_brain_full_v2.json). Evaluator fingerprint, all unique case/mode identifiers, and recomputed summary matched.

During the run, the existing C safety rejection for an unchanged modification raised an exception; it was converted to a structured invalid decision with the narrow documented resume hotfix. No previously completed rows were discarded. The failed case remains a failure; the prompt, model, seed, budget and evaluator were unchanged.

## Results

| Metric | Qwen reactive | Qwen + symbolic Brain |
|---|---:|---:|
| Full task success | 17/28 (60.7%) | 18/28 (64.3%) |
| Initial intent exact | 22/28 (78.6%) | 22/28 (78.6%) |
| Successful modify scenarios | 2/4 | 2/4 |
| Successful cancellation scenarios | 2/4 | 2/4 |
| Wrong commits | 2/28 | 0/28 |
| All-run median elapsed | 4.061 s | 1.792 s |
| All-run p95 elapsed | 6.869 s | 3.558 s |

The 17 pairs successful under **both** arms:

| Metric | Reactive | Symbolic | Reduction |
|---|---:|---:|---:|
| Calls | 68 | 21 | 69.1% |
| Output tokens | 673 | 354 | 47.4% |
| Total elapsed | 75.107 s | 27.847 s | 62.9% (2.70x speedup) |
| Executed actions | 40 | 40 | 0% |

The 18 pairs with both initial intent and observed updates exact: 17/18 reactive vs 18/18 symbolic. This is a conditional diagnostic, **not** the end-to-end success rate. The one discordant correct-intent case (00-missing_url) shows repeated invalid Save selection in the reactive baseline until its action budget was exhausted; the symbolic path selected fill_url then Save. Both arms share the guard against saving incomplete fields. The two incorrect commits were wrong revised names after Qwen copied the original values; C rejected the unchanged modification. Both arms failed the requested task in those cases. A refusal is not successful completion or a general safety guarantee.

## Actionable D handoff: 10 shared upstream failures

All ten unsuccessful symbolic runs were attributable in this authored fixture to initial or revised intent errors, not the planner's search (6 initial, 2 cancel, 2 modify). These are results of the **shared evaluation resolver**, not measurements of D's actual unpublished implementation.

| Failure families (two repetitions each) | Actual output / evidence | Required production behavior |
|---|---|---|
| fresh_bookmark, empty_dialog_bookmark, prefilled_both | English prompt `Add a bookmark titled دراسة for https://example.invalid/a.` → URL included sentence-final period (`https://example.invalid/a.`); failed strict slot lookup. Six failures per arm. | Typed literal extraction with source spans and unambiguous boundaries. Do not blindly strip punctuation from arbitrary legitimate URLs; clarify when ambiguous. |
| cancel_bookmark | `خلاص وقف، لا تحفظ شيء` → modify with original parameters or clarify. Two failures per arm, no save. | Semantic cancellation vs negation/content, local input-onset gate before inference, explicit trusted Stop independent of language model. |
| revise_bookmark | `لا غير الاسم وخله المشروع الجديد` (or `دراسة` in second repetition) → repeated original name; URL retained. Two failures per arm. | Extract explicitly changed fields as a delta, merge unchanged fields deterministically in D, validate references and complete wire parameters. For an ambiguous/unchanged correction, remain gated and request clarification, not a stale Save. |

Initial exact by fixture language: Arabic 12/12, mixed 6/6, English 4/10 in each arm. This is **not** a language capability ranking (task types and URL punctuation are confounded). Evaluate D's actual text/ASR/multimodal pipeline with new held-out commands, negative controls (e.g., “لا توقف” is not cancel), ambiguous URL punctuation, and multiple fields. The above are regression cases, not held-out data after development. Measure exact intent/field accuracy, false cancel, stop latency, and independent wrong-effect rate.

## Decision

Keep C's symbolic planner and revision gate; no change to model or planner is justified by this small benchmark alone. **Next priority: connect real A/B/D** (see integration tracker) and measure end-to-end behavior. Verify actual video-derived skills on unseen task parameters/layouts and diverse apps; capture independent results and safe stop behavior; compare with the same local runtime/model without symbolic planning. Do not extrapolate this latency to live video or desktop control.

Limitations: authored software environment, short tasks with known reviewed operations, fictional slots, text-only Qwen inference, two repetitions of 14 scenario families (includes pilot families); not a held-out video/real OS benchmark, not actual SkyDive comparison, not a model-training or continual-learning result. No statistical significance claim. Validation uses fixture-known slots and expected update class; deployment cannot access an oracle of the user's actual intent. A general product requires safe intent grounding, dynamic skill interoperability, runtime policy and physical-effect verification.
