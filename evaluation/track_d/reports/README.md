# Track D Qwen text experiment v2

This is a synthetic text-only development experiment, run by the Track D owner in Colab on a Tesla T4. It does not test speech, Gemini Live, Windows execution, or integration with a real reviewed B skill.

## Files and provenance

- `track_d_predictions_v2.json`: 100 model responses, with `model_prediction` (raw Qwen output) and `prediction` (after D's task-state guard) kept separately.
- `track_d_score_v2.json`: exact-match scoring of the guarded predictions against a separate local answer key. The answer key was not supplied to the model or committed to this repository.
- `track_d_holdout_predictions.json`: 10 additional synthetic stress cases, selected after inspecting v1 errors. These are diagnostic cases, not an independent random sample.
- The runnable notebook and bundle are in `notebooks/`. The bundle includes the Track C evaluator/catalog snapshot from commit `772be58`, Track D development code, and `commands_v2.json`. It contains no answer key.

Bundle SHA-256: `1bc39a41e07458721f389504f0ee3b6dd4466afa6b3e68397e9b8c637781d4ad`.

## Results

| Set | Raw Qwen exact | After D task-state guard |
| --- | ---: | ---: |
| 100 development commands v2 | 64/100 | 80/100 |
| 10 later stress cases | 3/10 | 5/10 |

All 100 v2 model calls completed without model errors. The development set has 40 MSA, 40 Saudi Arabic, and 20 Arabic/English mixed commands. Guarded exact matches were 35/40, 26/40, and 19/20 respectively. `commands_v2.json` differs from v1 only in clearer wording for D036; the expected intent and parameters stayed the same.

The task-state guard changes `modify` to `new` only when no task is active. It does not repair skill or parameter mistakes. In the ten stress cases, remaining failures include range normalization, translated direction values, a dropped trailing space, an unnecessary clarification for file search, and file deletion misread as task cancellation. The 100-case v2 prompt was revised after viewing v1 errors, so its score is development feedback, not a blind estimate of generalization. The stress cases intentionally target those known weaknesses and are not a final benchmark either.

No live desktop action was executed. `files.delete` remains blocked by catalog policy even when classified correctly. Further D work requires literal slot extraction, a separate cancel/stop control, and testing the intended Google Live model in the voice path.
