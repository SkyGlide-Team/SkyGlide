# Track B — NB15 prefreeze handoff

**Status: PREFREEZE DRAFT — not authorization to receive or run the independent dataset.**

## Preserved research
- Saved NB15 V4 notebook result: 9/10 development exact match; V1/V2 7/10, V3 8/10. The V4 print label was stale.
- Exact observed model revision: Qwen/Qwen3-VL-4B-Instruct at ebb281ec70b05090aa6165b016eac8ec08e71b17.
- Exact V4 prompt, multilingual catalog and recognizer functions extracted from the saved notebook. Recovered V3 registry and SQLite are semantically rebuilt from prior artifacts, not the lost original binary.
- All 5 canonical skill IDs and required string parameters; recognition never grants execution. File execution remains pending integration.

## What is new
- recognition_v4.py imports without loading model/GPU. Model loader pins the observed revision and retains the saved quantization/decoding settings.
- candidate_guard.py adds an OPTIONAL, conservative explicit folder scope gate. It is not part of the measured 90% result, may over-clarify legitimate context-dependent requests, and needs team policy approval and a development inference test.
- Offline tests: 7 unittest methods passed, including 9 mocked scope cases, explicit-value checking, schema validation and duplicate/prior-overlap checks. These are software tests, NOT model accuracy.
- known_development_hashes.json now contains 179 unique exact-normalized hashes: 156 previous, 10 NB15 development commands, and 13 synthetic test inputs. D should check all against the independent set before releasing inputs. This is exact normalization overlap only, not proof against semantic leakage.
- restore_colab.py restores checked memory in /content without model loading; capture_runtime_versions.py reads installed versions without model loading.
- run_blind.py rejects expected-label columns, duplicate cases, exact overlap, unapproved freeze, changed hashed files and runtime package mismatches; only produces predictions for 100 unlabeled rows. It leaves incomplete runs as raw logs and does not execute, score or access labels.
- freeze_candidate.json is deliberately marked unapproved. The runner's receipt gate is a procedural check, not a digital signature.

## Track B next actions (only after team confirmation)
1. Agree with C/D on ambiguous folder rule, partial parameters and exact prediction schema.
2. D rechecks 179 hashes. No held-out commands or labels should reach B before final freeze.
3. Capture actual inference environment package versions and select V4 or guarded candidate using development-only checks.
4. Record approved final freeze receipt with matching file hashes, model revision, chosen predictor, package versions, team confirmation reference, approved output columns and decision values.
5. Receive blind CSV (case_id,text,language only). Run 100-case recognition and return predictions.csv/run_manifest.json to D. D scores independently. Do not upload blind inputs or raw logs to a shared repository before approval.

## Local checks
Run python test_prefreeze.py. Anaconda Python 3.9.7 local checks passed; this is not the originally used Colab inference environment. No GPU/model was loaded. Extracted source and manifests are included for reproducibility.
