# Track C · Shared Brain

SkyGlide aims to let Arabic-speaking users direct, correct and teach a desktop assistant. Track C maintains task state, plans with reviewed operations and verifies the result of each action. The [supervised Mac MVP](integration/mvp/README.md) now connects Arabic input, local controls and reviewed skill reuse in one console. See its [release checks and limits](integration/mvp/ACCEPTANCE.md). The [earlier audit](docs/track_c/PRODUCT_READINESS.md) describes the state before this integration.

## How the runtime works

1. Track D supplies a task update and local slot references. [EventHost](intelligence/event_host.py) owns one task loop. New input invalidates stale work. Local STOP closes the start gate.
2. [RuntimeDriver](intelligence/runtime_driver.py) connects a session to Track A's approved port. The [brain](intelligence/brain.py) builds scoped facts. A prediction never proves an application change.
3. [DecisionRouter](intelligence/decision_router.py) can choose one eligible action that achieves the goal immediately. Otherwise bounded symbolic search uses reviewed preconditions and effects. A new observation can invalidate the plan. Optional model ranking and recovery require explicit configuration and validation.
4. A checks the actual control, focus and permission before acting. C reconciles the outcome against fresh evidence. B supplies candidate skills. [Compilation](intelligence/dynamic_skill_adapter.py), storage, review, retrieval and execution authorization are separate steps.

## Run and inspect

For the private Mac package follow the [six-mode launch guide](integration/track_c_review/REHEARSAL.md). The package contains D's separately supplied audio bridge. The source checkout supports software checks without that private input. Use Python 3.11, Git and Node. From the checkout root run

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r integration/track_c_review/requirements.txt
.venv/bin/python -B -m unittest discover -s tests/track_c -q
lab=evaluation/track_c/live
.venv/bin/python "$lab/summarize.py" "$lab/results/qualification" | cmp - "$lab/results/qualification/summary.json"
```

The [integration guide](integration/track_c_review/README.md) covers fetching pinned objects, launching a software task and running the complete preflight. Separate instructions cover [Windows](integration/track_c_review/WINDOWS.md) and [audio-only voice](integration/track_c_review/VOICE.md).

## Scope and results

- Chrome Bookmarks on Mac passed scoped creation, correction, denial and STOP checks. The NB20 rename trial used a reviewed B method, offline Chrome and a temporary registry. A bounded Calculator test verified two results. Explorer and Gemini Live await external acceptance. [Evidence and limits](docs/track_c/FINAL_ACCEPTANCE.md)
- The release requires no model weights. Focused symbolic search solved 7/7 positive tasks and abstained on 5/5 negative tasks in an internal Chrome set. Optional Qwen3-VL 4B recovery added no successes over that path. Deixis supplied lightweight visual hints in a separate trial. [Measurements, hardware and alternatives](evaluation/track_c/live/QUALIFICATION.md)
- There is no general voice-and-text launcher, automatic skill promotion, unrestricted desktop transfer or in-product teaching loop.

## Repository guide

| Directory | Purpose |
|---|---|
| [intelligence](intelligence) | Runtime, verification, memory and optional adapters |
| [integration](integration) | A/C host, B contract, supervised runners and release builders |
| [tests/track_c](tests/track_c) | Regression suite and fixed fixtures |
| [evaluation/track_c](evaluation/track_c) | Reproducible experiments, protocols and evidence |
| [docs/track_c](docs/track_c) | [Routing](docs/track_c/DECISION_ROUTER.md), [host lifecycle](docs/track_c/EVENT_DRIVEN_BRAIN.md) and [file inventory](docs/track_c/INVENTORY.csv) |
| [Research archive](docs/track_c/archive/README.md) | Earlier approaches, negative results and retained notebooks |
