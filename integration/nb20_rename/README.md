# NB20 shared approval acceptance

Run a reviewed, supervised local test of `bookmarks.rename_folder` on Windows.
The entry point accepts an explicit task selection and a quoted Arabic text
command. It extracts the exact two names into D's `TaskSlots` and sends their
opaque references through C's `EventHost` and `RuntimeDriver`. D's existing
`LocalControl.approve` calls the authenticated local bridge. The rename
extension displays both names and binds approval to the open task, observation,
action ID, revisions and expiry. The adapter independently checks the folder
GUID, parent, destination collision and current field before Save.

The test owns one approved Chrome window and its matching disposable Chrome
profile. Keep that window in the foreground during execution. A returns
success after checking the Bookmarks store for the same artifact, the same
ordered child records, zero old-name matches and one new-name match. An
unverified save requires inspection before a new attempt.

## Integration scope

- C uses `e4023a65037933a278da777f41bf75c66db6f5be` on
  `track-c/shared-brain-next`. D uses
  `754811a08e3bc87da4914c8eba9731a689a3a3c5` on `track-d/interaction`.
- The local supervisor supplies a narrow rename session to C's existing host
  and driver. It uses D's current local approval mechanism with a rename-aware
  status view. The supervisor owns the approved HWND/profile binding.
- The existing shared v0.3 and supervised Explorer v0.4 schemas do not define
  rename. This acceptance uses the existing intent and approval envelopes at a
  scoped local boundary. Registering the skill in the production wire catalog,
  exposing its approval view in D's app, and using B's compiled research
  candidate remain subject to the C/D review. Keep the frozen NB18 set separate.
- Only the test runner synthesizes explicit operator choices. The reusable
  workflow exposes the pending approval through D and expects a trusted local
  caller to supply the authenticated choice.

## Run on a disposable profile

Use a source folder inside Bookmarks bar containing at least two ordered
children, plus an existing sibling folder for the collision test. Pick a fresh
destination name. Start with Bookmarks bar selected and no open menu or dialog.
Use the pinned C and D checkouts on the import path with A and LocalDive.

```powershell
$env:PYTHONPATH = "$PWD;$PWD/vendor/localdive/src;$cRoot;$dRoot"
& $python -m integration.nb20_rename.windows_acceptance `
  --hwnd $approvedHwnd --bookmarks $approvedProfileBookmarks `
  --old $sourceName --new $destinationName --conflict $existingSiblingName `
  --report $newReportPath --automated-test-approval
```

The runner tests duplicate refusal, denied approval, STOP before approval, old
approval rejection after correction, and a real save. It checks the persisted
identity, parent and contents separately from the runtime verification. Check
the report and the profile before rerunning after any failure. Use a fresh
destination for each successful run.

See the [native Windows acceptance report](windows_acceptance_report.json).
For the software regression checks use the same import path and run
`python -m pytest integration/nb20_rename/test_shared.py`.
