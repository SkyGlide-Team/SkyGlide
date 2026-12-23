# SkyGlide — Integration tracker

Last checked: 2026-12-23 (Riyadh). This documents the C-side handoff; it is not a claim about teammates' unpushed work. Keep branches independent until interface review. Source of truth: team contract v0.3; the dynamic skill RFC is not yet approved.

## Handoff checklist

| Track | Available / verified in shared repo | Required next delivery | C acceptance gate |
|---|---|---|---|
| A — Computer Use | No published A-named branch found at check time | Branch + run instructions, host adapter to capture approved-window stream, return actual Observation and ActionResult + independent after Observation, immediate authorized start, exact-action cancel hook | Run with real A adapter; match action and revision IDs, verify actual effect and old-action rejection, no independent queue |
| B — Skills | `track-b-integration-v04`: kit ZIP + INTEGRATION.md; docs identify synthetic examples | Real demonstration-derived Skill (candidate/reviewed), extraction entry point, video timestamp evidence, parameter/condition/effect mapping, changed-input or layout test; review authority | Register candidate without assuming authority; review exact version; compare learned skill with fresh situation and no-demo baseline. Novel skill wire requires consensus |
| D — Intent/Privacy | `track-d/interaction` branch matched main at check; earlier received catalog is fixture-only | Runnable intent adapter; real inference text/voice, Arabic/Saudi/English/code-switching; new/modify/cancel IntentUpdate; scoped opaque slots + evidence/approval authority; input onset and STOP callbacks | Correct values and revision/epoch validation; late input cannot reopen gate; no exposed private values; check cancellation independently |
| C — Brain | Reviewed symbolic core, dynamic registry, v0.3 fixture bridge, actual Qwen pilot and full v2 reports, runtime interrupt hooks | Full v2 56/56 received and verified; integrate actual A/B/D; no claim of desktop performance until run | Compare actual artifact, stale action rejection, task success, latency and model calls |
| Team | v0.3 fixed catalog/operations | Review dynamic skill RFC and agree shared schema/API extension, production policy, app deployment target | Only activate supported independently reviewable operations; no implicit permission |

Do not wait for all tracks before validating an available delivery. Do not merge a synthetic replacement implementation into another track. The order: (1) receive first concrete deliverable, (2) check version/schema, (3) connect in a C integration branch/workspace, (4) real test, (5) report missing interface or evidence, (6) PR only after review.

## New interruption handoff — C side, compatible with v0.3

The v2 T4 pilot succeeded on three of four paired cases, but Qwen misclassified the Arabic cancellation as modify in both arms. This gate addresses runtime control independently of model inference; it does **not** fix the model's Arabic cancellation accuracy.

| Call / message | Direction | Semantics |
|---|---|---|
| `epoch = driver.begin_input()` | D/UI → C | Close gate at authenticated input onset; do not wait for inference. Supersedes earlier input and invalidates pending proposals/approval. |
| `driver.submit_intent(payload, input_epoch=epoch)` | D → C | Actual v0.3 JSON. Returns IntentReceipt with CatalogDecision and optional StopReceipt for accepted cancel. Incorrect/stale input remains gated. |
| `driver.stop()` | Trusted stop UI → C | No LLM involved. Closes gate; if an action actually started, requests interruption of its exact identity. |
| `request_cancel(identity) -> bool` | C → A | Optional host adapter hook during current development, required for physical stop capability. Identity has session_id, task_id, window_id, action_id, intent_revision, plan_revision. No raw values. False means not accepted/already finished, True means accepted request (NOT proof of cancellation). Must be nonblocking, idempotent, exact-action-scoped. Never cancel another task. |
| `poll_result() -> (ActionResult, Observation) or None` | A → C | Actual outcome, including after stop; reconcile even if old revision. No result is not proof of no side effects. |
| `driver.refresh()` | A/host → C | Capture genuinely new frame if stale/missing target. Invalidation during capture discards frame; no auto retry of clicks. |

Wire v0.3 only has new/modify/cancel. The internal input gate and trusted Stop button are not new JSON types; pause/resume semantics outside v0.3 must be agreed separately. A and D need not change the shared contract to call these C host APIs.

### Host use

One worker calls tick. The trusted UI can call begin_input/stop from its event path. The authorization+start callback must be short (no inference, no queued future start); the lock serializes actual start and input interruption. An already-started operation can have effects before Stop. Do not describe this gate as zero-latency physical cancellation.

- While StopReceipt.requires_reconciliation or tick() returns waiting_runtime: show "Stopping / reconciling"; do not claim the action was cancelled, even if TaskState says cancelled.
- If runtime_request is unsupported/refused/uncertain: show inability to confirm physical interruption; never restart the action. Continue polling the original action result.
- If runtime_request is accepted: still wait for actual result and fresh evidence. A must not falsely claim cancelled when Save already committed.
- If tick() returns observation_refresh_required: refresh current approved stream via driver.refresh(), do not execute the previous proposal.
- An invalid observation outside a revision race closes the gate and surfaces the error. Reconcile before creating a new task.

Production authentication/authorization, A hardware execution, as well as the real model/D callback, remain external dependencies. Interrupt tests use a stateful software fixture (113 total C tests as of this update), **not** proof of real desktop latency or Arabic stop accuracy. The Qwen v2 notebook/evaluator were not modified for this change; the in-progress run remains a frozen benchmark of the prior snapshot.

## Full v2 update

[Actual full report + findings](QWEN_BRAIN_FULL_V2.md) is verified and archived. C integration remains gated by A runtime, B actual video-derived skill, D real intent/privacy authorization and shared dynamic skill agreement. D needs to address typed URL extraction, Arabic cancellation, and changed-field extraction on unseen commands; C already rejects unchanged modifications. The 56-run benchmark does not replace actual integration. 
