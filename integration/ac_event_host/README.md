# A/C EventHost acceptance — supervised Chrome sandbox

Use this **after** the RuntimeDriver baseline. Same reviewed v0.3 folder fixture, same five started actions and independent artifact-count oracle; no D, Gemini, learned-video skill or GPU needed. Includes the actual EventHost worker and opt-in DecisionRouter (instant/symbolic; no neural chooser). No A code or schema changes.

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
