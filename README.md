# SkyGlide

> Beyond automation — an adaptive agent that observes, learns, adapts, and acts.

**Private research checkpoint · Track B v0.6 · 24 December 2026**

SkyGlide is an Arabic-first adaptive computer-use research project. Its goal is to learn reusable skills from visual demonstrations, execute them in changing interfaces, and prioritize privacy and user authorization. The current research build is not a production-ready autonomous agent.

## Research architecture

```mermaid
flowchart LR
    A[Reviewed visual demonstration] --> B[Qwen3-VL-4B-Instruct]
    B --> C[Constrained Dynamic Skill JSON]
    C --> D[Schema validation and candidate freeze]
    D --> E[Scope and authorization gate]
    E --> F[Semantic target resolver / interpreter]
    F --> G[Independent outcome verification]
    G --> H{Outcome confirmed?}
    H -->|Yes| I[Research result]
    H -->|No| J[Bounded retry if authorized and safe]
    J --> G
    H -->|Unresolved| K[Stop and report]
```

The real-app pilot uses a supervised Computer Use bridge. Autonomous target grounding and goal-completeness repair remain open research problems.

## Research milestones and measured results

| Stage | Experiment | Observed outcome |
|---|---|---|
| NB03 | Excel vision pilot and parameterized candidate memory | Prior Track B handoff; see [Excel handoff](TRACK_B_EXCEL_HANDOFF.md). |
| NB04 | Novel skill extraction, constrained decoding, frozen candidate | 4/4 synthetic holdout tasks executed; original model verification 0/4. |
| NB05 | Semantic verification and bounded recovery | 6/6 eligible synthetic tasks vs 4/6 original; agreement 8/8; transient recovery 2/2; privacy canaries 4/4. |
| NB06 | Real Google Sheets and Docs pilot | 0/2 initial JSON validation, 2/2 on richer evidence; strict grounding 0/2; supervised transfer 1/2; scope rejection 1/1. |

**Important:** these are small, controlled tests, not a general reliability benchmark. NB05 fixed-coordinate replay is not an adaptive replay baseline. NB06 used fictional inputs, operator-provided selection binding and semantic mapping; Docs failed to complete the objective despite valid JSON. No claim of end-to-end autonomy.

## Technologies

| Component | Technology / status |
|---|---|
| Vision model | Qwen3-VL-4B-Instruct (pinned revision; 4-bit NF4; T4 Colab experiments) |
| Browser execution | Playwright isolated fixtures; supervised Computer Use for real-app pilot |
| Skill representation | Dynamic Skill JSON, schema validator, SHA-256 frozen candidate |
| Verification & recovery | Semantic target checks, independent outcome checks, one authorized retry on synthetic fixture |
| Skill memory | Prior Track B local SQLite candidate lookup; integration pending |
| Desktop execution | Microsoft Hybrid Computer Use (planned integration) |
| Speech / streaming vision | Qwen3-ASR-0.6B / StreamingVLM (proposed) |

## Repository guide

- [Integration guide](INTEGRATION.md) — existing v0.4 integration kit and offline setup.
- [Track B Excel handoff](TRACK_B_EXCEL_HANDOFF.md) — NB03 pilot and prior transfer results.
- [Research checkpoint](research/RESEARCH_V06.md) — NB04–NB06 protocols, metrics, candidate hashes, limitations and next steps.
- [Research results](research/results/benchmark_v06.json) — machine-readable measured outcomes.

## Privacy by design

- Restrict authorized scope and reject ambiguous or unresolved controls.
- Never store passwords, API keys, private recordings, raw frames or personal credentials in Git.
- Use reviewed synthetic test data. Keep original recordings and evidence outside Git.
- Remote Colab inference is not local processing. Local privacy is a future requirement.
- Do not retry non-idempotent actions blindly.

## Development roadmap

- [x] Text-based prototype
- [x] NB03 Excel vision pilot
- [x] NB04 constrained skill extraction (synthetic)
- [x] NB05 semantic verification & bounded recovery (synthetic)
- [x] NB06 real-application pilot (mixed outcome)
- [ ] NB07 autonomous grounding, typed scope parameters and goal-completeness self-repair
- [ ] Independent human demonstrations and larger, pre-registered benchmark
- [ ] Local-first privacy, skill memory integration, voice interaction, final system integration

## Team

- Lujain
- Wiam
- Atheer
- Leen

Private repository for team collaboration. Research checkpoint under active development.
