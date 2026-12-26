# Track D — Interaction & Privacy: submission evidence
**Evidence checkpoint: 26 December 2026. Status: conditional submission candidate, not final acceptance.**

## Scope and architecture
D owns Arabic/English interaction, intent revisions and task-local literal slots, local approval/rejection, STOP, consent and evaluation requests. A owns scoped desktop observations, native action and independent artifact evidence. B owns video-derived skill candidates and recognition evaluation. C owns reviewed skill binding, planning, revision-safe dispatch, reconciliation and EventHost.

```mermaid
flowchart LR
 U["User / Arabic speech or text"] --> D["D: consent, transcript/intent review, local slots"]
 D -->|"IntentUpdate + input epoch + opaque slot refs"| C["C: EventHost / WireSession / RuntimeDriver"]
 C -->|"Bound action + current approval"| A["A: controlled native adapter"]
 A -->|"Observation and settlement evidence"| C
 C -->|"TaskState / pending approval"| D
 D -->|"Local approve / reject / STOP"| C
 B["B: reviewed skill candidate and evidence"] --> C
 D -->|"Opt-in synthetic audio only"| G["Gemini Live"]
 G -->|"Untrusted intent proposal"| D
```
No cloud model authorizes actions. The current shared voice candidate uses a manually armed turn, explicit review and an approved foreground Chrome window; it is not automatic full-duplex or arbitrary desktop execution. The trust boundary remains local; cloud audio is not local-only. D should not execute missing A/C primitives or substitute B candidates.

## Evidence at this checkpoint
| ID | Claim | Evidence and scope |
|---|---|---|
| D01 | Development text recognition | `evaluation/track_d/reports/README.md`: Qwen raw 64/100; guarded 80/100; Saudi guarded 26/40. Later stress 3/10 raw, 5/10 guarded. These are development cases, not unbiased independent results. |
| D02 | Task revisions and literal slots | D-C handoff test and shared voice regression: corrected task invalidates old approval; negation is not cancellation; literal وقف is retained. Software fixture. |
| D03 | Local Chrome STOP before Save | D owner Windows terminal reported PASS, 0 old / 0 new folders, 0 Save starts. Same host, explicit local STOP; C 9933de9, A 6062472. Prior published evidence: `evaluation/track_d/reports/native_stop/D_stop_before_windows_final.json`. Raw file not present in current audit workspace; verify on fresh checkout. |
| D04 | Local Chrome STOP after Save | D owner Windows terminal reported PASS, 0 old / 1 new folder, 1 Save start; UI “تم الحفظ قبل الإيقاف”. Prior evidence file `D_stop_after_windows_final.json` in same directory. Raw file not present here. |
| D05 | Consent revocation and media cleanup | User reported browser media tracks ended and Node regression pass; commits 8137695 and 16f3ab7. Revocation during microphone/session/connect tested. No automatic sensitive-region filtering claim. |
| D06 | Supervised audio-only voice | Candidate archive SkyGlide_D_Shared_Voice_1b38422.zip (not pushed); 4 scenario regressions, 23/23 Python and 4/4 Node test files. A 1b38422, C e4023a6, supplied D 754811a snapshot. C catalog reused from prior 2df9cb5 because source ZIP omitted it; existing prior development fixtures supplemented D source ZIP. See evidence/voice_software.json. No live Gemini, Windows or B learned skill acceptance. |
| D07 | Contract v0.4 | Branch track-d/contracts-v04-draft, 92d9ef3; 21 draft and 3 repin tests rerun here; owner previously reported 13 supervised pytest cases passed (37 total). Pytest not installed in current environment, so 13 not rerun here. A code-pin verification and schema regeneration passed. Production stays disabled. |
| D08 | Joint Explorer software | All 5 supervised scenarios passed in earlier A/C/D software fixture. See evidence/explorer_software.json and contract README_SUPERVISED_AR.md. Not Windows. A owner separately reported 7/7 standalone Explorer, 80 A/LocalDive tests and 5/5 shared scenarios individually; sequential native acceptance still pending due to foreground loss. |
| D09 | Independent evaluation preparation | 100 cases (5 known skills ×16, 20 unknown); ar-SA 40, ar 20, en 20, mul 20. B freeze package checked 11/11 files, 9/9 C lock files, exact normalized overlap 0/179 development hashes; B intake passed, B 17 tests, D scorer 8 tests (rerun here). No independent inference result yet. No claim of universal leakage exclusion. |
| D10 | Gold remains private | B receives only case_id,text,language after joint approved receipt. External predictions: case_id,predicted_skill,predicted_parameters_json,predicted_decision. Decisions ready/clarify/unknown. Unknown is a label, not a wire skill. Known incomplete intent retains canonical ID and verified partial literals. Invalid predictions remain invalid. No test prompts or labels included here. |

## Repository references (observed from supplied snapshots and owner logs)
- [Handbook branch](https://github.com/SkyGlide-Team/SkyGlide/tree/docs/team-architecture-guide) at 6605bfa; original Handbook 69 pages.
- [D interaction](https://github.com/SkyGlide-Team/SkyGlide/tree/track-d/interaction): owner confirmed 8137695 and 16f3ab7 pushes; later evaluation checkpoint source 754811a08e3bc87da4914c8eba9731a689a3a3c5. Confirm actual remote tip before release.
- [D v0.4 92d9ef3](https://github.com/SkyGlide-Team/SkyGlide/commit/92d9ef3) — owner push confirmed. Prior 20eda22, a6d79a3, 6146725.
- [A 1b38422](https://github.com/SkyGlide-Team/SkyGlide/commit/1b38422), PR #3. [C e4023a6](https://github.com/SkyGlide-Team/SkyGlide/commit/e4023a6), PR #6. C package originally pinned A 423e6b9 and D 6146725; b969546 pins A24b07ba and D92d9ef3/754811a. Obtain the actual rebuilt kit and sequential native report.
- [B freeze 947ec3e](https://github.com/SkyGlide-Team/SkyGlide/commit/947ec3e); latest evidence update reported by B c011977. Model Qwen/Qwen3-VL-4B-Instruct, revision ebb281ec70b05090aa6165b016eac8ec08e71b17, predictor v4. Exact original manifest state pending_joint_freeze_approval; team_confirmation_reference null. C lock held_out_authorized false. Do not release holdout until approved receipt.
- Direct workspace GitHub access on 26 Dec failed (TLS certificate chain); no bypass. Subsequently Atheer successfully fetched origin on Windows and supplied the following branch tips. These confirm remote tracking refs at that time, not review of their code:
  - A: `24b07ba` — supervised Chrome bookmark folder renames (previous tested pin `1b38422`).
  - C: `b969546` — paired local qualification, raw outcomes and offline replay (previous tested pin `e4023a6`).
  - B: `c011977`; D interaction: `754811a` (local HEAD equal to origin); D contracts: `92d9ef3`; handbook: `6605bfa`; integration/nb20-rename-approval: `d9fc96a`.
  - D working tree contains pre-existing staged/modified/untracked files. Do not use `git add .`, ordinary unrestricted commit, reset, or clean. Stage and commit explicitly selected documentation paths only after review.
  - Uploaded Git diff reviewed subsequently:
    - A 1b38422..24b07ba adds supervised bookmark-folder rename and changes Windows Chrome/UIA support. None of the six D v0.4 pinned source paths is listed as changed. No Explorer contract repin needed on this evidence. Vendor UIA implementation changes were listed but not included in patch; do a Windows regression with complete Git checkout.
    - C b969546 integration pins now explicitly reference A24b07ba / D754811a / D92d9ef3; adds closeout checks, expanded transcript/STOP rehearsal, planner goal filter and local semantic stream crop. No decision_lock or policy change in provided name-status. The crop is not D automatic privacy redaction. C closeout code still asserts pending_joint_freeze_approval and no independent data seen; reviewed candidates remain inert, NB20/NB21 transfer is not autonomous.
    - Reconstructed only three changed C intelligence Python modules (decision_router, planner, semantic_stream) from supplied e4023a6 source and patch; old/new Git blob prefixes verified. Reran the real C EventHost/D shared voice fixture (A remains 1b38422): all four scenarios and HTTP/literal/voice-only checks passed. This is a partial source regression, not a full b969546 checkout or latest A Windows acceptance. Original voice candidate keeps its known-tested pins; use complete C/A checkout and coordinate optical/native acceptance, no bypass. 
    - B diff 947ec3e..c011977 adds three evidence archives only. This is not a final freeze receipt. Do not release test queries until joint approval. No new code, commit or push is needed for D contract or scorer based on this review. Prior results remain tied to original versions.

## Reproduction (Windows, clean worktrees, existing venv)
Use actual approved A/C worktrees, latest verified D branch, and the review candidate only after a diff review. No new executable installer or security bypass.
```powershell
git fetch origin
git --no-pager branch -r -v
git status --short --branch
git --no-pager log -1 --oneline
```
D interaction (software):
```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest discover -s tests/track_d -p "test_*.py"
node --test tests/track_d/test_privacy_gate.mjs tests/track_d/test_startup_cancel.mjs
```
After reviewing/extracting the separate voice candidate into a dedicated test worktree:
```powershell
& $py -B -X utf8 tests/track_d/check_shared_voice.py --a-root $aroot --c-root $croot
node --test tests/track_d/test_supervised_voice_startup.mjs tests/track_d/test_shared_voice_audio_only.mjs
```
For native acceptance use `track_d/SHARED_VOICE_ACCEPTANCE_AR.md` and run each scenario on a fresh disposable Chrome profile. Keep explicit approvals and the foreground gate; no personal data. Record report and both artifact/host state. Do not manually save or retry an uncertain effect. The current runner is bookmarks.create_folder only, with a reviewed C fixture, not B's learned skill nor Explorer v0.4 voice.
On v0.4 branch:
```powershell
$env:SKYGLIDE_A_ROOT = $aroot
$env:SKYGLIDE_C_ROOT = $croot
& $py -B integration/contracts/v04_draft/test_v04_draft.py
& $py -B integration/contracts/v04_draft/test_repin_v04.py
& $py -m pytest -q integration/contracts/v04_draft/test_supervised_v04.py
```
For B predictions (only after joint freeze):
```powershell
& $py -B evaluation/track_d/bc_alignment_03/test_score_v3.py
& $py -B evaluation/track_d/bc_alignment_03/score_v3.py --help
```
Use the pinned scorer's documented arguments for private gold and unedited predictions; retain gold outside Git. Record run_manifest and aggregate results only.

## Final release gates
See CHECKLIST_AR.md for owners, acceptance tests and missing evidence. Do not claim production scope, real-time full-duplex, five-skill execution, independent accuracy, automatic redaction, Mac parity or video-to-action learning without corresponding proof.
