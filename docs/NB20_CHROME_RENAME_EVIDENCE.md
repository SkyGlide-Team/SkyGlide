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

Adapter implementation, application-level approval enforcement, hard
collision rejection, and autonomous execution are pending. The Cancel
observation covers the native pre-save boundary.
