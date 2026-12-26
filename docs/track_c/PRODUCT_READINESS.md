# Can a user complete the whole SkyGlide workflow?

**Partly.** The supervised Mac demonstration is repeatable. A new user cannot launch one application, speak Arabic, watch real actions, correct or stop them, teach a method and reuse it after restart. The release runs named scenarios from a terminal. Each has its own host or test harness. No route connects all of the following capabilities.

## Paths verified in source

```mermaid
flowchart TD
  P["D standalone launcher"] --> Preview["Gemini Live preview on 8765"]
  M["Mac release CLI"] --> AX["D transcript replay and Chrome AX"]
  V["Windows voice runner"] --> Inbox["D audio-only page and local review"]
  Inbox --> B["TaskSlots and trusted LocalControl"]
  AX --> B
  B --> H["EventHost for one folder task"]
  H --> R["RuntimeDriver and WireSession"]
  R --> T["C task, verified facts and planner"]
  T --> A["A RuntimePort and FolderRuntime"]
  A --> C["Chrome Bookmarks and disk check"]
  C -->|fresh observation| R
  E["Windows Explorer supervisor"] --> F["Separate EventHost and ExplorerWireSession"]
  W["A WindowStream"] --> G["WindowChanges and region hints"]
  G --> F
  F --> X["A Explorer port, UIA and filesystem"]
  E -->|local STOP| F
  N["B NB20 reviewed projection"] --> S["C compiler, temporary SQLite and lookup"]
  S --> L["D slots and separate rename EventHost"]
  L --> Y["A rename port and offline Chrome via Playwright"]
```

These are separate entry points. Arrows show caller or data flow. The two folder inputs are alternatives. The Windows voice path requires a private D overlay and live acceptance. The graph does not grant an application permission to execute.

1. [D's standalone launcher](https://github.com/SkyGlide-Team/SkyGlide/blob/bbd79b2/track_d/run_live_app.py) calls [the broker](https://github.com/SkyGlide-Team/SkyGlide/blob/bbd79b2/track_d/live_app_server.py) without binding C. Running the broker locally returned the preview HTML on 8765. A trusted caller must supply an existing EventHost and slots to bind controls on 8766. Serving a page establishes no execution link.
2. [Mac bookmarks](../../integration/track_c_review/mac_bookmarks.py) calls D's supplied compose function with A's scoped backend. The Windows handoff uses the same coordinator with separate audio and control origins. An authenticated arm event closes the old input gate before transcription. The operator reviews the staged intent and separately approves Save. STOP closes dispatch locally and preserves prior verified effects. [The A/C harness](../../integration/ac_event_host/run_event_host_acceptance.py) also accepts D controls in mock and supervised modes.
3. [Explorer](../../integration/track_c_review/shared_explorer.py) binds the same host to D control within each case. Window changes invalidate observations. SemanticStream uses ControlRegions, a local contrast check over trusted boxes. The [Deixis trial](../../evaluation/track_c/live/stream_trial.py) uses a separate read-only host. Neither the audio page nor the Mac bookmark route runs that trial.
4. [Learned rename](../../integration/track_c_review/learned_demo.py) requires a specific B export, a C-reviewed mapping and a digest for the disposable lab. It reopens SQLite, looks up an alias, binds values, plans from observed effects and checks the stored result after browser close. The temporary database is removed when the process ends. The original human video and session linkage were not independently reverified. The [A extension](https://github.com/SkyGlide-Team/SkyGlide/blob/d9fc96a/integration/nb20_rename/shared.py) has its own session implementation.
5. [B's Excel pilot](https://github.com/SkyGlide-Team/SkyGlide/blob/c011977/TRACK_B_EXCEL_HANDOFF.md) tests offline workbook changes. [B's gateway](https://github.com/SkyGlide-Team/SkyGlide/blob/c011977/research/novel_gateway.py) handles research inputs. No current launcher binds these to an Excel desktop port.

## Maturity by demonstrated scope

Each level includes the evidence specified for that row only. **1** Not implemented. **2** Implemented in code. **3** Experimentally verified in isolation. **4** Integrated across components. **5** End-to-end verified for a named scenario with an independent outcome. **6** Product ready for supported users, including setup, failures, support and repeat use. No capability has been qualified at level 6.

| Capability | Level | Evidence and boundary |
|---|---:|---|
| One installed application and user session | 1 | [Launcher](../../integration/track_c_review/launch.py) starts separate subprocesses and fixtures. No shared inbox, task view or skill manager. |
| Arabic text and Saudi phrasing | 4 | D bridge, literal values and correction work for bounded requests. The CLI accepts a skill and name. There is no general text assistant. Independent recognition is pending. |
| Live speech into desktop execution | 4 | D's supplied coordinator connects to the Chrome fixture. Replay and local HTTP checks passed. Real microphone, Gemini and desktop together remain unverified. |
| Full-duplex interruption | 1 | A user must arm each turn. Local STOP is separate from speech recognition. |
| Chrome folder creation, correction and local STOP | 5 | [Mac AX](../../integration/track_c_review/evidence/mac.json), synthetic requests and approvals. Disk counts match denial, cancellation, corrected Save and both STOP boundaries. |
| Authorized recording | 5 | One synthetic Chrome window, silent media and independent decoding in the [packaged rehearsal](../../integration/track_c_review/evidence/rc-rehearsal.json). No in-app teaching flow. |
| Change monitoring and structural hints | 4 | Explorer stream and control checks share a host. Continuous visual model inference is absent. Sampled model hints reached a read-only trial at level 3. |
| Explorer folder creation and exact search | 4 | Supervised v0.4 handles partial creation, correction and ambiguous results. [A-only evidence](https://github.com/SkyGlide-Team/SkyGlide/blob/24b07ba/docs/track_a_evidence/explorer_windows.json) and split joint cases cannot certify one shared run. |
| Chrome add bookmark and bookmark search | 3 | Contract and research fixtures only in C. Current A folder capability cannot execute these candidates. |
| Reviewed rename from a B export | 5 | [NB20](../../integration/track_c_review/evidence/nb20-rc.json) executed a previously extracted method on a fresh name. Scope starts at the reviewed export and ends at verified offline Chrome storage. |
| Teach from the product and reuse after restart | 1 | No product capture-to-review flow, durable user catalog or later-session selection. NB21 is assisted evidence. |
| Dynamic skills and composition | 4 | [Registry](../../intelligence/dynamic_registry.py), binding and reviewed operator search work in controlled scopes. Cross-skill desktop composition has no product release. |
| Learning from outcomes | 3 | [Experience](../../intelligence/experience.py) and [knowledge store](../../intelligence/knowledge_store.py) aggregate evidence, track feedback and propose reviewed rules. No deployed continual improvement or weight updates. |
| New task combinations | 3 | [Calculator](../../integration/track_c_review/evidence/calculator.json) and authored Chrome tasks reuse search within explicit affordances. Calculator uses a custom display reader, operator semantics and input grammar. Excel is a B experiment. |
| Neural recovery | 3 | [Controlled trials](../../evaluation/track_c/live/QUALIFICATION.md) validate proposals. The default runtime has no neural provider. |

## Minimum work for a usable first release

Start with a disposable Chrome Bookmarks scope. Preserve one EventHost per active task, one port and one revision history. Treat other apps as separate releases.

| Owners | Missing link and dependency | Acceptance test |
|---|---|---|
| C, D, A | Connect one launcher to the real host, a trusted text field, status, window selection and per-action approval. Requires A's window and identity contract. | From a clean install choose the window, submit Arabic text, see the pending action, deny it and verify zero writes. Switching windows must prevent any start. |
| D, C | Route consented microphone onset and text edits to that same gate. Keep local STOP usable during provider loss. | Speak while Save is pending without pressing a turn button. Old approval fails. Approve the new name once. Cancel in a separate task. STOP before and after Save must match disk even offline. |
| A, B, C, D | Connect recording consent, versioned extraction, evidence review, approved capability binding and a durable per-user registry. | With consent record one method. A reviewer verifies source identity and effects. Restart, retrieve by Arabic alias and run with a new name. Reject ambiguity and revoked versions. Verify identity and contents independently. |
| A, C | Feed authorized changes and fresh structural reads to the selected app host. Add new operations only with explicit effects and independent verifiers. | Move a target, interrupt capture and change focus. Replan only on fresh evidence. Unknown controls cause abstention. Verify a new ordering of approved operations without adding a task script. |
| B, C | Keep outcome proposals separate from approved knowledge. Require review, rollback and a measured transfer test before claiming continual learning. | Compare a new reviewed version against the previous version on distinct tasks. Revocation must prevent reuse. No evaluation material may enter memory. |

**External gates** are a single original Windows return, four authorized Gemini Live reports, B's independent run and D's scoring. B recorded joint freeze approval for recognition only at ab0826b. These checks do not supply the missing product UI or teaching flow. See [release status](FINAL_ACCEPTANCE.md) and [model boundaries](../../evaluation/track_c/live/QUALIFICATION.md). Optional neural recovery is not a prerequisite for the first supported task.

## Audit evidence

The review started at ee05e28. It covered [A's actual adapters](https://github.com/SkyGlide-Team/SkyGlide/blob/24b07ba/docs/TRACK_A_HANDOFF.md), B's research update 99c9ecc, D interaction bbd79b2, draft a343d79 and the private pinned voice overlay. [The integration tracker](INTEGRATION_TRACKER.md) separates later evidence from package inputs. The [dynamic skill proposal](DYNAMIC_SKILLS_RFC.md) is not an adopted extension to the public contract.

The standalone D server returned its preview page locally without credentials. The software A/C/D host separately applied a correction and saved once. The original release preflight passed. A temporary review build passed preflight and the NB20 rename rehearsal with synthetic approval in offline Chrome. The native Mac results in the table come from the original release rehearsal. The audit did not rerun GPU inference, the entire native Mac sequence, Windows desktop acceptance or cloud voice.
