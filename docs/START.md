# Start here · one integration checkpoint per track

[Overview](../README.md) · [Models](MODELS.md) · [Acceptance plan](EVALUATION.md) · [العربية](TEAM_AR.md)

**First shared goal** · reproduce the supervised Arabic correction without touching the desktop. Then connect one real window, one learned skill and one live user, in that order. Track owners below follow the authors of the linked branches.

## Find the work

| Owner | Development branch | Reference used here |
|---|---|---|
| 🟢 A | [track-a/localdive-integration](https://github.com/SkyGlide-Team/SkyGlide/tree/track-a/localdive-integration) | `d2e7196` · [PR 3](https://github.com/SkyGlide-Team/SkyGlide/pull/3) |
| 🔵 B | [track-b-integration-v04](https://github.com/SkyGlide-Team/SkyGlide/tree/track-b-integration-v04) and [track-b-research-v06](https://github.com/SkyGlide-Team/SkyGlide/tree/track-b-research-v06) | `63d5b00` integration · `c4bf1a2` research |
| 🟠 C | [track-c/intelligence](https://github.com/SkyGlide-Team/SkyGlide/tree/track-c/intelligence) and [track-c/ac-acceptance-handoff](https://github.com/SkyGlide-Team/SkyGlide/tree/track-c/ac-acceptance-handoff) | `6c54f2c` planner · `048f434` runner |
| 🟣 D | [track-d/interaction](https://github.com/SkyGlide-Team/SkyGlide/tree/track-d/interaction) | `11ba24f` · [PR 2](https://github.com/SkyGlide-Team/SkyGlide/pull/2) |

Branch links move. Use the pinned commands below to reproduce the checkpoint. B's research version number and the shared v0.3 wire contract are independent.

## Reproduce the A/C mock

🟢 **A** 🟠 **C** Run from an existing SkyGlide clone using Python 3.11+ and Git. The following commands assume a fresh set of sibling directory names and a normal multi-branch fetch. Detached worktrees keep the current checkout unchanged. Skip creation when reusing the same pinned worktrees. Do not overwrite a teammate's checkout.

```sh
git fetch origin
git worktree add --detach ../sg-a d2e7196647a023008bc571db04c4c4c9e1fb2d16
git worktree add --detach ../sg-c 048f4346c008103b9148ff9c4a74206194e40f54
git worktree add --detach ../sg-b c4bf1a251ef633199e213d7b0bd7ff193d97c220
git worktree add --detach ../sg-d 11ba24f22d400b38c694042a0b88cf49c6a3ef61
cd ../sg-a
```

The [handoff commit](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/README.md) adds a runner, documentation and evidence to C's `6c54f2c` baseline. The runner is already in `sg-c`. Use it directly. No ZIP extraction or branch merge is required. Activate a development environment **inside sg-a**.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

**Both** · From `sg-a` with the environment active, install dependencies and run the mock. For a locked-down PowerShell session substitute `.\.venv\Scripts\python.exe` for `python`.

```sh
python -m pip install -e ./vendor/localdive
python -m pip install -r requirements.txt -r requirements-recording.txt "pydantic>=2,<3" "jsonschema>=4,<5" pytest
python -B -X utf8 ../sg-c/integration/ac_handoff/run_ac_acceptance.py --a-root . --c-root ../sg-c --mock --report ../sg-ac-mock.json
```

Expected terminal summary: `PASS: mock old=0, new=1, exactly one Save`. Confirm `stale_rejected`, `actual_save_starts=1`, `final_task_status=completed` and the final `folder_exact_name` predicate. The runner checks both contract files. A mismatch means the wrong revisions are paired.

This exercise uses [C's reviewed fixture](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/tests/track_c/fixtures/pre_save_correction.json), controlled Arabic names and A's mock. It does not demonstrate D's language understanding or B's learning. Use [the Windows sandbox instructions](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/README.md) only after this passes. Use English Chrome, an isolated disposable profile, no personal bookmarks and an approved foreground Bookmarks bar. Stop on focus loss. A real Save creates a test folder. Keep reports outside Git and redact identifiers before sharing.

## Work independently

Run each block in the directory named in the heading, with the same environment activated. Use a normal feature branch for edits. These detached copies serve as references.

### 🟢 **A** Wiam · sg-a

```sh
python -B -X utf8 -m pytest -q tests
```

On Windows add `vendor/localdive/tests/test_a11y_uia.py` to the command. On macOS add `vendor/localdive/tests/test_a11y_ax.py`. For the native recorder use macOS 13+ and grant the host Accessibility and Screen Recording. Follow [the desktop handoff](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/docs/TRACK_A_HANDOFF.md) for the main run loop, worker thread and OS identifiers.

1. Inspect [desktop selection](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/desktop.py), [recording](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/recording.py), [Mac capture](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/mac_recording.py) and [RuntimePort](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/runtime_port.py).
2. Record one fictional demonstration with the current 8 fps, 60-second defaults. Check playback, monotonic sample times and one manifest entry per encoded frame. Verify revocation discards staged media. Test the selected window behind an unrelated foreground window and confirm the session stops safely.
3. Add a bounded stream with independent consumers. Preserve the full teach sequence locally. Give the live path only fresh, permitted context and let D downsample before any cloud transfer. Test capture loss, resizing, high DPI, repeated targets and changed labels.
4. Present B with the local clip and frame manifest, C with supported operations and verifiable effects, D with start, stop and consent hooks. Test STOP latency while native work is queued or waiting for commit.

Reference APIs: [Windows Graphics Capture](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture) · [UI Automation](https://learn.microsoft.com/en-us/dotnet/framework/ui-automation/ui-automation-overview) · [ScreenCaptureKit](https://developer.apple.com/documentation/screencapturekit) · [AXUIElement](https://developer.apple.com/documentation/applicationservices/axuielement).

### 🔵 **B** Lujain · sg-b/research

```sh
python -B -X utf8 -m unittest test_gateway test_constrained_discovery -q
```

1. Read [how to reproduce NB04–06](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RUN_RESEARCH.md), [gateway](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/novel_gateway.py) and [constrained discovery](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/constrained_discovery.py). Historical private evidence is not bundled. The cleaned notebook alone cannot reproduce every result.
2. Align a new A clip with its frame manifest. Label visible before/after effects and uncertainty. Compare ordered visual evidence with and without consented action metadata.
3. Deliver the reviewed candidate, digest, scope, typed slots, required method constraints and outcome evidence to C. Preserve rejections. Ask A for missing primitives instead of silently rewriting a learned action to a blind coordinate.
4. Use [the Excel pilot](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/TRACK_B_EXCEL_HANDOFF.md) as an additional domain. Keep offline workbook checks separate from live desktop transfer.

### 🟠 **C** Leen · sg-c

```sh
python -B -X utf8 -m unittest discover -s tests/track_c -q
```

1. Inspect the [tracker](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/docs/track_c/INTEGRATION_TRACKER.md), [driver](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/runtime_driver.py), [dynamic skill adapter](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/dynamic_skill_adapter.py) and [planner](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/planner.py). Reproduce the pinned baseline.
2. Accept an exact reviewed digest only when A's scope, operations and postconditions can support it. Recheck at dispatch. Dynamic B skills currently use an internal path. Formalize any public extension separately.
3. Run the [neural choice comparison](MODELS.md) offline in shadow mode. Keep the chosen model out of the commit path until validated. Keep the current state representation swappable.
4. Pair with D on the local slot and approval authority. Pair with A on one action in flight, input during approval, cancellation timing and post-commit reconciliation.

### 🟣 **D** Atheer · sg-d

```sh
python -B -X utf8 -m track_d.demo_contract
python -B -X utf8 -m unittest discover -s tests/track_d -q
```

1. Inspect [the text bridge](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_bridge.py), [intent policy](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_policy.py) and [Arabic examples](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/evaluation/track_d/README.md). The demo uses manually supplied meanings.
2. Build local controls that can approve or stop without stealing Chrome focus. Gate on input onset immediately, then classify new, modify, cancel or clarify. Keep exact user strings in task-local slots.
3. Test consent and masking before calling [Gemini Live](https://aistudio.google.com/docs/live-api). Name the provider, microphone and approved window separately. Make each permission revocable. Send neither raw window data nor slots by default.
4. Deliver the intent update and input epoch to C. Display only verified progress, pending confirmation or uncertainty. Evaluate interruption while the assistant is speaking.

## Interface checklist

The current [v0.3 contract](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/SkyGlide_Contracts_v0.3.json) covers the bounded test path. The capture timeline, neural decision request and dynamic skill exchange below are proposed internal interfaces. They do not silently extend v0.3.

| Route | Payload and responsible check | Maturity |
|---|---|---|
| 🟣 **D** → 🟢 **A** | Approved window ID, consent callback and stop event. A checks consent throughout capture. | Recorder arguments exist. Live host pending. |
| 🟢 **A** → 🔵 **B** | Local MP4 and `frames.json`, optional future event timeline. B checks ordering and evidence completeness. | Recorder code exists. Real shared run pending. |
| 🔵 **B** → 🟠 **C** | Candidate, reviewer-approved digest, typed inputs, preconditions, fixed route and testable effects. C checks capability coverage. | Research adapter and internal compiler. Public dynamic wire pending. |
| 🟣 **D** → 🟠 **C** | Call `begin_input()` before inference, then `submit_intent(..., input_epoch=...)`. Host authenticates slots, expiry and scope. | Individual components exist. Live wiring pending. |
| 🟠 **C** ↔ 🟢 **A** | Host mirrors accepted revision via `set_intent`. `capture()` supplies state. `authorize_and_start` releases one action. `poll_result` returns evidence. | Exercised in A/C mock. |
| 🟣 **D** → 🟠 **C** → 🟢 **A** | Local `stop()` and exact `request_cancel(identity)` before commit. After commit, reconcile and surface the real result. | Test interruption under contention on both systems. |
| 🟠 **C** → 🟣 **D** | Progress, approval request or clarification linked to exact action and revision. Authenticate the response locally. | Product host pending. |

## Checkpoint validation on Windows

| Owner | Reproduced using the pinned sources | Follow-up |
|---|---|---|
| 🟢 **A** | 32 tests passed across `tests` and the vendor UIA file. | Native Mac checks and real capture remain open. |
| 🔵 **B** | 29 tests discovered, 28 passed and one historical evidence check skipped. | Supply approved evidence privately for a research rerun. |
| 🟠 **C** | 133 tests ran, one error during Windows cleanup of a locked `brain.sqlite`. | Close outstanding handles before temporary directory teardown and repeat the suite. |
| 🟣 **D** | Five tests passed and the text contract demo ran. | Add live conversation evidence. |
| 🟢 **A** 🟠 **C** | Mock correction passed with one Save and no old-name folder. | A real supervised run is a separate gate. |

For each PR record the tested SHA, OS, provider or mock, consent boundary, command, numerator/denominator, unresolved effects and next owner. Refresh branch snapshots intentionally when results change.
