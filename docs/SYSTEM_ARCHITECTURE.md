# One trusted host and replaceable models

**Recommendation** · a modular Python application on the desktop with typed in-process events, a native capture worker, one action dispatcher and optional out-of-process inference. Maintain the existing A/C port. Do not create a network service for every track. A model server can rank a bounded list, but it has no native input capability.

![Proposed system](diagrams/rendered/02-target-system.svg)

## Execution ownership

| Component | Owner → support | Consumes → produces | Status and exit test |
|---|---|---|---|
| Window session | 🟢 **A** → 🟣 **D** | Grant + window ID → stream, UI scope | Recorder exists. Deny a different process even if a window ID is reused. |
| Video evidence | 🟢 **A** → 🔵 **B** | Frames + scoped interactions → clip and timing index | Add event alignment. Detect dropped intervals. |
| Review store | 🔵 **B** → 🟠 **C** | Candidate + human decision → immutable version | Research memory exists. Revoked digest must never bind. |
| Dialogue bridge | 🟣 **D** → 🟠 **C** | Utterance + session → local slots and intent | Text demo. Corrections must preserve unchanged fields. |
| Task host | 🟠 **C** → 🟣 **D** 🟢 **A** | Intent epoch + reviewed skill + observations → one pending proposal | Build production composition. No dispatch while revising. |
| Decision service | 🟠 **C** → 🟢 **A** | Permitted actions + current facts → one ID | Shadow trial. Refuse late IDs after window changes. |
| Gate and native worker | 🟠 **C** → 🟢 **A** 🟣 **D** | Proposal + grant → native effect | A/C fixture. Test denial immediately before commit. |
| Reconciler | 🟢 **A** → 🟠 **C** | Post-action evidence → verified or uncertain | Existing narrow Chrome checks. Never repeat an ambiguous Save. |
| Progress and interruption | 🟣 **D** → 🟢 **A** 🟠 **C** | Explicit STOP or speech onset → local pause, status | Connect the live host. Works under provider outage. |

## Three timing domains

1. **Media** · A timestamps capture at the source using a monotonic clock. Keep a bounded ring and one pending newest inference frame per subscriber. The recording queue is separate. If encoding cannot keep up, annotate gaps and reject incomplete teaching evidence rather than silently shortening the demonstration.
2. **Control** · The device owns session and task IDs, window identity, revocable grants, slot values and an increasing input epoch. D freezes dispatch synchronously at input onset. C is the sole task-state writer. A has a separate exact-cancellation entry point and rechecks the grant at native commit.
3. **Inference** · One interactive queue with a deadline and one cancellable teaching queue. Keep no model call inside the authorization lock. Stale replies are discarded even if their text looks correct. Batch only offline clips. Use isolated contexts and clear caches at a user boundary.

## State lifecycle

| Event | Host transition | Dispatch rule |
|---|---|---|
| New request | Freeze → resolve references → retrieve and bind | No action until current user, scope and skill agree |
| Need clarification | Retain a local hold with a question | No made-up wire value for clarification |
| Proposal | Check observed preconditions, capability and route | Invalidate on new revision, window or expired evidence |
| Approval | Resolve locally stored immutable action and show exact effect | Single-use decision for this action only |
| Modify | Revoke outstanding release, merge authorized changed slots, advance intent revision | Obtain fresh evidence and any required approval |
| STOP | Latch local stop and cancel matching work | If already committed, only reconciliation proceeds |
| Result | Match action and observation IDs, compare effect | Unknown is not success. Hold ambiguous side effects |

Use bounded read retries for transient observations with fresh consent and a deadline. Never silently retry a write. After a crash, a minimal journal marks unresolved commits. Resume by reading the artifact and asking when evidence is insufficient. Avoid storing raw names in that journal.

## State and model boundaries

Keep a small, evidence-backed projection of events. Store facts as known, contradicted or unknown with observation IDs. Record expected effects in a separate prediction set. Never treat a model's predicted state as observed. One world-state interface can expose `read(), project(), validate_effect()` to alternate planners. The skill constrains valid routes. A planner may skip a proven optional step but cannot substitute another route because it is cheaper.

**Suggested configuration** · `desktop.backend=auto`, `scope=selected_window`, `allow_cloud=false`, `decision.mode=shadow`, `planner=current`, `max_inflight=1`, `media.persist=false` unless teaching is granted. These are proposed settings. Inject providers at composition. Invalid configuration keeps execution disabled.

[Contracts and examples](INTEGRATION_CONTRACTS.md) · [Decision records](TECHNOLOGY_DECISIONS.md) · [Complete diagrams](diagrams/README.md)
