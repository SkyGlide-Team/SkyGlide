# Implementation roadmap

Estimate **75 person-days** for all packages before contingency, assuming a focused day of about six hours. Capacity for four people with three such days per week is 48, 96 or 144 person-days over 4, 8 or 12 weeks. These are planning assumptions. Re-estimate after the first native and GPU probes. Reserve Mac access on day one.

## Work packages

The first owner leads. Remaining letters support. File names are proposed targets unless present in the [audit](CURRENT_STATE_AUDIT.md). Use [the upstream comparison](UPSTREAM_COMPARISON.md) for capture, resolver and decision implementations, [the runbook](START.md) for pinned files and [compute profiles](HARDWARE_AND_COMPUTE.md) for reservations. Assume CPU host unless a GPU or hosted model is named.


|ID and lead|Needs / days|Implementation and artifact|Exit test and fallback|
|---|---|---|---|
|00 Audit · All|None / 2|Read START, inventory app versions and mandatory grants. Capture a reproducible baseline. docs/START.md · Git|Record pin, command and failure categories. Unknown resources stay unallocated.|
|01 Contract · C + A D|00 / 4|Compose RuntimeDriver with the port. Reject foreign epochs and expired grants. host/session.py and tests/contract · jsonschema|Mock correction passes. Pin to v0.3 if dynamic contract is unavailable.|
|02 Runtime · A + C|01 / 7|Repeat native Chrome profile and parallel AX capability probe. skyglide/desktop.py and tests/native · LocalDive|One verified row with no wrong-window effects. Report simulator only if OS unavailable.|
|03 Media · A + D|00 / 5|Separate bounded live consumers from native writer. Add stop and revoke callbacks. skyglide/stream.py · WGC/SCK|Decode and inspect samples under pressure. Disable inference feed on lag.|
|04 Alignment · A + B|03 / 4|Join scoped event categories to the same time base and label gaps. learning/alignment.py · FFmpeg|Manual annotation matches timestamps. Mark unresolved intervals for review.|
|05 Extraction · B + A|04 / 6|Compare event and frame windows. Freeze a typed method and digest. learning/extract.py · Qwen3-VL NF4 on T4|Each required step has evidence. Unsupported extraction stays candidate.|
|06 Memory · B + C|01,05 / 4|Store immutable versions, aliases and owner-scoped choices. learning/store.py · SQLite, E5 optional|Reopen database, reject tampering and ask on duplicate. Fall back to exact aliases.|

|ID and lead|Needs / days|Implementation and artifact|Exit test and fallback|
|---|---|---|---|
|07 Planning · C + B|01,06 / 6|Bind a reviewed method to observed operations and validate effects. intelligence/dynamic_binding.py · CPU search|Changed initial state adapts. Unsupported route remains blocked.|
|08 Neural choice · C + A|01,07 / 5|Freeze candidate sets, rank in shadow, compare paired latency. intelligence/router.py · Decision 2 API or Q1|Late choice cannot commit. Keep planner if gain is absent.|
|09 Grounding · A + C|02,03 / 6|Check roles and geometry, test visual candidates offline. skyglide/grounding.py · Deixis trial|Correct moved target, ambiguous duplicate blocked. Hold on weak evidence.|
|10 Interaction · D + C A|01 / 8|Wire local controls, then text and opt-in duplex. Inject provider drops. track_d/session.py · Live API or ASR|Stale grant rejected, local STOP effective. Fall back to text.|
|11 Integration · All|02,07,10 text / 7|Run a two-method board and one desktop skill. Add 08–10 trials separately. host/app.py and tests/integration · local|Observe correction through one effect. Keep assisted and autonomous results distinct.|
|12 Evaluation · All|11 / 7|Freeze splits and paired outcomes. Record failures and model costs. evaluation/study.py · offline metrics|Independent oracle agrees with reviewed labels. Qualify underpowered analyses.|
|13 Delivery · All|12 / 4|Freeze builds, reproduce in fresh profiles, rehearse a failed and successful run. packaging/ and docs/DEPLOYMENT.md|Publish evidence and limitations. Use development launch when signing is unavailable.|

**Critical path** · 00 → 03 → 04 → 05 → 06 → 07 → 11 → 12 → 13. In parallel run 00 → 01 → 02 and 01 → 10 text. Both join at 11. A is the bottleneck for native execution and media. D should own the overlay, B the alignment labels and C the host fixtures. Prepare a fake producer or consumer for every handoff from day one. Shadow routing, vision and duplex do not block the basic evidence loop.

## Tomorrow through day seven

Each cell is one checkable assignment. End every day with one link to an artifact and the name of its next reviewer.

|Day|🟢 A|🔵 B|🟠 C|🟣 D|
|---|---|---|---|---|
|1|Run port and request Mac slot|Run fixture tests, choose methods|Pin driver and reproduce mock|Run text contract and label corrections|
|2|Create isolated Chrome trial|Mark required and variable steps|Document capabilities and dispatch|Build STOP and approval mock|
|3|Probe capture and revocation|Co-review synthetic clip|Inject stale revision|Bind slots to accepted intent|
|4|Export timed evidence|Label gaps and disputed steps|Map evidence to predicates|Test negation and duplicate names|
|5|Check changed control layout|Freeze candidate digest|Reject unsupported skill|Simulate new input at Save|
|6|Exercise native focus / AX probe|Compare two frame windows|Check consent and late choice|Test provider disconnect offline|
|7|Publish redacted native log|Publish method evidence summary|Run joint regression|Publish interruption traces|

## Choose one schedule

- **Four weeks.** Use weeks 1–4 below. Target Windows, a review-assisted recorded method, text, STOP and a small practice-board comparison. Probe Mac early and document missing native proof. Defer general visual fallback, tuning, paid speech and neural promotion. Do not call this platform parity.
- **Eight weeks.** Complete weeks 1–8 with roughly 20 person-days reserved for coordination and blockers. Include paired native tests, one neural comparison and opt-in voice. If Mac access slips, show a pending row.
- **Twelve weeks.** Complete all rows. Use additional independent users, a second app and held-out ablations. An adapter pilot replaces a lower-priority ablation only when the training trigger is met.


|Week|🟢 A|🔵 B|🟠 C|🟣 D|
|---|---|---|---|---|
|1|Baseline and Mac access|Reviewed clip rubric|A/C composition|Local controls|
|2|Capture and event alignment|Extract first candidate|Bind slots and facts|Correction and STOP|
|3|Changed control board|Freeze two methods|Method constraints and oracle|Arabic unseen set|
|4|Windows acceptance|Score paired traces|MVP rehearsal and report|Present text correction|
|5|Mac AX and scale cases|Retrieval negatives|Shadow choice adapter|ASR and echo probe|
|6|Visual fallback trials|Compare vision inputs|Planner vs neural timing|Consent and live speech|
|7|Matched native repeats|Independent trace grading|Stress reconciliation|Saudi interruption trials|
|8|Package both host paths|Finalize holdout report|Freeze integration|User guide and demo|
|9|Add second app probe|New demonstrators|Second skill binding|New speakers|
|10|Fault injection|Ablate metadata|State ablations|Local versus cloud study|
|11|Repeatability on clean OS|Adjudicate disagreements|Compute paired intervals|Audit privacy and language|
|12|Install rehearsal|Archive split manifests|Freeze research package|Final presentation|

[Team dependencies](diagrams/rendered/19-team-dependencies.svg) · [Risk owners](RISK_REGISTER.md) · [Proposed issue queue](TEAM_RESPONSIBILITIES.md)
