# SkyGlide — Final acceptance (A/C/D), 27 December 2026
## Scope and decision
Last owner-verified references: D interaction 64b5fd6; V2 patch artifact b74d7f2; D contract a343d79; A24b07ba; Cee05e28 and unified MVP 4b350b6; B9c77a60. These are not necessarily the pins in the next official package. V2 is a software-reviewed candidate, NOT an official integrated release. NB22 is approved independently for text recognition and decision/parameter accuracy, not native or audio accuracy. Keep its frozen settings and private gold unchanged.
Current decision: conditional / pending the native returns. No final acceptance claim until reviewed reports arrive.

## 0 — Offline now (no Chrome, no mic, no key)
Use the included Python preflight on the exact original SkyGlide-Voice.zip and the full V2 patch (not V1 plus V2). Uses git, Node and the existing Python environment with project dependencies; no installs. It validates source hashes, original manifest, applies the patch only in temporary scratch, runs Node and real A mock/C/D integration, then 100 fresh-task manual-arm trials unless explicitly skipped. The patch intentionally changes the original kit. The modified copy is removed; cannot be used as official native kit.
PowerShell from a folder with the script:
```powershell
$py = "$HOME\Documents\Codex\2026-12-22\https-colab-research-google-com-drive\SkyGlide_Recovery_Test\.venv\Scripts\python.exe"
& $py -B -X utf8 .\run_review_preflight.py --kit "$HOME\Downloads\SkyGlide-Voice.zip" --patch "$HOME\Downloads\SkyGlide_D_Transcript_First_Voice_v2.patch" --report "$HOME\Downloads\SkyGlide_review_$((Get-Date).ToString('yyyyMMdd_HHmmss')).json"
```
If the 100 trials take time, do not start additional simultaneous runs; --skip-latency is allowed for a recheck only, recorded as NOT_RUN. Never label it a new latency measurement.
The original sender package and exact V2 patch hashes are embedded in the preflight; different versions stop. This is intentionally not a generic installer or official package checker.

The included review_preflight_result.json is a repeat run in the review environment: 7/7 stages, 100/100 fresh tasks, p50 2.624 ms, p95 6.632 ms, max 11.270 ms, zero Save. It is not a replacement for the earlier 11.344 ms p95 run or native evidence. Both timing results are software only.

## 1 — Release preflight (C → A and D)
- Record the rebuilt archive name, SHA-256 received separately from C, complete A/B/C/D references as applicable (B reviewed candidate digest separate), platform and model identifier. Use actual package manifest pins, not the branch tips.
- Verify SHA-256 against the sender and run the new package's own manifest verification and software tests as documented by C. No modification after manifest verification, no antivirus bypass, no real account/profile.
- C confirms V2 integrated rather than just stored as patch; later consent/privacy fixes retained. Use the official runner only. If no package, mark BLOCKED, not PASS.
- Keep one disposable Chrome profile for each independent scenario; follow the official runner's window scope and foreground instructions. No manual Save. Stop on unexpected effects or uncertainty. Report failures without silent retry.

## 2 — Native Windows voice (A performs; C verifies; D reviews)
Use the official VOICE.md and runner. All commands are synthetic; purpose is human spoken acceptance, not a replay or model output.
| ID | Scenario | Pass oracle | Evidence |
|---|---|---|---|
| V01 | New "سو مجلد في المفضلة اسمه مختبر أول", correction "لا سمّه مختبر نهائي" before Save; local new approval | final folder exactly once, old absent, stale approval rejected, save_starts=1 | correction.json, actual disk check and clean host closure |
| V02 | Same initial task, "خلاص وقف", explicitly review cancel | cancelled, no new folder, save_starts=0; spoken cancel not automatic trusted STOP | cancel.json, semantic_cancelled, disk check |
| V03 | STOP at pending Save using trusted local button | gate closed, no folder/save, stop checkpoint action_pending, no uncertainty | stop-before.json |
| V04 | Once verified succeeded, local STOP | gate closed; one folder/save, message "تم الحفظ قبل الإيقاف", checkpoint succeeded | stop-after.json |
| V05 | "سو مجلد اسمه دراستي" and "خله مثل أول" | clarification, no dispatch or guessing name/scope, no reuse of old approval | sanitized counts and state/revision trace |
| V06 | "لا توقف" and "سمّه وقف" while pending | no automatic cancellation/resume on negation; literal "وقف" only after new reviewed correction | sanitized trace, approval and artifact counts |
| V07 | Revoke audio consent and disconnect provider while pending (separate trials) | local STOP works without provider, local tracks terminate and gate closes; zero new Save before approval; no hidden restart | sanitized reports, track ended counts, gate/receipt |
| V08 | Unapproved window/focus loss or rejected approval | no unapproved write, no blind retry, no scope escape | refusal reason, effect count |
| V09 | Arabic UI and status: review, pending effect, approval/deny/STOP, paths/URLs LTR | labels legible, exact literal in trusted UI, no falsely reported success, document focus limitation | operator checklist, screenshots only if synthetic and authorized |
| V10 | Privacy | audio consent off by default, no screen capture in audio-only route, marker in unsupported local command does not stage/echo or appear in blocked route/logs; no raw transcript/keys in published evidence | negative test trace; actual audio sent to Google is not locally redacted |
| V11 | Timing (separate optional research condition) | distinguish actual speech onset to freeze from manual-arm metric; record sample sizes, p50,p95, failure count and false cancels; no silently substituted metric | real timestamps with monotonic clock, OS, model and method; if not done mark pending |
For V01–04 use runner's native reports, confirm same package pins and scope. Do not use software results as native. V05–10 may need official runner extension or manual supervised observation with explicit evidence: do not force unsupported scenarios. V11 full duplex/echo/overlap is a research extension; do not claim automatic duplex in manual-arm flow.

## 3 — Explorer shared Windows (A/C)
One official sequential run, all five scenarios, with current A adapter + v0.4 + C EventHost.
| ID | Scenario | Oracle |
|---|---|---|
| E01 | STOP before choose_new_folder | empty sandbox, 0 filesystem writes |
| E02 | STOP after creation before rename | partial_creation actual folder and independent disk evidence; no final rename |
| E03 | name correction | old grant invalidated, final exact name once, fresh approval before rename |
| E04 | unique file search | full file name/path and one result; no unnecessary Enter when verified after type_filename |
| E05 | ambiguous search | multiple results → clarification/hold, no invented unique match |
Expected: one shared report with passed=true, all five case results and native=true. Standalone A 7/7 and individually passing diagnostics are separate evidence. Original supplied SkyGlide-results.zip had Explorer sequential passed=false; do not overwrite that failed record.

## 4 — Research and whole-system acceptance (B/C/A/D)
R01: bind a specific human-reviewed B candidate and original demonstration digest in C; execute with A under trusted local D approval; independently verify artifact and route. Separate human and agent demonstrations, fixture and learned candidate, assisted and autonomous; never call NB20 text acceptance an execution of the compiled B candidate unless evidenced.
R02: compare method adherence under held-out layouts/routes only if demonstrated; paired two-route comparison is needed for stronger learning claims (Handbook pp. 3, 5, 41).
R03: NB22 remains 87/79/82/76 on 100 cases, false-ready 4/40; no retraining or new gold disclosure. Reproduction CSV/diagnostics match; regenerated raw differs, original raw unavailable.
R04: D documents approval, exact effect, unresolved failures, platform and pins. No production readiness or automatic full-duplex/parity claims without evidence.
The Handbook minimum is proposed scope, not an official marks rubric (p. 5); research extensions do not become passing merely because the core works.

## 5 — Evidence receipt template
For each row record: ID | PASS / FAIL / BLOCKED / NOT_RUN | tested commit pins and kit SHA | OS + provider/mock | trial count and independently measured effect | evidence filename/hash | reviewer | remaining risk.
VERIFIED_PRIOR is allowed only for already documented prior evidence, not new native acceptance. Only mark PASS after observing the pass oracle. For ambiguity/offline/revoke, keep separate reports. Failed attempts stay in the denominator, no retry until reconciled. Never publish raw audio, raw screen, personal identifiers, credentials, private gold or raw transcripts. Return aggregate reports only; no package changes after verification. Merge or release only by team decision.

Decision options:
- **GO for scoped demo**: tested official text/approval/STOP flow, one verified learned or explicitly labeled fixture skill, truthful scope; if voice fails, use successful text demo and state limitation.
- **GO for native voice**: official rebuilt package, V01–04 native reports and applicable V05–10 safe evidence, no unresolved effects. No automatic duplex claim until proven.
- **NO-GO for the affected action / HOLD**: stale approval accepted, unexpected write/secret transfer, unverified effect or missing pins. Stop and reconcile. Do not silently retry.
Review with the team; this checklist is a protocol, not a certificate of completion.
