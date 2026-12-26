# NB20 Track A native Chrome rename evidence

B's research candidate is `bookmarks.rename_folder` at `b410e0e`.
This check used English Chrome Bookmark Manager on Windows with synthetic
data in a disposable profile. The test operator drove the UI. The local
Chrome Bookmarks store provided independent before and after evidence.

| Step | Observed Windows UI Automation target |
|---|---|
| Locate old folder | Exact folder row in the approved parent. Test row was a DataItem. |
| Open row menu | Button named More actions for NB20 Research Draft, ID `menuButton`, scoped to that row. |
| Select Rename | MenuItem named Rename in the open row menu. |
| Replace name | Edit named Name, ID `input`, inside the Rename folder dialog with ID `dialog`. Check the prefilled old name. |
| Commit | Button named Save, ID `saveButton`, scoped to that dialog. |
| Cancel | Button named Cancel in the same dialog. |

The fixture had two ordered children, the folder NB20 Nested Evidence and
the bookmark NB20 Local Reference. The bookmark used a synthetic example.com
URL. The test compared Chrome's persisted source folder GUID and numeric ID,
the parent GUID, sibling identity order, and the entire ordered child
records including the bookmark URL and nested folder.

| Check | Old-name count | New-name count | Result |
|---|---:|---:|---|
| Before | 1 | 0 | One scoped source |
| Typed new name and pressed Cancel | 1 | 0 | Identity, scope and contents unchanged |
| Renamed NB20 Research Draft to NB20 Research Archive and pressed Save | 0 | 1 | Same folder GUID and ID, parent, sibling order, and both ordered child records |
| Typed the existing sibling name New Human Demo and cancelled | 0 | 1 | Save was exposed as enabled. It was left unpressed. The renamed folder and its children still matched the previous read. |

The native dialog exposes Save even for a known sibling name. An executable
adapter should resolve the approved parent, require one exact source,
check for a conflicting destination immediately before commit, and require
the current intent's approval for the exact rename. A fresh post-commit
read must verify identity, parent, contents and counts. Do not rely on the
positional row ID or the new label alone. Report uncertain commits for
reconciliation.

## Windows Adapter

The local host uses `open_bookmarks(hwnd).rename_folder(bookmarks_file,
old_name, new_name, approve=callback, cancelled=is_cancelled)`. The host
binds the approved HWND to its actual Chrome profile's absolute Bookmarks
path and keeps the window exclusively reserved and in the foreground.
The profile path and approval channel come from the trusted local host.

The callback receives an immutable request with a fresh action ID, the
window and local parent and folder GUIDs, and both exact names. Return
`True` only for an approved request whose intent is still current.
`cancelled` closes the gate on STOP or intent replacement. Immediately
before invoking Save, the adapter rechecks the source, destination,
window and the live rename field value. After Save it verifies the same
GUID, numeric ID and ordered child records in the same parent,
zero old-name matches and one new-name match.

If approval is denied the dialog remains available to dismiss with
Cancel. If the adapter cannot verify the outcome after invoking Save,
inspect the store before issuing a new request. The local API is an
opt-in Windows capability. The shared C/D wire route and frozen NB18
library require separate integration and review before registering it.

### Native adapter run

| Case | Result on the same Windows lab |
|---|---|
| Rename `NB20 Research Archive` to `New Human Demo` | Refused with `duplicate_name` before the approval callback or any UI action |
| Rename `NB20 Research Archive` to `أرشيف NB20 الآلي` | The adapter drove every UI step and saved with an automated, exact-action test approval |
| Rename `أرشيف NB20 الآلي` to `NB20 Denied Rename` | The callback refused. The complete persisted Bookmarks bar was unchanged, then the test operator closed the dialog |

A separate filesystem read matched the original parent GUID, folder GUID
and numeric ID, sibling identity order and both ordered child records.
The old and denied names were absent and the Arabic name appeared once.
