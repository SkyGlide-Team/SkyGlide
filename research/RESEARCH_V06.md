# Track B Research Checkpoint — v0.6

Date: 24 December 2026. This checkpoint documents the measured NB04–NB06 experiments. The original Colab notebook and reviewed synthetic evidence are kept outside Git; this document is a research handoff, not a claim of production readiness.

## Research question
Can a vision-language model infer reusable computer-use skills from observed visual demonstrations, and can a constrained, state-aware interpreter execute them on unseen inputs while failing closed when targets or outcomes cannot be verified?

## NB04 — Novel skill discovery
- Model: Qwen/Qwen3-VL-4B-Instruct; revision `ebb281ec70b05090aa6165b016eac8ec08e71b17`; 4-bit NF4 on Tesla T4.
- 12 reviewed, SHA-verified frames of a synthetic review-status interface. 6,931 input tokens, 70.51 s inference. The model did not receive fixture answers or test cases.
- A strict schema and execution gate validated an unmodified candidate. Frozen SHA-256: `22e8845e7d6ca38e06c9b5e6400c0536f93666c0f9e911b96bbf36d7ba35c92c`.
- Learned sequence: click review-status combobox, select supplied status parameter, click Apply. Independent oracle confirmed 4/4 task successes on four held-out fixture variants. Original model postconditions failed 0/4 agreement on successful tasks (incorrect textbox role and renamed confirmation button).
- Initial schema/decoder attempts were rejected; decoder grammar compatibility was corrected without changing strict validation or supplying expected answers.

## NB05 — Semantic verification and bounded self-correction
Same frozen candidate, no additional model inference. Isolated Chromium with external downloads/navigation disabled. Six eligible positive variations (original 4 + two transient confirmation failures); two negative controls (persistent failure and ambiguous duplicate target). Independent fixture oracle separate from interpreter.

| Method | Positive tasks | Verification agreement | Transient recovery | Negative no-commit | Median runtime (s) |
|---|---:|---:|---:|---:|---:|
| Fixed-coordinate replay | 0/6 | N/A | 0/2 | 1/2 | 0.0279 |
| Original Qwen interpreter | 4/6 | 4/8 | 0/2 | 2/2 | 0.1948 |
| Enhanced interpreter | 6/6 | 8/8 | 2/2 | 2/2 | 0.2268 |

The enhanced interpreter checks actual selected value, live confirmation signal, semantic role and element identity. Only one authorized retry is allowed when the selected value is correct and confirmation is absent. An adversarial denial containing the desired value exposed a false positive in the initial suffix matcher; after hardening explicit confirmation grammar, denial was rejected and all benchmark outcomes remained unchanged. Retry permission disabled: zero retries. Privacy canaries: email redaction, secure-field redaction, unauthorized scope rejection, and canaries absent from results all passed (4/4).

Protocol SHA-256: `a5ae8245cf261ac086b886be2e6736080e4b682f3dc63005aa8f74213512a327`. Scope-specific confirmation grammar and fixed-coordinate, non-parameterized replay limit generalization.

## NB06 — Real-application pilot
Two genuine Google Workspace applications; only fictional data and privacy-reviewed crops. Initial two-frame demonstrations rejected. Richer three-frame demonstrations plus generic nonempty-evidence prompt validated both candidates; changes in capture and prompt are confounded.

| Attempt | Result | Tokens | Inference (s) |
|---|---|---:|---:|
| Sheets: bold | Rejected (subtle change not identified) | 1553 | 49.56 |
| Docs: bullet list | Rejected (objective recognized, missing steps) | 1637 | 22.96 |
| Sheets: yellow fill | Validated, 2 actions | 1911 | 38.46 |
| Docs: list style | Validated, 1 incomplete action | 1973 | 35.43 |

Frozen candidates: Sheets `d758d18c72b1d045f5211fcd6cb0538c426c9645c274e81bd120248e298a9a17`; Docs `2101769266c27b52d09480bcb98f734d030d2200955903209b2b733e8b7242e1`. Both original target anchors failed exact grounding. An operator supplied a scope binding and localized exact control mappings through Computer Use, without editing the candidate JSON.

- Sheets: on unseen E12:E14 (values 63, 11, 82), the two frozen actions opened fill color and selected yellow; visual oracle confirmed target changed, adjacent D12:D14 unchanged. 0.695 s action latency. **Pass under supervised bridge; strict grounding blocked.**
- Docs: on four unseen paragraphs, the only frozen action opened list style dropdown; bullet formatting remained inactive. 0.332 s. **Fail**. Separate operator reference control succeeded but is not model success.
- Wrong-scope negative: intended E12:E14, observed D12:D14; blocked before any modifying action. No blind retry of formatting toggles.

Overall schema validation 2/4 attempts; after richer evidence 2/2. Strict grounded execution 0/2. Supervised action transfer 1/2. Wrong-scope rejection 1/1. Valid JSON is necessary, not sufficient for goal attainment.

## Privacy and limitations
- Original recording, raw frames, personal account data and model weights stay outside Git. The measured trials use synthetic content; remote Colab is not fully local privacy.
- NB04/NB05 are controlled synthetic fixtures; NB06 is a two-case operator-assisted pilot, not a large independent human demonstration dataset.
- No production-ready execution or full autonomous generalization claim. Evidence and prompt changed together on retry.
- Existing Track C and Track D integrations remain unchanged.

## NB07 acceptance criteria
1. Generalize selected range and other parameters by typed scope, not hardcoded demo anchors.
2. Resolve unique UI controls with app-independent semantic grounding; fail closed on ambiguity.
3. Check goal/step completeness and verify independent outcome, not menu visibility.
4. Bound repair and retry to authorized, idempotent operations.
5. Freeze adapters, collect independent human demonstrations, test multiple new tasks, report all failures.
6. Move reviewed frame handling and redaction locally where practical.
