# Track C research archive

[Active runtime](../../../intelligence) · [Current model configuration and evidence](../../../evaluation/track_c/live/QUALIFICATION.md) · [Early architecture notes](ENGINEERING_HISTORY.md)

This index separates historical studies from executable product paths. Keep code, data, scripts and embedded notebook snapshots at their original paths for imports, checksums and repeatability. Notebook code represents its original revision. Run commands below from the repository root in the [review environment](../../../integration/track_c_review/README.md).

| Study and purpose | Observation | Decision and current replacement |
|---|---|---|
| [CPU host snapshot](../../../notebooks/Track_C_Event_Brain_CPU.ipynb) and [wire comparison](../../../evaluation/track_c/wire_software_results.json) | Stateful software cases compared adaptive and fixed order execution. The wire study recorded 100/100 versus 20/100. | Preserve the fixed baseline. Current host behavior is tested in [regression](../../../tests/track_c). |
| [Fast decisions v1](../../../notebooks/Track_C_Neural_Fast_Decisions.ipynb) | The symbolic oracle answered 56/56 authored choices. It bypasses real state progression. | Retain for comparison. Use [v2](../../../notebooks/Track_C_Neural_Fast_Decisions_V2.ipynb) for router tests. |
| [Stateful ranking](../../../evaluation/track_c/fast_decisions_v2.py) | Symbolic and deterministic ranking each passed 15 wire and 31 graph cases. The latter used 29 ranking callbacks. | No evidence for enabling a hosted ranker. Default to structural search. |
| [T4 catalog](../../../notebooks/Track_C_Qwen_Catalog_T4.ipynb) and [brain ablation](../../../notebooks/Track_C_Qwen_Brain_T4.ipynb) | The [full study](../QWEN_BRAIN_FULL_V2.md) measured 17/28 reactive and 18/28 symbolic task successes. Intent errors remained. Pilot reports stay in [reports](../../../evaluation/track_c/reports). | Preserve resolver failures and separate language evaluation from dispatch. Use the frozen B/D policy for independent recognition. |
| [GUI recovery](../GUI_AND_NEURAL_RECOVERY.md) | UI-TARS and Qwen each completed 0/6 early Chrome artifact tasks. | Keep the failed protocol. Require structural evidence before execution. |
| [Early MLX inspection](../../../evaluation/track_c/live/README.md) and [optional T4 plan](../../../evaluation/track_c/live/T4.md) | Small local trials included failed prompts and stale results. GUI-Actor later ran on Mac. There is no T4 Actor result. | Prefer the paired [protocol](../../../evaluation/track_c/live/PROTOCOL.md). Retain earlier controls and negative examples. |
| [Paired trials](../../../evaluation/track_c/live/results/qualification) | Focused search solved all seven positive internal tasks without inference. Neural recovery added no wins over that arm. | Use reviewed goal filtering where supported. Keep optional inference experimental. |

## Repeat without models

```sh
set -e
out=$(mktemp -d)
py=.venv/bin/python
"$py" -B -m evaluation.track_c.eval_wire_scenarios --output "$out/wire.json"
"$py" -B -c 'from evaluation.track_c.fast_decisions import evaluate,symbolic; print(evaluate("symbolic",symbolic)["correct"])'
"$py" -B -m evaluation.track_c.fast_decisions_v2 --out "$out/rank"
lab=evaluation/track_c/live
"$py" -B "$lab/summarize.py" "$lab/results/qualification" | cmp - "$lab/results/qualification/summary.json"
```

Compare outcomes and error counts. Timings depend on the host. The summary check recomputes metrics from saved predictions and task artifacts without rerunning inference. The model procedures require their stated local hardware or external service. No independent commands or private windows belong in these studies.
