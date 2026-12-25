# SkyGlide

**An Arabic-first desktop agent that learns a user's method from video, adapts it to a new request and checks the result.**

[Handbook PDF](docs/exports/SkyGlide-Handbook.pdf) · [Offline HTML](docs/exports/SkyGlide-Handbook.html) · [رسالة الفريق بالعربي](docs/TEAM_AR.md) · [Run the first check](docs/START.md) · [Models and hardware](docs/MODELS.md) · [Evaluation and data](docs/EVALUATION.md)

> **Integration in progress · Windows and macOS targets.** The root README maps work across separate branches. The reproducible first run uses a mock desktop, a reviewed test skill and two Arabic folder names. It needs no API key. A full video-to-desktop run remains an acceptance goal.

**The demo we want.** Show SkyGlide how to make a folder through Chrome's Organize menu. Later ask “سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي”. Move the control, then say “لا، سمّه مصادري” before Save. A pass requires the demonstrated route, a new approval and exactly one new folder called **مصادري** in the intended parent. A separate STOP trial must leave no new folder when stopped before commit.

## Engineering handbook

[Executive brief](docs/PROJECT_OVERVIEW.md) · [الدليل التنفيذي بالعربي](docs/TEAM_GUIDE_AR.md) · [20 editable flowcharts](docs/diagrams/README.md) · [Sources](docs/REFERENCES.md)

**First research decision.** Use Chrome to establish real execution and a two-route practice board to measure learning. If the executor offers only one route, it can appear to follow the user even without a demonstration. Switch the demonstration while keeping both routes available.

| Start with | Then inspect |
|---|---|
| [Current evidence](docs/CURRENT_STATE_AUDIT.md) · [Six upstreams](docs/UPSTREAM_COMPARISON.md) | [System design](docs/SYSTEM_ARCHITECTURE.md) · [Technical tradeoffs](docs/TECHNOLOGY_DECISIONS.md) · [Decision records](docs/decisions/README.md) |
| [🟢 A](docs/tracks/TRACK_A_COMPUTER_USE.md) · [🔵 B](docs/tracks/TRACK_B_SKILL_LEARNING.md) · [🟠 C](docs/tracks/TRACK_C_SHARED_BRAIN.md) · [🟣 D](docs/tracks/TRACK_D_INTERACTION.md) | [Interfaces and JSON](docs/INTEGRATION_CONTRACTS.md) · [Voice](docs/LIVE_PROTOCOL.md) · [Prompt library](docs/SYSTEM_PROMPTS.md) |
| [Model register](docs/MODEL_SELECTION.md) · [Compute budget](docs/HARDWARE_AND_COMPUTE.md) | [Training decisions](docs/TRAINING_STRATEGY.md) · [Data cards](docs/DATASETS.md) |
| [Prior work](docs/RESEARCH_CONTRIBUTIONS.md) · [Paired evaluation](docs/EVALUATION_PLAN.md) | [4, 8 and 12 week schedules](docs/IMPLEMENTATION_ROADMAP.md) · [Issue queue](docs/TEAM_RESPONSIBILITIES.md) · [Risks](docs/RISK_REGISTER.md) · [Deployment](docs/DEPLOYMENT.md) |

## Who builds what

| Track | First task | Hand off when… |
|---|---|---|
| 🟢 **A** **Wiam · Computer Use** | [Run A/C in mock mode](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/README.md), then validate one real Windows window. Repeat on Mac. | B can decode a consented clip and C can receive fresh evidence before and after one authorized action. |
| 🔵 **B** **Lujain · Learning & Skills** | [Run the discovery tests](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RUN_RESEARCH.md). Review one clip with A and mark required versus variable steps. | C gets a reviewed version with typed inputs, allowed method, expected effects and evidence references. |
| 🟠 **C** **Leen · Shared Brain** | [Inspect the dynamic adapter](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/docs/track_c/DYNAMIC_SKILLS_RFC.md). Freeze the current planner baseline before comparing neural decisions. | D can interrupt, A receives at most one authorized action and C reconciles its actual effect. |
| 🟣 **D** **Atheer · Interaction & Privacy** | [Exercise new, modify and cancel](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/demo_contract.py). Wire local input onset and STOP before adding audio. | C gets a versioned intent with opaque references. A gets revocable window consent. Users see what changed and can interrupt. |

Names follow branch authorship. The deliverables above are proposed coordination points. Use [branch setup and check commands](docs/START.md) before running any track.

## How the parts fit

![SkyGlide target architecture. D grants consent, A captures video, B reviews the skill and C binds it. During execution C uses intent and UI evidence, authorizes one action and reconciles the result.](docs/figures/architecture.svg)

### Teach mode

1. 🟣 **D** + 🟢 **A** The user selects **one window** and approves recording. A records a silent MP4 and `frames.json` locally. Use the manifest to align evidence with elapsed time. Sampled frames alone cannot reliably reveal which control was clicked.
2. 🟢 **A** + 🔵 **B** Add a consented event timeline for role, action and observed state change. Use the same monotonic clock, exclude keystrokes and secret values, and label inferred steps. Keep the video as the primary demonstration. The timeline is proposed.
3. 🔵 **B** Segment the demonstration, identify the goal and ask the reviewer which steps must be preserved. Replace the demonstrated name with a typed slot. Save a versioned candidate, provenance and expected effects in local memory.
4. 🔵 **B** + 🟠 **C** Approve an exact version. C checks supported actions and observable effects against A's capabilities. Unsupported steps stay pending review. A new candidate cannot grant itself permission to run.

### Live mode

1. 🟣 **D** Accept text first. Optional Gemini Live adds speech and approved screen context. Bind literal values locally, then send `IntentUpdate` with opaque slot references to C.
2. 🟠 **C** + 🔵 **B** Retrieve by task and scope, bind the reviewed version and new arguments, then enforce required method steps. If two reviewed methods fit “بطريقتي”, ask the user to choose. Keep that version for the task.
3. 🟢 **A** + 🟠 **C** Read the approved window. Rank permitted choices using the proposed decision model. Use C's existing planner as the comparison baseline and for multi-step reasoning. A different state representation can sit behind the same interface.
4. 🟠 **C** + 🟣 **D** + 🟢 **A** Validate the exact action against the latest intent, observation and local approval. A rechecks the window and target immediately before acting. One dispatch at a time.
5. 🟢 **A** + 🟠 **C** + 🟣 **D** Return `ActionResult` and a new `Observation`. Compare them with the expected effect. Report uncertainty if proof is missing. A Save that may have committed must be reconciled before any further action.

## Where the design comes from

| Owner | Source and reusable mechanism | SkyGlide choice |
|---|---|---|
| 🟢 **A** | **LocalDive** [UIA](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/a11y/uia.py), [AX](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/a11y/ax.py), [architecture](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/docs/architecture.md) | Keep the vendored desktop foundation at `cc99a8b`. SkyGlide scopes actions to the approved window and records evidence. Existing vendor modules remain available. Vendoring alone does not activate voice, planning or vision. |
| 🟢 **A** | **Freefall** [ring buffer](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/capture/ring.py), [change filtering](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/capture/gate.py), [Windows capture](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/clients/windows/src/win/capture.rs) | Extend A's native window recording into a shared continuous stream. Keep a bounded recent buffer, retain timestamps, sample changes for inference and preserve the teaching timeline. Windows is [upstream preview](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/README.md). |
| 🟢 **A** | **Freefall** [resolver](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/resolve.py) and **LocalDive** [Deixis profile](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/models.toml) | Resolve by role, name, parent and window first. Test a visual model on the newest permitted region when accessibility is insufficient. Ambiguity blocks execution. |
| 🔵 **B** | **Team** [Excel pilot](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/TRACK_B_EXCEL_HANDOFF.md) and [video research](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RESEARCH_V06.md) | Extract reusable skills and verify method adherence on held-out demonstrations. Treat generated conditions as hypotheses for review. |
| 🟠 **C** | **Freefall** [typed decisions](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/decide/base.py) and **LocalDive** [option scoring](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/docs/architecture.md) | Benchmark a learned choice among bounded actions. Do not use the local heuristic fast path as the target decision engine. |
| 🟠 **C** | **Team** [planner](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/planner.py), [dynamic binding](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/dynamic_binding.py), [driver](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/runtime_driver.py) | Keep bounded uniform-cost search as a measured baseline. Planner and world-model selection remain open. |
| 🟣 **D** | **Freefall** [live session](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/agent.py) and [Gemini adapter](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/gemini.py) | D owns conversation, privacy and interruption. A supplies approved video. C owns task decisions. Model tool calls never bypass the local gate. |

The original roadmap also named Playwright, Microsoft Hybrid Computer Use and StreamingVLM. Keep these as evaluation or research alternatives. The first desktop acceptance path uses native UIA/AX with a local video pipeline. Preserve [LocalDive's Apache-2.0 license](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/LICENSE) and review applicable notices before reusing [Freefall MIT code](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/LICENSE). Freefall links describe design references.

## Neural fast decisions

![Fast decision flow. A and D provide evidence. C ranks permitted options or replans. The local revision gate checks every proposal before A resolves a target and executes.](docs/figures/decision-loop.svg)

**Proposed experiment.** C supplies a short list of capability-checked action IDs plus `REPLAN`, `ASK` and `VERIFY`. The model selects one ID. C validates membership, revisions, preconditions and evidence. Invalid, late or uncertain replies cause a hold or clarification. STOP, expiry and approval checks stay deterministic and local.

| Stage | First experiment | Comparison |
|---|---|---|
| 🟢 **A** Capture and grounding | Native video and UIA/AX, then local Deixis 0.8B | Qwen3-VL-2B or UI-TARS-1.5-7B on reviewed targets |
| 🔵 **B** Extraction and memory | Qwen3-VL-4B-Instruct NF4 on a lab GPU, SQLite for reviewed candidates | Qwen3-VL-2B and multilingual retrieval against exact aliases |
| 🟠 **C** Neural choice | Gemini Decision 2 API on approved synthetic facts, or Nemotron Decision 8B on compatible hardware | Small local Qwen constrained to the same choices. Measure whether inference saves total time. |
| 🟠 **C** Planning and state | Current symbolic search with evidence-backed facts | Compare constrained Qwen proposals under the same execution gate. The team has not selected a replacement. |
| 🟣 **D** Arabic interaction | Text and local STOP, then consented Gemini Live Duplex 1 | Gemini Live 1 for multilingual trials and local Qwen3-ASR plus an Arabic voice |
| 🟢 **A** + 🟠 **C** + 🟣 **D** Safety and verification | Host checks, exact targets and independent postconditions | Models can flag uncertainty. Only the trusted host can authorize a change. |

**No training is required for the first integration.** Use a 16 GB laptop for the host and tests. Start with one 4-bit Qwen3-VL-4B job at a time on a T4-class lab GPU using approved synthetic evidence. The Nemotron checkpoints need different hardware. See [model cards, privacy routes, RAM/VRAM estimates and alternatives](docs/MODELS.md).

## What the team has demonstrated

| Evidence | Result | Boundary |
|---|---|---|
| 🟢 **A** [Desktop handoff](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/docs/TRACK_A_HANDOFF.md) | Reported Windows Chrome folder creation with an Arabic name in an English UI. Windows UIA and macOS AX backends exist. | Real Mac execution and native recording acceptance on both systems remain open. |
| 🔵 **B** [NB04–06](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RESEARCH_V06.md) | Enhanced interpreter passed 6/6 eligible synthetic variations. Strict target grounding passed 0/2 in the Sheets/Docs pilot. Operator-assisted transfer passed 1/2. | Generalization to real applications remains unproven. |
| 🟠 **C** [Qwen evaluation](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/docs/track_c/QWEN_BRAIN_FULL_V2.md) | Qwen reactive 17/28 tasks, Qwen + symbolic planner 18/28. Wrong commits 2/28 and 0/28 respectively. | Authored software scenarios with text inference. No live desktop timing or proof of superiority. |
| 🟣 **D** [Arabic text evaluation](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/evaluation/track_d/reports/README.md) | 64/100 raw, 80/100 after the state guard, including 26/40 Saudi commands after guarding. | Development prompts. Speech and live interruption still need evaluation. |
| 🟢 **A** + 🟠 **C** [Acceptance report](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/mock_report.json) | Stale approval rejected, one Save, zero old-name and one corrected-name folder. | Mock backend, fixture skill and literal inputs. No D, video learning or model inference. |

## Milestones and release evidence

![Acceptance plan. Teach a route once, freeze it and request it with new words, a moved control and a corrected value. Score the outcome and the method separately.](docs/figures/acceptance.svg)

| Gate | Owners | Evidence required to close |
|---|---|---|
| 1 · Supervised desktop | 🟢 **A** 🟠 **C** 🟣 **D** | Repeat the mock correction on a disposable Windows profile with local approval and STOP. Record an independent count and the revision trace. |
| 2 · Video to skill | 🟢 **A** 🔵 **B** 🟠 **C** | Decode a real clip, review a candidate and bind its exact version to supported actions without manually substituting a fixture. |
| 3 · Arabic transfer | 🔵 **B** 🟠 **C** 🟣 **D** 🟢 **A** | Execute fresh Arabic commands on a changed layout, compare outcome and route to frozen baselines, reject wrong scope. |
| 4 · Neural routing and voice | 🟠 **C** 🟣 **D** 🟢 **A** | Compare decision accuracy, end-to-end latency and wrong effects. Run Saudi duplex and interruption trials including a disconnected provider. |
| 5 · Platform parity | 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** | Repeat the same cases on macOS and Windows, publish separate denominators and document failures. |

### Suggested sequence for four people

| Iteration | 🟢 A · Wiam | 🔵 B · Lujain | 🟠 C · Leen | 🟣 D · Atheer |
|---|---|---|---|---|
| 1 · Establish the baseline | Verify a disposable Windows window and request Mac access | Mark one clip with fixed and variable steps | Reproduce the mock and publish the capability checklist | Test local approve, correct and stop |
| 2 · Connect evidence | Deliver a native clip and a live observation | Freeze a reviewed skill with evidence | Bind the reviewed version and reject unsupported steps | Connect task-local slots to the host |
| 3 · Challenge the system | Move controls, vary DPI and test AX | Score method adherence independently | Compare neural choices in shadow mode | Test Saudi paraphrases, consent and overlapping speech |
| 4 · Repeat and report | Repeat on both systems | Hold out a second method or document the limitation | Compare paired results and failure traces | Verify interruption timing and user feedback |

Treat these as work packages. Re-estimate after the first native capture and the first Mac session. Run gates 1 and 2 in parallel. D can test input handling and C can benchmark neural choices offline while A validates the desktop. [Experiment design, datasets and training triggers](docs/EVALUATION.md) · [Team runbook and interfaces](docs/START.md)

## Privacy and collaboration

- 🟣 **D** + 🟢 **A** Keep capture off until consent. Restrict context to the selected window. Stop on revocation and discard staged media. Block password fields and unknown scopes.
- 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** Keep raw recordings, credentials, task literals, private traces, model weights and API keys out of Git. Use fictional data. Remote notebooks and team GPU servers cross a device boundary too.
- 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** Open a track PR with the commit, platform, evidence type, test counts, remaining risk and next handoff. Update the table above only when a reproducible result changes.

**Team** · Wiam · Lujain · Leen · Atheer

Private research project under active development.
