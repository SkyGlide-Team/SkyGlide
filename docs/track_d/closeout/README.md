# Track D — Interaction & Privacy: submission evidence

**Checkpoint: 27 December 2026 (Riyadh). Conditional supervised release candidate, not final acceptance.**

This document supersedes the earlier 27 December checkpoint following publication of NB22 and review of C's unified MVP acceptance evidence. The historical JSON evidence files are retained unchanged. See [current release evidence](evidence/release_status_2026-12-27.json) and [Handbook checklist](CHECKLIST_AR.md). The original Handbook has 69 pages; its scope levels are proposed, not an official percentage rubric (p. 5).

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
 G -->|"Untrusted transcript (candidate) / legacy proposal"| D
```

A cloud model never authorizes an action. The packaged voice rehearsal is manually armed, audio-only, and requires an approved foreground Chrome window. It is not automatic full duplex, arbitrary desktop execution, or B's learned skill. Cloud audio is not local-only. No automatic sensitive-region redaction is claimed.

## Current repository checkpoint

These short commits were observed in the owner's successful Git fetch terminal output. Direct remote access from the audit workspace was unavailable (TLS certificate chain); no bypass used. Remote tips are not necessarily the versions tested in a packaged runner.

| Track / branch | Commit | Checkpoint |
|---|---|---|
| Handbook: docs/team-architecture-guide | [6605bfa](https://github.com/SkyGlide-Team/SkyGlide/commit/6605bfa) | Reference PDF |
| A: track-a/localdive-integration | [24b07ba](https://github.com/SkyGlide-Team/SkyGlide/commit/24b07ba) | Supervised Chrome rename |
| B: track-b-research-v06 | [86df246](https://github.com/SkyGlide-Team/SkyGlide/commit/86df246) | B reported final report updated with NB22; original receipt verified from supplied bytes |
| C: track-c/shared-brain-next | [ee05e28](https://github.com/SkyGlide-Team/SkyGlide/commit/ee05e28) | Packaged Mac qualification and documentation |
| C: track-c/product-readiness | [12a147c](https://github.com/SkyGlide-Team/SkyGlide/commit/12a147c) | Inventory and verification documentation |
| C: track-c/unified-mvp | [4b350b6](https://github.com/SkyGlide-Team/SkyGlide/commit/4b350b6) | Native Mac UI, restart and Calculator evidence |
| A integration: integration/nb20-rename-approval | [d9fc96a](https://github.com/SkyGlide-Team/SkyGlide/commit/d9fc96a) | Reported native scoped rename and local approval |
| Windows preflight: fix/windows-stream-preflight-clock | [2b82eb1](https://github.com/SkyGlide-Team/SkyGlide/commit/2b82eb1) | Synthetic timestamps fix; full run pending |
| D: track-d/interaction | [7985e47](https://github.com/SkyGlide-Team/SkyGlide/commit/7985e47) | Owner confirmed push, clean detached worktree, 47/47 software tests and 8/8 documentation checks |
| D: NB22 report | [25d93a9](https://github.com/SkyGlide-Team/SkyGlide/commit/25d93a9) | Published aggregate reports |
| D: track-d/interaction privacy fix | [bbd79b2](https://github.com/SkyGlide-Team/SkyGlide/commit/bbd79b2) | Consent/capture race fix |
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
| Independent dataset | 100 cases: five known skills x16, 20 unknown; ar-SA 40, ar 20, en 20, mul 20. Exact normalized overlap 0/179 B development hashes, not universal leakage proof. Gold schema valid (60 ready/20 clarify/20 unknown). NB22 independent text scoring published at 25d93a9; no execution accuracy claimed. |

The 110 software tests are the sum of the two branch suites; they overlap in shared regressions and are not 110 independent scenarios. The earlier D voice candidate and its limited A/C fixture evidence remain in `evidence/voice_software.json`; not a published D voice mainline claim. Previous dated evidence retains its earlier state and pin values.

## Packaged voice acceptance: version boundary

The supplied package SHA-256 is `d6b1abdb53ea30a1f9df4afa67251f5402a6a4b3fcb19b46264b8b7dcd9411bf`. All 209 A/C/D source files match its internal manifest; authenticity cannot be established from a self-contained manifest alone. Obtain/compare the sender's independent digest before running.

| Component | Package pins | Latest observed branch |
|---|---|---|
| A | 24b07ba | 24b07ba |
| C | a7a6ce6 | ee05e28 (shared brain); 4b350b6 (unified MVP) |
| D | 54361e6 plus reviewed voice files | 25d93a9 (report); bbd79b2 (privacy code) |

C's package includes a separate reviewed audio-only voice bridge, not a replacement for the current D branch. It does not contain the later generic preview capture fix. Confirm with C whether the pinned audio-only kit is the accepted release or a rebuilt kit is required. Keep it intact: its verifier checks all source bytes. Do not merge its files into D or modify its manifest to silence errors. Run only the approved disposable Chrome profile; never account-sync, use real names, disable foreground checks or bypass security controls.

| Scenario | Expected software and future native oracle |
|---|---|
| correction | One Save, final corrected folder only; stale approval invalid |
| cancel | Zero Save, semantic cancel accepted |
| stop-before | Trusted local STOP at pending action; zero Save |
| stop-after | Trusted local STOP after succeeded; one Save; “تم الحفظ قبل الإيقاف” |

Use the package's `VOICE.md` and verified prerequisites. A/C/D coordinate the four real Windows runs and attach sanitized JSON, not audio or credentials. Voice source integration in the official release remains pending joint review. Real overlap, provider outage and timing acceptance remain open.

## Transcript-first supervised voice — review candidate (27 December 2026)

D prepared a six-file patch against the exact older audio-only kit identified above, not against the published interaction branch. D parses a final user transcript from a manually armed turn locally with a bounded literal grammar; the dedicated shared-voice session no longer declares the Gemini function tool. Model function calls cannot stage requests. The server accepts transcript-only requests for review, consumes an epoch at most once, rejects stale/duplicate turns and keeps local authenticated approval, slot binding, foreground restrictions and STOP. The legacy demo broker and frozen NB18 V4/NB22 evaluation are unchanged. The scope is bookmarks.create_folder, correction of its requested name and semantic cancellation, not the five-skill voice catalog. Gemini still receives explicitly consented synthetic audio; this is not a local ASR or automatic duplex claim.

The patch SHA-256 is `9f3d64c521d60a2685d752a73f7f9086c7c7e8f72bd81cc30e7b36bf1092427f`. The owner reported successful publication of the patch artifact (not the integrated sources) on [track-d/transcript-first](https://github.com/SkyGlide-Team/SkyGlide/tree/track-d/transcript-first), at `handoff/track_d/transcript_first/SkyGlide_D_Transcript_First_Voice.patch`. Exact remote commit/hash was not independently retrieved. The four source/test paths missing from the public interaction checkout prevented direct application there; no forced application or manifest bypass was used.

| Evidence | Result |
|---|---|
| Review workspace, patched disposable kit | 5/5 Node test files; seven printed Python integration checks including four EventHost mock-native scenarios. Correction/stop-after: one Save; cancel/stop-before: zero Save. No actual OS input, provider or microphone. |
| D owner, Windows, verified original kit then patched separate copy | PATCH APPLIED; 5/5 Node test files, zero failures, including final armed transcript independent of tools, revocation races, unexpected-video rejection and provider-error/disconnect simulations. Windows Python scenario output was not supplied in the final terminal excerpt. |
| Official updated package and real audio | Pending C review/rebuild with approved pins and sender digest; A/C/D native Windows correction/cancel/stop-before/stop-after, provider loss, consent and artifact evidence pending. No claim of final voice acceptance. |

Do not reuse the modified temporary copy as an officially verified kit: its original manifest intentionally no longer matches after patching. C must integrate the review patch into controlled source, retain current privacy fixes and publish a rebuilt verified package. A should exercise the actual voice with local approval/STOP and return sanitized reports only. No model tuning or holdout reuse.

## Transcript-first V2 — software hardening and latency (27 December 2026)

D owner confirmed successful push of V1 review artifact at 72b41b2 and V2 at [b74d7f2](https://github.com/SkyGlide-Team/SkyGlide/tree/b74d7f2/handoff/track_d/transcript_first). The V2 branch contains a full ten-file review patch against the original older kit, plus the sanitized manual-arm latency report, not integrated product sources. Use V2 INSTEAD of V1 on a fresh verified original kit. The preceding mainline documentation checkpoint e3dbee9 and V2 artifact push are confirmed by the owner's terminal output, not independent remote retrieval.

| Artifact | SHA-256 of supplied LF source bytes |
|---|---|
| SkyGlide_D_Transcript_First_Voice_v2.patch | `7e4c1250cd686e95f67bb8ad3e3243bf570696b4d3770f60b7d64a6de86efc20` |
| SkyGlide_D_Manual_Arm_Latency.json | `fe9ab85dca962ebcb7b77db9e17c2d49a59941f11a0c168d03b9f22d2db068e7` |

Windows Git reported LF-to-CRLF conversion warnings at staging; preserve original LF bytes for digest verification (or explicitly compare LF-normalized text). The remote bytes were not independently fetched. Do not modify the kit manifest to accept a patched checkout. C should integrate the changes into the current approved source, retain the later privacy fixes, publish new independent pins/digests and rebuild the official package.

V2 added fixed clarification reasons for missing scope/name, ambiguous restore, negated STOP, wrong phase and no change. The phrase “خلاص وقف” creates a reviewed semantic cancellation candidate, NOT trusted immediate emergency STOP; physical local STOP is unchanged. Ambiguity and negation stay frozen with no automatic resume or executable proposal. Names are preserved literally. Recognition remains a narrow bookmark-folder grammar and is not a new five-skill model or update to NB18 V4/NB22.

| V2 evidence | Result / boundary |
|---|---|
| Local review workspace JavaScript | 5/5 test files, no failures; armed transcript, revocation/startup, provider loss simulation, display capture denial, no raw transcript history on voice page. |
| Local review workspace A/C/D Python | 10 printed checks passed, including active-task ambiguity/negation remains frozen, four EventHost fixture scenarios, blocked marker and opaque wire/action. Correction/stop-after each one mock Save; cancel/stop-before zero. Not native Windows results. |
| Synthetic manual-arm timing | 100/100 separate fresh tasks each with pending Save, zero stale approvals accepted, zero Save starts and zero mock folders. p50 3.042 ms; p95 11.344 ms; max 17.884 ms. Includes local invocation, host view and actual stale-approval rejection; excludes browser/HTTP, ASR, actual speech onset, OS, provider and network. Below proposed Handbook p95 150 ms target for this *software analogue only*. |
| Exploratory repeated corrections | A single long task reached needs_review before 100 repetitions; not counted as success or root-cause diagnosis. Fresh-task protocol has a separate denominator. |
| Privacy negative test | Fictional marker in unsupported command: no candidate, provider call, response echo or captured HTTP logs. Supported synthetic literal remains in trusted local candidate/slot, not the IntentUpdate or Action. Raw transcript history removed from untrusted voice origin display. Not an audio-redaction system; consented spoken audio can reach Google before local parsing. No general guarantee for other logs, applications or sensitive spoken content. |
| Actual V2 Windows / native voice acceptance | Pending; V1 owner Windows 5/5 remains historical evidence only. No V2 owner Windows rerun has been supplied. |

V2 is a candidate artifact for review, not an accepted official voice package. A/C/D should test correction, speech cancellation, STOP before/after Save, ambiguity/negation, provider loss and consent revocation with synthetic inputs and independent artifact oracles, then report real onset-to-freeze and audio limitations. B's frozen NB22 results remain unchanged and closed.

## Unified Mac MVP — C acceptance update

Source: owner-provided Git output of [ACCEPTANCE.md](https://github.com/SkyGlide-Team/SkyGlide/blob/4b350b6/integration/mvp/ACCEPTANCE.md) and [README.md](https://github.com/SkyGlide-Team/SkyGlide/blob/4b350b6/integration/mvp/README.md) at 4b350b6. These are C-reported results, not D reruns. The private Mac ZIP pins C core 1afb4c61ff1457ef0a6836e32dde2f657e7394f3 and application b784946b8add75dfff3fc05bd8d3f17146ab4f16. The documentation also states that Windows/Voice release packages retain D privacy commits bbd79b2 and a343d79; this does not establish that the separately supplied older voice ZIP was rebuilt. Do not substitute branch tips for package pins.

| Native Mac console evidence reported by C | Result / scope |
|---|---|
| Arabic launcher and shutdown | Passed; untrusted origin/token rejected with HTTP 403 |
| Text correction and revision-bound approval | Stale approval rejected; only revision 2 saved |
| STOP before/after Save; cancel | Zero/one/zero writes respectively; revocation passed |
| Restart and NB20 learned rename | Reviewed offline lab alias persisted; unknown alias rejected; identity, parent and ordered children preserved |
| Calculator transfer | Results 22 and 13; obsolete step rejected; separate harness outside the console |
| Voice | Transcript replay/software backend only; no configured provider key, actual audio or full duplex not tested |
| Recording and learning | New recording not tested in MVP; arbitrary extraction unavailable; reviewed existing export only |

C reports the approved freeze receipt matches 11 B manifest entries and nine C locks. D subsequently received the actual receipt bytes, matched its exact hash to the NB22 run manifest, and verified the frozen archive below. C's old statement that B inference/D scoring were pending is superseded by the published D NB22 report, not by a new execution run. The sequential Windows 3+5+7 and four native voice returns remain requested.

## Windows NB20 shared local approval — A acceptance update

Source: owner-provided Git output from [d9fc96a](https://github.com/SkyGlide-Team/SkyGlide/commit/d9fc96a57479ad6f40956d382f34371f0ab16ede), [report](https://github.com/SkyGlide-Team/SkyGlide/blob/d9fc96a/integration/nb20_rename/windows_acceptance_report.json) and [integration README](https://github.com/SkyGlide-Team/SkyGlide/blob/d9fc96a/integration/nb20_rename/README.md). The report states native=true, automated_test_approval=true, passed=true and stage=verified. This is reported native evidence; D did not rerun it. The runner used C e4023a65037933a278da777f41bf75c66db6f5be and D 754811a08e3bc87da4914c8eba9731a689a3a3c5, not the current D documentation checkpoint bcf4c0a.

| Scenario | Reported result |
|---|---|
| Duplicate destination | No approval, no write |
| Denied approval | No write |
| STOP before Save | No write |
| Stale approval after correction | Rejected |
| Corrected rename | Initial count 1; old and draft counts 0; new count 1; same parent, same folder identity, same ordered children; verified independently via Chrome Bookmarks store |

The entry point uses explicitly selected rename and quoted Arabic text, D TaskSlots, opaque references, C EventHost/RuntimeDriver and D LocalControl.approve with a scoped rename-aware supervisor. The runner synthesizes operator approvals under test; it is not a human-approval UX trial. The existing public v0.3 and supervised Explorer v0.4 contracts do not define rename. Production wire registration, D app approval view and use of B's compiled research candidate remain pending C/D review; therefore this is a bounded A/C/D native integration proof, **not proof that the B-compiled skill ran end-to-end**. Keep NB18/NB22 separate.

The other branch [2b82eb1](https://github.com/SkyGlide-Team/SkyGlide/commit/2b82eb18f8091e9e8fe9a700864032d77473fbdb) changes synthetic stream timestamps in `integration/track_c_review/window_checks.py` (one file, 10 added and 2 removed lines per owner Git stat). The commit is a preflight fix, not a passing full sequential Windows report. No merge or new run is asserted here.

## Independent evaluation — NB22

B reports joint approval recorded at ab0826b as `approved_final_freeze` with confirmation reference; rechecked 11/11 frozen files without modifying V4, model, prompts, retrieval or skill library. C approved policy ready/clarify/unknown; B confirms NB19–21 remain separate. Original technical freeze verification (11/11, 9/9 common C locks, 17 B tests) remains dated evidence; the original approved receipt was subsequently supplied and its exact bytes independently verified against the run manifest (not downloaded from remote Git). D owner reports she already sent the blind CSV; B acknowledges receipt/run separately. D received the original predictions.csv and run_manifest.json, independently scored all 100 responses with the frozen C-aligned v3 policy (e4023a6), and the owner successfully pushed the six sanitized report files at [25d93a9](https://github.com/SkyGlide-Team/SkyGlide/tree/25d93a9/evaluation/track_d/reports/nb22). The input, predictions and gold digests and all 100 case IDs match. Eight scorer tests passed. The original approved receipt arrived separately and matches the run-manifest SHA-256 exactly: `5f30d2815d51693f7ef0a71d5f2efdd0690c4d5d91b1f3aa76e05ea64a466980`. D independently verified the original manifest digest, all 11/11 frozen files, unchanged original manifest fields (excluding approval metadata), and the development validation summary digest. Status is approved_final_freeze; the recorded team confirmation reference is present, but its underlying document was not independently rehashed. B subsequently supplied separate reproduction evidence at 9c77a60: D verified all three regenerated artifact hashes, byte-identical scored CSV, original diagnostics digest (7 rows), and 100/100 regenerated projected entries matching the CSV. The original and reproduction manifests differ only in the raw predictions digest; the original raw bytes remain unavailable. No replacement of the original scored run or change to metrics. **NB22 independent text evaluation is approved and closed; the execution and voice acceptance gates remain separate.**

Model: Qwen/Qwen3-VL-4B-Instruct; revision ebb281ec70b05090aa6165b016eac8ec08e71b17; predictor V4. Blind CSV columns: case_id,text,language. Private gold never enters Git. Prediction headers: case_id,predicted_skill,predicted_parameters_json,predicted_decision. Unknown is only an evaluation label. Known incomplete intents retain confirmed canonical skill and literals. Do not repair invalid predictions or tune on holdout. Report recognition, parameters, decision and joint accuracy with denominators by language; execution evaluation remains separate.

| Metric | NB22 |
|---|---:|
| Skill recognition | 87/100 |
| Parameter grounding | 79/100 |
| Decision accuracy | 82/100 |
| Joint exact match | 76/100 |
| Known joint exact match | 56/80 |
| Unknown joint exact match | 20/20 |
| Exact ready precision | 46/54 (85.19%) |
| False-ready among non-ready gold cases | 4/40 (10%) |
| Ready coverage | 54/100 |

| Language | N | Skill | Parameters | Decision | Joint exact |
|---|---:|---:|---:|---:|---:|
| Saudi Arabic (ar-SA) | 40 | 90% | 85% | 85% | 82.5% |
| Arabic (ar) | 20 | 85% | 80% | 80% | 75% |
| English (en) | 20 | 75% | 75% | 75% | 70% |
| Mixed (mul) | 20 | 95% | 70% | 85% | 70% |

| Skill | Exact / N |
|---|---:|
| bookmarks.create_folder | 13/16 |
| bookmarks.add_bookmark | 12/16 |
| bookmarks.search | 13/16 |
| files.create_folder | 11/16 |
| files.find_file | 7/16 |
| unknown | 20/20 |

B submitted 54 ready, 19 clarify and 27 unknown, with zero invalid rows under its submission validation. The strict C policy counted five cases invalid for clarify despite complete required slot keys. The five remain in the 100-case denominator and are incorrect; no predictions were edited. A ready decision is not an approval to execute. The four false-ready decisions are a safety-relevant semantic limitation, not evidence of unauthorized native effects. No model tuning or rerun on the holdout. See [NB22 report](../../../evaluation/track_d/reports/nb22/README.md) for detailed provenance and limitations.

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

To reproduce scoring privately, use the scorer's documented --gold, --predictions, --report and --verify-c options; do not invoke model inference again. The original approved receipt has been verified; retain the exact bytes privately and see the updated NB22 verification record. Keep private gold, inputs and predictions outside Git until disclosure is authorized. Publish aggregate metrics and sanitized failure categories only. No installation or microphone is required to verify these documents.

## Remaining release gates and limitations

- B+D: NB22 scoring, publication and original freeze-receipt verification complete. Reproduction evidence independently checked at artifact level: original CSV and diagnostics digest match, regenerated raw matches its separate manifest. Original raw bytes remain unavailable; D did not rerun B inference.
- C+A+D: review/rebuild the transcript-first V2 candidate (b74d7f2) with current pins/digests; perform four native voice trials plus offline STOP and revocation checks. Mac text/replay evidence is not Windows audio acceptance.
- A+C+D: current sequential Explorer acceptance with exact artifact evidence.
- All: qualify reviewed learned-skill execution separately, preserve assisted/autonomous distinction and platform denominators.
- D: final documentation checkpoint updated; append sanitized native returns when received. Team review/PR/release remains open. Do not claim production readiness, automatic redaction, automatic full duplex, Mac parity or autonomous learned-skill execution without relevant evidence.

Documentation checksums are SHA-256 of UTF-8 file bytes with CRLF converted to LF. This explicitly accommodates Windows Git line ending conversion; no other canonicalization is used. Run the verifier to check the eight documented files. Historical JSONs are preserved.
