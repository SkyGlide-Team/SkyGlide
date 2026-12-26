# Track A handoff to B, C and D

## What can be bound today

The [Chrome Bookmarks bar profile](chrome_bookmarks_capabilities.json) is the
published compiler input for `bookmarks.create_folder` in English Chrome
Bookmark Manager. It describes the same four control IDs and roles as
the fixed A runtime. The A/C Chrome correction and local STOP trials used
that fixed v0.3 path. The practice board has its own Windows UIA adapter
and scope. Its two routes are evaluation fixtures.

| Skill | Native evidence available | A executor capability |
|---|---|---|
| `bookmarks.create_folder` | A/C on Chrome. Fresh observations, stale approval rejection, exact folder and save count checked. | Current fixed profile |
| `bookmarks.add_bookmark` | Recorded UI demonstration on Chrome. | Implement and run through A before registering a new capability |
| `bookmarks.search` | Recorded search on Chrome, with the expected result visible. | Implement and verify result through A before registering a new capability |
| `files.create_folder` | Real Windows Explorer, including correction and STOP under a disposable test scope. | Local Explorer adapter. Wire integration with C/D is pending. |
| `files.find_file` | Real Windows Explorer verified exact and ambiguous results. | Local Explorer adapter with early completion after typing. Wire integration with C/D is pending. |

For Chrome use the existing v0.3 documented operation and control IDs when
adding the executor. Record fresh pre/post Observations. For add bookmark,
verify the exact title and URL under the approved parent, with one independent
new-row result. For search, verify that the expected saved URL is visible in
the current results while performing no writes. Treat multiple matching rows
as an ambiguity to resolve.

## Explorer integration for C and D

See [the native Explorer UIA inspection](EXPLORER_UIA_HANDOFF.md) for the
observed control IDs, classes, roles and mutation boundary.

Use the [Explorer capability manifest](explorer_capabilities.json) as Track A's
local mapping for v0.4. See the [native Windows acceptance report](track_a_evidence/explorer_windows.json)
for the tested operations and environment. The Chrome v0.3 route continues to
use its existing runtime and schema.

| Operation | Proposed control and role | Observation before | Evidence after |
|---|---|---|---|
| `open_new_menu` | `files_new_menu` · button | Approved Explorer window and parent directory; exact requested name checked for conflicts | Menu visible in the same window; no filesystem mutation expected |
| `choose_new_folder` | `files_new_folder` · menuitem | Current directory and exact action approval revalidated | Native create may already have produced a default-named directory; retain its identity for reconciliation |
| `fill_folder_name` | `files_folder_name` · textbox | Active rename editor scoped to the newly created item; current intent revision | Expected name verified in the editor |
| `confirm_folder_name` | `files_folder_name` · textbox with Enter | Current intended value and item identity verified | Exactly one new folder with the requested name in the approved directory; independent read of the parent verifies the result |
| `focus_search` | `search_input` · textbox | Approved Explorer window and search root | The scoped input has focus |
| `type_filename` | `search_input` · textbox | Same focus and filename slot | Query value matches the local slot |
| `submit_search` | `search_input` · textbox with Enter | Verified exact query and scope | Search settled. Correct filename and path are verified within the authorized root. Check ambiguity before reporting a match. |

**Commit boundary.** Both choosing **New → Folder** and pressing
**Ctrl+Shift+N** can create a directory before the final name is entered.
Authorize the exact action and intent revision before the first create step.
Treat rename as a second filesystem mutation. If the name changes or STOP
arrives after creation, report the observed directory and its state to C.
Keep automation from issuing a second create or silently deleting anything.
An existing same-name item is a conflict, not evidence of task success.

Open an adapter with `open_explorer(hwnd, approved_root, scope_id, skill)` from
`skyglide.windows_explorer`. The trusted host resolves the approved directory
and binds each literal using `set_intent(revision, slot_ref, value)`.
`observe()` returns the current scoped controls and evidence. For each planned
operation, call `propose(operation)` and retain the issued action identity.
Call `execute(action, approval)` for that identity. For filesystem mutations,
construct `ExplorerApproval(action, True)` only after the exact action and
revision receive authorization. Bind a higher revision immediately on
correction to invalidate pending approvals. Call `stop()` on local STOP and
settle any in-flight result before reporting the current state. Always close
the adapter when its host task ends.

For search, `search_exact_count` and `disk_exact_count` both must be one to
report `file_exact_match`. Shell reports the full filename even with hidden
extensions. Check `file_exact_match` after `type_filename` and fresh observation
before considering Enter. Treat a null count as unknown, and a count above one
as ambiguous. For folder creation, inspect `folder_state`, `artifact_present`,
`new_directory_count`, `folder_exact_count`, and `artifact_slot_ref`. After
STOP or correction, reconcile any directory whose creation or rename reached
the dispatch boundary. The v0.4 mapper can publish these facts without raw
paths, filenames or folder names.

Run the native check on an interactive Windows desktop with
`python -m examples.track_a_explorer_windows --report .venv/explorer_acceptance.json`.

## Recording references for B

[Capture and frame index](track_a_evidence/recording_index.json) maps the
previously shared clips to the actual directory IDs generated by A.
The sidecar from new recordings includes the host's session ID when provided.
The earlier recordings did not persist a session ID. They have a null value
in the index and require an agreed import rule before a strict
`Demonstration` wire message can be built.

The four recent clips were executed by an agent in real Windows apps. Share
them as agent demonstrations. Collect separate human clips where the study
requires human provenance. Keep videos and private capture data outside Git.
The manual Chrome title and URL and Explorer file names in the examples are
synthetic. Check task execution independently of skill recognition and
parameter grounding.

The Dropdown / array parameter work is a B/C extension. Keep the research
options as an ordered string array. It is outside the current A profile and
the existing v0.3 catalog.
