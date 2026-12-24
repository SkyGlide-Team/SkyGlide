# Source audit and claim boundaries

[Branch map and test results](START.md) · [Team reports](../README.md) · [Architecture atlas](diagrams/README.md)

**Baseline.** GitHub main at `f5154ed` contains the root README and ignore file. The following snapshots live on separate heads. Native claims below come from the track handoff. Earlier local reruns on the same pinned files are recorded in START. No new native or GPU result is claimed by this documentation update.

| Surface | Inspect | Finding → next discriminating test |
|---|---|---|
| 🟢 **A** PR 3, `d2e7196` | [Runtime](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/runtime.py), [port](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/runtime_port.py), [recorder](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/recording.py) | Exact Chrome workflow and selected-window recorder. A synthetic MP4 test cannot establish foreground capture. Record, revoke and decode on each OS. |
| 🔵 **B** PR 1, `63d5b00` | [Workbook audit](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/TRACK_B_EXCEL_HANDOFF.md) | One real fictional-data Excel recording, 16 reviewed frames, guided normalization and offline variations. Require a second independent recording. |
| 🔵 **B** `c4bf1a2` | [Research notebook](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/SkyGlide_NB04_NB06_clean.ipynb) | Real pilot required operator mapping. Evaluate anchor extraction separately from acting. A prompt and evidence change together cannot identify the cause of improvement. |
| 🟠 **C** `6c54f2c` | [Brain](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/brain.py) and [search](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/planner.py) | Search tracks cost, depth and known facts. Default limits 8 steps and 500 states. Test budget exhaustion without executing partial guesses. |
| 🟠 **C** `048f434` | [LocalTextSlots and runner](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/run_ac_acceptance.py) | Adds supervised harness to C. Inputs are predetermined literals. Fixture mode cannot establish language understanding or a reviewed video skill. |
| 🟠 **C** local worktree `a44dcb6` | `git show a44dcb6 -- intelligence/planner.py` where available | Deterministic fast path with tests. Local-only comparator, no neural decision adapter established. |
| 🟣 **D** PR 2, `11ba24f` | [Intent bridge](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_bridge.py), [text policy](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_policy.py) | Local slots and development guard. Verify exact revised strings before ASR experiments. |
| Docs PR 4 | [Original checkpoint](https://github.com/SkyGlide-Team/SkyGlide/tree/c9cb1204255640372df23b3b58010becdd6af000) | Expand existing guide in place. Reconcile PR 3's root README when merging. No implementation branch is merged here. |

## Three integration hazards worth testing first

- 🟠 **C** + 🟢 **A** The port waits on `decided.wait()` during authorization. Its exact cancellation path calls the runtime directly. This does not prove a deadlock or timely cancellation. Inject a delay immediately before commit, signal STOP from another thread and assert that accepted cancellation prevents any side effect. Time the driver, UI and native boundary separately.
- 🔵 **B** + 🟠 **C** A review digest and a supported verb do not establish target identity. Pass a syntactically valid `select` to a backend without a true select primitive. Expect rejection before dispatch.
- 🟣 **D** + 🟢 **A** A terminal approval can steal focus. Simulate lost focus between observation and Save. Require a non-activating approval control or return to the approved window and reacquire evidence before authorizing.

## Repository and issue scope

Reviewed PR heads 1–4, the main, research, integration and acceptance refs, and the local fast path. No separate open project issue surfaced in the query. Upstream issue examples are leads, not validated defects. The [risk register](RISK_REGISTER.md) tracks untested assumptions. Re-run checks after any branch movement.
