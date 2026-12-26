# Track D — Interaction & Privacy: submission evidence

**Checkpoint: 27 December 2026 (Riyadh). Conditional supervised release candidate, not final acceptance.**

This document supersedes the 26 December status summary. The historical JSON evidence files are retained unchanged. See [current release evidence](evidence/release_status_2026-12-27.json) and [Handbook checklist](CHECKLIST_AR.md). The original Handbook has 69 pages; its scope levels are proposed, not an official percentage rubric (p. 5).

## Scope and architecture

D owns Arabic/English interaction, intent revisions and task-local literal slots, local approval/rejection, STOP, consent and independent evaluation. A owns scoped observations, native effects and artifact evidence. B owns video-derived skills and recognition. C owns reviewed skill binding, planning, revision-safe dispatch, reconciliation and EventHost.

```mermaid
flowchart LR
 U["User / Arabic speech or text"] --> D["D: local intent review, consent, slots"]
 D -->|"IntentUpdate + input epoch + opaque slot refs"| C["C: EventHost / WireSession / RuntimeDriver"]
 C -->|"Bound action + current approval"| A["A: scoped native adapter"]
 A -->|"Observation and settlement evidence"| C
 C -->|"TaskState / pending approval"| D
 D -->|"Local approval / reject / STOP"| C
 B["B: reviewed skill candidate and evidence"] --> C
 D -->|"Opt-in synthetic audio only"| G["Gemini Live"]
 G -->|"Untrusted intent proposal"| D
```

A cloud model never authorizes an action. The packaged voice rehearsal is manually armed, audio-only, and requires an approved foreground Chrome window. It is not automatic full duplex, arbitrary desktop execution, or B's learned skill. Cloud audio is not local-only. No automatic sensitive-region redaction is claimed.

## Current repository checkpoint

These short commits were observed in the owner's successful Git fetch terminal output. Direct remote access from the audit workspace was unavailable (TLS certificate chain); no bypass used. Remote tips are not necessarily the versions tested in a packaged runner.

| Track / branch | Commit | Checkpoint |
|---|---|---|
| Handbook: docs/team-architecture-guide | [6605bfa](https://github.com/SkyGlide-Team/SkyGlide/commit/6605bfa) | Reference PDF |
| A: track-a/localdive-integration | [24b07ba](https://github.com/SkyGlide-Team/SkyGlide/commit/24b07ba) | Supervised Chrome rename |
| B: track-b-research-v06 | [99c9ecc](https://github.com/SkyGlide-Team/SkyGlide/commit/99c9ecc) | Final report, independent evaluation pending |
| C: track-c/shared-brain-next | [ee05e28](https://github.com/SkyGlide-Team/SkyGlide/commit/ee05e28) | Packaged Mac qualification and documentation |
| D: track-d/interaction | [bbd79b2](https://github.com/SkyGlide-Team/SkyGlide/commit/bbd79b2) | Consent/capture race fix |
| D: track-d/contracts-v04-draft | [a343d79](https://github.com/SkyGlide-Team/SkyGlide/commit/a343d79) | Backported consent and startup safeguards |

Additional B references: freeze 947ec3e, joint freeze receipt [ab0826b](https://github.com/SkyGlide-Team/SkyGlide/commit/ab0826b387abd05154e7180f54ae2eb37c9337b4), evidence 304dc81, all reported by B. C RC a1bd299 preceded ee05e28. The owner's Git name-status diff a1bd299..ee05e28 lists only `docs/track_c/FINAL_ACCEPTANCE.md` and `integration/track_c_review/evidence/rc-rehearsal.json`; the user's current `VOICE.md` still states the older package pins below.

## Reproduced software and historical native evidence

| Claim | Evidence / exact boundary |
|---|---|
| Arabic development recognition | `evaluation/track_d/reports/README.md`: raw 64/100, guarded 80/100; Saudi guarded 26/40. Later stress raw 3/10, guarded 5/10. Development, not blind test accuracy. |
| Local slot/revision safety | D-C software tests reject stale approvals, preserve exact values, distinguish negation and literal STOP. |
| Native STOP before Save | `evaluation/track_d/reports/native_stop/D_stop_before_windows_final.json`: previously passed on Windows (A6062472/C9933de9). Same EventHost, gate closed, 0 folders, 0 Save starts; no unreconciled effect. |
| Native STOP after Save | Corresponding `D_stop_after_windows_final.json`: 1 final folder, 1 Save start, old count 0, verified before STOP, Arabic saved-before-stop message. Both reports were read and validated from the supplied Git archive. Fixture skill, not voice or B-derived execution. |
| Privacy race repair | bbd79b2 and a343d79: late picker/play/metadata completions cannot reactivate revoked capture; stale events cannot revoke a newer selection; raw and filtered tracks stop; full-screen capture denied. Owner ran 10/10 Node tests per branch on Windows (20/20 combined). These are software tests, not actual provider or native media acceptance. |
| Interaction software | 23 Python unit tests + 6 holdout tests + 8 policy v3 tests + 10 Node tests = 47/47. Rerun from supplied archive 54361e6 with the reviewed privacy patch applied; owner confirmed the patch push. |
| Contracts software | 23 Python unit tests + 6 holdout tests + 21 draft tests + 3 repin tests + 10 Node tests = 63/63. Rerun from supplied archive 92d9ef3 with reviewed privacy patch applied. v0.4 pinned A1b38422 and compatible C v0.3 base. Owner previously reported 13 supervised pytest cases passed; pytest unavailable here, so excluded from the 63. No production enablement. |
| Shared Explorer | Historical software fixture 5/5; A reported 80/80 A/LocalDive tests, standalone Windows Explorer 7/7 and shared 5/5 individually. Sequential common Windows run not yet evidenced for the current release. |
| Shared voice package | Uploaded SkyGlide-Voice.zip: 209/209 manifest files match, 4/4 Node test files, all four software EventHost scenarios pass. Literal/negation, audio-only and HTTP isolated-origin/stale/duplicate/STOP assertions pass. No real microphone, provider inference or Windows run in this audit. |
| Independent dataset | 100 cases: five known skills x16, 20 unknown; ar-SA 40, ar 20, en 20, mul 20. Exact normalized overlap 0/179 B development hashes, not universal leakage proof. Gold schema valid (60 ready/20 clarify/20 unknown). No inference or execution accuracy yet. |

The 110 software tests are the sum of the two branch suites; they overlap in shared regressions and are not 110 independent scenarios. The earlier D voice candidate and its limited A/C fixture evidence remain in `evidence/voice_software.json`; not a published D voice mainline claim. Previous dated evidence retains its earlier state and pin values.

## Packaged voice acceptance: version boundary

The supplied package SHA-256 is `d6b1abdb53ea30a1f9df4afa67251f5402a6a4b3fcb19b46264b8b7dcd9411bf`. All 209 A/C/D source files match its internal manifest; authenticity cannot be established from a self-contained manifest alone. Obtain/compare the sender's independent digest before running.

| Component | Package pins | Latest observed branch |
|---|---|---|
| A | 24b07ba | 24b07ba |
| C | a7a6ce6 | ee05e28 |
| D | 54361e6 plus reviewed voice files | bbd79b2 |

C's package includes a separate reviewed audio-only voice bridge, not a replacement for the current D branch. It does not contain the later generic preview capture fix. Confirm with C whether the pinned audio-only kit is the accepted release or a rebuilt kit is required. Keep it intact: its verifier checks all source bytes. Do not merge its files into D or modify its manifest to silence errors. Run only the approved disposable Chrome profile; never account-sync, use real names, disable foreground checks or bypass security controls.

| Scenario | Expected software and future native oracle |
|---|---|
| correction | One Save, final corrected folder only; stale approval invalid |
| cancel | Zero Save, semantic cancel accepted |
| stop-before | Trusted local STOP at pending action; zero Save |
| stop-after | Trusted local STOP after succeeded; one Save; “تم الحفظ قبل الإيقاف” |

Use the package's `VOICE.md` and verified prerequisites. A/C/D coordinate the four real Windows runs and attach sanitized JSON, not audio or credentials. Voice source integration in D remains pending joint review. Real overlap, provider outage and timing acceptance remain open.

## Independent evaluation — NB22

B reports joint approval recorded at ab0826b as `approved_final_freeze` with confirmation reference; rechecked 11/11 frozen files without modifying V4, model, prompts, retrieval or skill library. C approved policy ready/clarify/unknown; B confirms NB19–21 remain separate. Original technical freeze verification (11/11, 9/9 common C locks, 17 B tests) remains dated evidence; the current receipt contents were not independently downloaded. D owner reports she already sent the blind CSV; B acknowledges receipt/run separately. Await original predictions.csv and run_manifest.json before marking independent inference complete.

Model: Qwen/Qwen3-VL-4B-Instruct; revision ebb281ec70b05090aa6165b016eac8ec08e71b17; predictor V4. Blind CSV columns: case_id,text,language. Private gold never enters Git. Prediction headers: case_id,predicted_skill,predicted_parameters_json,predicted_decision. Unknown is only an evaluation label. Known incomplete intents retain confirmed canonical skill and literals. Do not repair invalid predictions or tune on holdout. Report recognition, parameters, decision and joint accuracy with denominators by language; execution evaluation remains separate.

## Reproduce offline (from the matching branch)

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest discover -s tests/track_d -p "test_*.py"
& $py -B -m unittest discover -s evaluation/track_d/independent_holdout -p "test_*.py"
node --test tests/track_d/test_privacy_gate.mjs tests/track_d/test_startup_cancel.mjs
```

Interaction only:
```powershell
& $py -B evaluation/track_d/bc_alignment_03/test_score_v3.py
& $py -B evaluation/track_d/bc_alignment_03/score_v3.py --help
& $py -B docs/track_d/closeout/verify_closeout.py
```

v0.4: set SKYGLIDE_A_ROOT and SKYGLIDE_C_ROOT to the compatible pinned worktrees, then run draft, repin and supervised tests documented in the contract directory. Verify exact git refs and dependency versions; never replace A/C modules from a different branch.

After receipt verification and predictions delivery, use scorer's documented --gold, --predictions, --report and --verify-c options. Keep private gold, inputs and predictions outside Git until disclosure is authorized. Publish aggregate metrics and sanitized failure categories only. No installation or microphone is required to verify these documents.

## Remaining release gates and limitations

- B+D: receive predictions and run manifest; verify freeze reference/digests and score independently.
- C+A+D: agree package pins; perform four native voice trials plus offline STOP and revocation checks.
- A+C+D: current sequential Explorer acceptance with exact artifact evidence.
- All: qualify reviewed learned-skill execution separately, preserve assisted/autonomous distinction and platform denominators.
- D: update final metrics, limitations, reproduction and PR after each result. Do not claim production readiness, automatic redaction, automatic full duplex, Mac parity or autonomous learned-skill execution without relevant evidence.

Documentation checksums are SHA-256 of UTF-8 file bytes with CRLF converted to LF. This explicitly accommodates Windows Git line ending conversion; no other canonicalization is used. Run the verifier to check the eight documented files. Historical JSONs are preserved.
