# A/C EventHost acceptance — supervised Chrome sandbox

This is the earlier isolated fixture procedure. For the qualified demo use the [package guide](../track_c_review/REHEARSAL.md). Same reviewed v0.3 folder fixture, same five started actions and independent artifact-count oracle; no D, Gemini, learned-video skill or GPU needed. Includes the actual EventHost worker and opt-in DecisionRouter (instant/symbolic; no neural chooser). No A code or schema changes.

## Windows run (Track A)

From the existing A checkout and venv, fetch C into a separate worktree (or use your existing separate C checkout, updated to the indicated commit):

```powershell
git fetch origin track-c/event-driven-brain
git worktree add --detach ../SkyGlide-C-Event origin/track-c/event-driven-brain
.\.venv\Scripts\python.exe -X utf8 ..\SkyGlide-C-Event\integration\ac_event_host\run_event_host_acceptance.py --a-root . --c-root ..\SkyGlide-C-Event --mock --report ac_event_mock.json
```

Only if mock passes: use **English Chrome Bookmark Manager** (`chrome://bookmarks`), select **Bookmarks bar**, and use a disposable test profile with no personal/company bookmarks.

```powershell
.\.venv\Scripts\python.exe -X utf8 ..\SkyGlide-C-Event\integration\ac_event_host\run_event_host_acceptance.py --a-root . --c-root ..\SkyGlide-C-Event --windows-sandbox --report ac_event_windows.json
```

Use the same A runtime environment as the prior baseline. If dependencies are missing, install C's `pydantic>=2,<3` and `jsonschema>=4,<5` in that venv, and A's normal requirements.

1. TEST authorizes the isolated run; return to the approved Chrome window promptly.
2. HOLD prepares but **does not submit** the first approval. Unlike the manual-tick baseline, an approved EventHost action can start immediately, so submitting the old approval before correction would be unsafe. Return to Chrome before the corrected intent is sent; the host rejects the old decision and stale proposal.
3. SAVE explicitly approves only the corrected synthetic folder. Return to Chrome before the approval is submitted. Keep it foreground until completion.
4. Confirm the report: `passed=true`, old folder count 0, corrected count 1, exactly one started Save, final task status completed, clean EventHost close, no unreconciled effect. Inspect the Chrome sandbox bookmark data independently as before.

The runner uses a unique suffix on both Arabic names. It keeps the runtime binding behind a local capture barrier until A has the accepted revision and slot. EventHost alone ticks/refreshes/settles. A stale-proposal negative assertion uses the existing gate with a callback that must never be invoked; no physical action is sent. All start records must come from the EventHost worker. Router trace is evidence of routing, not evidence every branch was used.

If a dialog closes, the proposal expires, or the scoped window loses focus, stop and report; do not weaken expiry, focus guard or retry Save. Native Windows EventHost thread/COM compatibility still requires A's live run. The `host_history` includes cleanup STOP events after the recorded final task status; these are not the separate D STOP acceptance scenarios.

Send both JSON reports, A/C commit hashes, and independently checked exact counts. If failure, send the error and status without raw desktop data. Next: separate local D STOP before save and STOP after verified commit cases, then video-derived skill acceptance.

## Local validation
The C workspace ran 149 existing C software tests and ten repeated runs of this runner using the actual A MockBookmarks/FolderRuntime/RuntimePort source from A commit 60624726314d6cfb0ffa71c97f42488688f13514. All ten passed with 60 symbolic router traces total. No native Windows run was performed here. Sample JSON is from one local mock run. Prior Windows results are summarized separately, not attributed to EventHost.

## Local STOP acceptance — A/C first, D UI next

The previous `correction` scenario is still the default. A reported both native Windows and mock passes for A `6062472` + C `bfd53d9`; see `native_event_host_summary.json` (summary of supplied reports, not a new local Windows run).

With the updated C worktree, run these separately on A's existing Windows checkout and venv:

```powershell
$runner = "../SkyGlide-C-Event/integration/ac_event_host/run_event_host_acceptance.py"
.\.venv\Scripts\python.exe -X utf8 $runner --a-root . --c-root ../SkyGlide-C-Event --mock --scenario stop-before-save --report stop_before_mock.json
.\.venv\Scripts\python.exe -X utf8 $runner --a-root . --c-root ../SkyGlide-C-Event --mock --scenario stop-after-save --report stop_after_mock.json
.\.venv\Scripts\python.exe -X utf8 $runner --a-root . --c-root ../SkyGlide-C-Event --windows-sandbox --scenario stop-before-save --report stop_before_windows.json
.\.venv\Scripts\python.exe -X utf8 $runner --a-root . --c-root ../SkyGlide-C-Event --windows-sandbox --scenario stop-after-save --report stop_after_windows.json
```

Use a new isolated test window/profile or reset the test view between scenarios (before-save STOP deliberately leaves the uncommitted dialog unchanged, not dismissed by an unauthorized action). Both use the same correction path. In stop-before-save, type STOP at the pending final approval (no SAVE); in stop-after-save, explicitly type SAVE, wait for the verified result, then type STOP. Return to the approved Chrome window when prompted.

| Scenario | Save starts | Original count | Corrected count | Evidence |
|---|---:|---:|---:|---|
| STOP before approval/Save | 0 | 0 | 0 | Stop receipt, cancelled status, stale approval/action rejected |
| STOP after verified Save | 1 | 0 | 1 | Completed before STOP, same artifact after STOP, consumed approval/action rejected |

Both must report `host_closed_cleanly=true`, `unreconciled=false`. Verify bookmark counts independently using the unique synthetic names. The terminal STOP is an acceptance-only stand-in, not D's actual button.

### D integration boundary

Connect the authenticated local STOP control directly to the existing task's `EventHost.stop()` (no LLM, no new IntentUpdate, no external process kill). Use the very same host instance used by A/C. On long synchronous native calls, do not freeze the UI thread; dispatch the trusted callback via the application's control worker, **not** the planner queue. Keep the host alive for result reconciliation. Never automatically retry Save.

- `receipt.gate_closed`: new proposals blocked; invalidate pending approval UI.
- `receipt.requires_reconciliation`: an already started action still needs real result; show **Stopping / reconciling**, not "rolled back".
- If the effect was already verified, retain the confirmed result independently of execution gate state. Current C wire may read `cancelled` after STOP even when prior task state was `completed`; do not tell the user that the saved folder was removed. UI can show "تم الحفظ قبل الإيقاف".
- D's local button must actually invoke the host callback in the shared process or authenticated local control path. Do not represent the CLI test as D integration. Test in-flight STOP separately from these before/after-settled scenarios; existing C software interruption tests do not establish physical Windows timing.

No changes to v0.3 or A/D source. Send A/C/D commit hashes, four reports and independent artifact counts, then repeat the two native scenarios with D's actual local button. Do not send raw enterprise bookmarks.

Local validation of this update: default correction still passed; five repeats of each STOP scenario (10/10), all 149 C tests passed. Sample STOP reports are generated with the actual A software mock at 6062472, not native or D UI evidence. No native STOP run was performed by C.

## macOS native A/C acceptance (new runner mode)

Track A now provides a native AX backend; this mode uses exactly that backend and the same C
EventHost, RuntimeDriver, and v0.3 contract as the Windows acceptance. There is no
second planner, new Mac executor, or change to A/B/D. First run the correction scenario.
This is native execution with a reviewed fixture, **not** video-learning or live voice acceptance.

From a separate checkout of the latest A branch (not main), with Chrome installed in
`/Applications` and Python 3.11+:

```sh
git fetch origin track-a/localdive-integration track-c/event-driven-brain
git worktree add --detach ../SkyGlide-C-Event origin/track-c/event-driven-brain
python3 -m venv .venv
.venv/bin/python -m pip install -e ./vendor/localdive
.venv/bin/python -m pip install -r requirements.txt 'pydantic>=2,<3' 'jsonschema>=4,<5'
.venv/bin/python ../SkyGlide-C-Event/integration/ac_event_host/run_event_host_acceptance.py --a-root . --c-root ../SkyGlide-C-Event --macos-sandbox --report ac_event_macos.json --focus-wait 8
```

If a C worktree already exists, use it instead of creating another; ensure it is current.
Grant Accessibility to the terminal/Python host under System Settings > Privacy & Security >
Accessibility; this path reads AX, not the screen recorder. Make sure Chrome's interface is
English. Screen Recording permission is only needed for A's separate video recording path
(or if macOS shows a permission prompt for the selected window's metadata).
The runner launches a new Chrome process with a unique temporary profile and checks foreground PID
and window ID before actions; A independently scopes its AX execution. It will refuse to use the
existing personal Chrome. No web navigation other than local Bookmark Manager is intended; this is
not an enforced network sandbox. Keep company accounts/data out of the isolated profile.

Type TEST, select Bookmarks bar in the **new** Chrome window, then follow the HOLD and SAVE
instructions above. The runner waits for independent persisted evidence in the new profile's
`Default/Bookmarks` file. It counts exact direct-child folders only, not URLs or nested folders.
Expect one corrected folder, zero original, one Save. A missing or malformed file is not a pass.
The temporary profile is retained so the operator can independently inspect it; close its window
manually on completion. Do not retry a failed or uncertain Save. For the STOP-before/after cases,
repeat in separate fresh profiles using `--scenario stop-before-save` or
`--scenario stop-after-save` and distinct report paths. If a blank profile does not write a
Bookmarks file, the before-Save file oracle remains inconclusive and the run fails closed; use
the native counts and report the missing evidence rather than claim a pass.

Send the JSON report, A/C revisions (`git rev-parse HEAD` in each worktree), and any errors.
The Mac-native path must be verified on actual macOS. Linux software tests only establish
the file-oracle behavior and unchanged mock acceptance, not AX compatibility or GUI success.
