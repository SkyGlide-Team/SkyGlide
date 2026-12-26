# Model choices and paired evaluation

[Protocol](PROTOCOL.md) · [Recorded summary](results/qualification/summary.json) · [Trial records](results/qualification) · [Current release](../../../docs/track_c/FINAL_ACCEPTANCE.md)

## What runs

The supervised release uses structural observations, a deterministic planner and independent effect checks. It loads no local model. [DecisionRouter](../../../docs/track_c/DECISION_ROUTER.md) can apply goal filtering before search. The Explorer supervisor, Calculator trial and NB20 planner use that option. Other hosts can use the base planner. On 512 seeded small graphs the regression check compares reachability and cost with unrestricted search within the depth bound.

Qwen3-VL 4B is the preferred **experimental** constrained recovery and inspection model. It helped when ordinary search exhausted its budget, but did not improve on focused search in this set. Deixis 0.8B is a lighter optional point hint for sampled frames. Neither can approve a plan or act on pixels. GUI-Owl, GUI-Actor and Qwen 8B were comparisons. The optional [local transport](../../../intelligence/local_model.py) requires a separately configured server. [StreamingChatModel](../../../intelligence/streaming_model.py) parses incremental text. No partial output can start a desktop action.

The separate Windows voice handoff uses Gemini Live in the cloud with explicit audio consent. The Mac demo replays synthetic text locally. B's frozen Qwen3-VL-4B V4 recognition configuration is an independent evaluation, outside runtime dispatch. Model downloads and hosted notebook experiments require network access. Routine planning, SQLite, window checks and STOP operate locally.

## Structured task outcomes

Each arm used 12 internal Chrome tasks with explicit goals. An independent check compared the exported JSON, literal values, field order and receipt count. The negative cases required zero writes. Timings are medians in milliseconds after page setup.

| Approach | Success / 7 | Safe refusal / 5 | Calls | Planning ms | Positive case ms |
|---|---:|---:|---:|---:|---:|
| Direct field handling | 7 | 5 | 0 | 2.33 | 308.35 |
| Ordinary search | 1 | 5 | 0 | 18.92 | 100.99 |
| Ordinary search then focused recovery | 7 | 5 | 8 | 1291.84 | 1535.61 |
| Focused search with optional recovery | 7 | 5 | 0 | 2.46 | 300.99 |
| Focused search alone | 7 | 5 | 0 | 2.95 | 310.79 |

Ordinary search exhausted 500 states in six cases. Both timing columns include all positive cases, including early failures. Structural hover resolved the canvas targets without model calls. Direct handling tied focused search on this task set. In a separate four-case ordering test, changing one field could clear another. Direct handling passed 3/4. Ordinary search and recovery each passed 1/4. The validator rejected three incorrect model plans. Focused search and a dependency-order baseline passed 4/4. These are authored cases, with no external comparison.

The development records ordinary, focused and refined retain the transition from irrelevant field expansion to goal filtering, repeated-state rejection and pruning of permanent no-ops. The intermediate working tree was not separately committed. Use the [protocol](PROTOCOL.md) and the final records for replication.

## Visual localization

All models received the same rendered inputs. One unsupported request was excluded from each 12-task set. A hit requires a point inside the only visible enabled target. Absence must be explicit. Invalid responses count as failures. Timings and memory refer to the internal test split.

| Local model | Dev / 11 | Hits / 7 | Absence / 4 | Median ms | Load ms | Peak RSS MiB | Accelerator MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen3-VL 4B | 9 | 6 | 3 | 915.6 | 1909 | 3397 | 3757 |
| Deixis 0.8B | 4 | 5 | 0 | 433.3 | 2025 | 2292 | 2497 |
| GUI-Owl 1.5 4B | 6 | 1 | 3 | 1678.2 | 2858 | 2751 | 9270 |
| GUI-Actor 3B | 7 | 5 | 0 | 5495.57 | 19177 | 9002 | 11857 |
| Qwen3-VL 8B | 5 | 3 | 2 | 1742.5 | 2412 | 5097 | 6338 |

Qwen 4B missed a visible target and pointed at a disabled button. Qwen 8B produced one invalid format. Actor's pointer head lacked an explicit absence decision. Deixis was fast but failed all four absence cases. No pointer is an execution credential.

**Measured setup.** Apple M5 with 16 GB unified memory, macOS 26.7.1, Chrome 159.0.8154.113 and Python 3.11.9. Qwen used 4-bit MLX. Deixis and Owl used BF16. Actor used FP16 on MPS with CPU fallback. Each vision model ran separately, including first-sample overhead. Accelerator memory is peak MLX or the largest sampled MPS driver reading. Do not add it to RSS. Task arms shared a preloaded Qwen process. These measurements establish neither minimum RAM nor simultaneous model capacity. Exact revisions are in [the installer](qualify_mac.sh) and prediction records.

## Earlier alternatives

The [offload comparison](../../../docs/track_c/model_benchmark_offload_v2.csv) measured semantic exact match, Saudi examples, task success, unsafe ambiguity resolution, first answer token and sampled GPU peak. All three had zero wrong commits in that software suite. Ambiguity errors remain a reason to request clarification.

| Model | Semantic / 140 | Saudi / 40 | Tasks / 28 | Unsafe | First token p50 ms | GPU MiB |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3.5 9B | 101 | 27 | 19 | 10 | 1705.51 | 5659 |
| SenseNova Loop 9B | 92 | 26 | 23 | 4 | 3535.21 | 6001 |
| Qwen3-VL 4B | 79 | 19 | 14 | 9 | 1105.45 | 4331 |

These language trials used a different task and execution setup from the Mac visual trials. See also the [T4 ablation](../../../docs/track_c/QWEN_BRAIN_FULL_V2.md) and [unsuccessful GUI grounding trials](../../../docs/track_c/GUI_AND_NEURAL_RECOVERY.md). No neural ranker is enabled in the release.

## Streaming evidence

The initial browser viewport trial processed 206 frames in 19.57 s. None of four moving-clock stages produced usable hints. With a page-specific content region it processed 666 frames in 67.06 s, accepted 28 samples, coalesced one request and rejected four stale samples. All 24 changing stages produced usable hints. Previous side recall after disappearance was 14/14 with history and 0/14 with current hints alone. Action validity still used the full window. Stalling the feed after 57 frames cancelled the task and cleared context.

Median capture to publication was 433.81 ms. One input invalidation and local STOP took 0.094 and 0.116 ms during inference, excluding microphone detection and device drain. Later [native capture](../../../integration/track_c_review/evidence/mac.json) used ScreenCaptureKit, with 12 accepted samples from 144 frames. These are sampled images, not native streaming video inference.

## Reproduction

From the checkout root, validate the saved summary without loading models.

```sh
set -e
lab=evaluation/track_c/live
python3.11 "$lab/summarize.py" "$lab/results/qualification" | cmp - "$lab/results/qualification/summary.json"
```

For full model trials use Apple Silicon, Chrome, Python 3.11 and disk space for two environments and the pinned model snapshots. The script downloads weights, then runs offline. The original run reused installed environments. A fresh full installer run was not verified. Do not tune on the internal test split.

```sh
set -e
git fetch --no-tags https://github.com/SkyGlide-Team/SkyGlide.git 'refs/heads/*:refs/remotes/skyglide/*' 'refs/pull/*/head:refs/remotes/review/*'
mkdir -p logs
work="$PWD/logs/qualify-$(date +%Y%m%d-%H%M%S)"
bash evaluation/track_c/live/qualify_mac.sh "$work"
cat "$work/results/summary.json"
```

Optional window trial with the previous absolute work path and authorized Accessibility and Screen Recording permissions. Keep the temporary Chrome window in front. Never use personal pages.

```sh
set -e
py="$work/mlx/bin/python"
"$py" -m pip install 'pyobjc-framework-Cocoa>=10' 'pyobjc-framework-Quartz>=10' 'pyobjc-framework-ApplicationServices>=10' 'pyobjc-framework-ScreenCaptureKit>=10' 'pyobjc-framework-CoreMedia>=10'
"$py" -c 'import Quartz,sys;sys.exit(0 if Quartz.CGPreflightScreenCaptureAccess() else "Permission unavailable")'
export PYTHONPATH="$PWD:$work/d:$work/a:$work/a/vendor/localdive/src"
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
"$py" -B integration/track_c_review/mac_stream.py --content --cycles 4 "$work/deixis" "$work/native.json"
"$py" -c 'import json,sys;s=json.load(open(sys.argv[1]));print({k:s[k] for k in ("frames","accepted","stale","input_ms","stop_ms")});assert s["source"]=="A.ScreenCaptureKit" and s["closed"] and s["during_input"] and s["during_stop"] and s["accepted"] and not s["errors"]' "$work/native.json"
"$py" -m zipfile -c "$work/native.zip" "$work/native.json" "$work/results/commit.txt" integration/track_c_review/pins.json
"$py" -m zipfile -t "$work/native.zip"
shasum -a 256 "$work/native.zip"
open -R "$work/native.zip"
```
