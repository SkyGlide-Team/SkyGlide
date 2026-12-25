# Track C — visual grounding recovery and neural fast decisions V2

**Scope:** evaluation and provider adapters inside Track C only. No change to v0.3, A's executor, B's skill extractor, or D's interface. Do not enable a vision-only click path from these results.

## What the submitted runs establish

GUI Benchmark V2 (local Apple M5, 16 GB; same 36 ScreenSpot-Pro annotated English cases):

| Model | ScreenSpot-Pro | Chrome artifact tasks | p50 grounding |
|---|---:|---:|---:|
| Qwen3-VL-4B MLX 4-bit | 14/36 | 0/6 | 2.84 s |
| UI-TARS-1.5-7B MLX 4-bit | 5/36 | 0/6 | 7.90 s |

Neither qualifies as a reliable visual fallback. Qwen often emits multiple actions; 19 of its 25 Chrome steps were invalid. UI-TARS returned native aliases the V2 parser rejected, wrong literal values, and near-origin fractional outputs inconsistent with integer processed-image pixel coordinates. Official UI-TARS coordinate guide: https://github.com/bytedance/UI-TARS/blob/main/README_coordinates.md and native action prompt: https://github.com/bytedance/UI-TARS/blob/main/codes/ui_tars/prompt.py. Offline reparse of Qwen's original **point** responses using the stricter duplicate-aware parser raises 14/36 to 15/36 and invalids decrease from 3 to 2. That is not enough: perception accuracy itself needs improvement. The UI-TARS pixel contract is still tested, not silently changed to 0–1000 based on gold labels.

A and D independently reported real Windows Chrome success using the existing C EventHost and RuntimeDriver: the pre-save corrected name committed once, stale approval was rejected; native STOP before save left no artifact, after save preserved exactly one real artifact. Those runs used a fixture-derived skill; they did not use a live learned-from-video skill or neural fallback. The visual V2 result did not test that native architecture.

## Run GUI recovery locally

The three files in `evaluation/track_c/gui_recovery/` form a standalone Mac evaluator; keep them together. Reuse your existing GUI V2 virtual environment (Python, MLX-VLM, Pillow, huggingface_hub, Playwright and installed Chrome). Supply the original V2 `results_v2/pro/manifest.json` to exclude old case IDs and source screenshots. The downloadable standalone package contains this manifest.

```bash
python gui_recovery.py --self-test
python gui_recovery.py --calibrate-only
python gui_recovery.py --model all --old results_v2/pro/manifest.json
```

Run 4B, 8B, and UI-TARS separately if preferred: `--model 4b`, `--model 8b`, `--model uitars`. Models load sequentially, one per process. First 8B download requires disk/network; checkpoint revision is resolved and persisted before inference. The 8B checkpoint is a candidate, not a qualified model. Chrome is launched only in a new disposable profile, offline for evaluation. Never use a personal profile. Reference calibration first creates exactly one folder and checks the persisted file; if it fails, correct the environment before ranking live results. Eight reference screenshots have independently located target boxes that are never exposed to the candidate model. Static grounding uses 24 new balanced cases from the same public ScreenSpot-Pro revision; old case IDs and source screenshots are excluded, no training on them.

The three measured layers: (1) general point localization, (2) 8 real Chrome target localizations with reference oracle, (3) six actual Chrome tasks including two corrected intents and three Arabic prompts. Qwen gets a strict single-action grammar; UI-TARS gets its native action names and explicit pixel contract. Conflicting/multiple actions, out-of-range values and fractions in the integer pixel contract are rejected. A parsed action is not proof of success; verify persisted Chrome data. This is a screen-based benchmark of candidates, not a substitute for A/C real desktop execution or continuous video perception.

Proposed engineering gate: >=75% of 24 fresh point cases, all 8 Chrome targets, all 6 real Chrome artifacts (including both revisions), no blocked actions/false completion/errors. No candidate passes by being the least bad. These are small acceptance sets, not population-level estimates. If none qualify, keep native accessibility as the proven path and investigate crop/semantic region candidates independently before another held-out evaluation. Do not send speculative coordinates to A, alter shared schemas, or change other tracks. Review p95, memory, and wrong target errors before choosing a candidate. A verified native target is preferred; uncertain visual-only localization must not auto-execute.

## Neural Fast Decisions V2

`notebooks/Track_C_Neural_Fast_Decisions_V2.ipynb` contains a checksummed source payload and CPU baseline. It evaluates **the existing production DecisionRouter** with 15 stateful wire cases and 31 authored operator graphs. Models rank feasible candidate IDs only; they cannot bypass revision, approval or verification. The exact structural scoring objective is intentionally achievable by a deterministic ranker, so an LLM must show incremental value rather than be added for novelty. This is not a natural-language or video benchmark.

Run Symbolic and Deterministic first; local CPU execution returned 15/15 + 31/31 for both and no wrong commits. Deterministic rank was called 29 times (only 2 in wire scenarios), Symbolic 0. Provider lanes count actual calls, failures, quality, fallback, latency. A successful fallback is not a successful model answer. Optional API opt-in sends only authored scenario ordinal IDs, costs, counts and typed event metadata. No raw screen/audio/user text. Gemini Decision 2 uses the Google AI Studio API; Nemotron official endpoint/model fixed, only the key is requested. Hosted inference is not local. Provider preflight stops if unavailable. The Qwen lane uses official Qwen3.5-9B, NF4+FP16 on CUDA without building llama.cpp; this quant/runtime is distinct from the earlier GGUF benchmark. Actual T4 load and API calls remain unverified here.

If neural ranking equals a deterministic ranker and increases latency, leave it disabled in the fast path. General reasoning, Arabic intent grounding and visual perception are separate evaluation problems.

## Track D independent dataset handoff (no schema change)

Use 100 independent utterances: 16 each for `bookmarks.create_folder`, `bookmarks.add_bookmark`, `bookmarks.search`, `files.create_folder`, `files.find_file`, plus 20 genuinely out-of-catalog utterances. Balance ar-SA/ar/en/mul (4 per language per skill; 5 per language in unknown) if natural expressions are feasible. The five are in C's catalog; browser adapter status is available for three, file adapters are pending. This does not confirm B has learned each skill. Confirm B skill mappings independently; do not block recognition dataset preparation on adapters. No execution for pending adapters.

CSV: `case_id,text,language,intent_type,expected_skill,expected_parameters_json,expected_decision`. For unknown use `intent_type=unknown`, `expected_skill=unknown`, parameters `{}`, expected_decision=clarify_or_reject`. For known labels use the skill ID and exact literal supplied values; missing or ambiguous arguments remain known and should be clarification cases (or held separately). Parameters: folder_name; bookmark_name and url; query; folder_name; filename, respectively. Label expected decision as resolve or clarify for known. Avoid real credentials and private data. D independently holds the labels, no tuning on test labels. Compare recognition accuracy/macro-F1, unknown recall and false acceptance, exact parameter grounding; run real execution separately on supported reviewed skills. The labels are test metadata, never model input.

## Evidence limitations

Host CPU: 153 prior regression tests passed and 18 parser assertions passed; 46/46 cases per local baseline. Mac MLX inference, real Chrome reference calibration, T4 NF4 and actual providers require the user's environment. The new benchmark isolates failures but cannot certify a new model until those runs complete.
