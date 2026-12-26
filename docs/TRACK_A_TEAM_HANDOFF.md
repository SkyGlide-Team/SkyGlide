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
| `files.create_folder` | Real Windows Explorer, including correction and STOP under a disposable test scope. | Native adapter and v0.4 RuntimePort. Executable contract and C session integration pending. |
| `files.find_file` | Real Windows Explorer verified exact and ambiguous results. | Native adapter and v0.4 RuntimePort with early completion after typing. Executable contract and C session integration pending. |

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

The trusted host opens `open_explorer(hwnd, approved_root, scope_id, skill,
session_id=session_id)` and wraps it with
`ExplorerRuntimePort(adapter, task_id, window_id, scope_ref,
contract=executable_contract, check_approval=local_approval_check)`.
Use the same wire session, task and window IDs as C. The host resolves the
approved directory and records an opaque scope reference. A scope alias alone
provides no access. `check_approval(action, approval)` checks that the exact
approval message came from the trusted local approval channel.

Bind the local literal through
`set_intent(intent_revision, plan_revision, slot_ref, value)`.
Allocate a new slot for a changed value and bind the new revision immediately
on correction. C uses `capture()`, `authorize_and_start()` and `poll_result()`
with the existing RuntimeDriver interface. For local STOP, call `stop()` on
this port alongside C's STOP handling. The driver can request cancellation
for an exact in-flight action through `request_cancel(identity)`. Consume
its settlement before reporting the final state, then close the port when
the task ends.

For the proposed v0.4 shape, the port honors D's provisional approval for
`fill_folder_name` and also requires approval if C proposes `submit_search`.
`partial_creation` carries the same `explorer_evidence` reference in the
result and fresh observation. An independently verified search can settle
an optional Enter proposal without dispatching a key.

Track D's draft at `a6d79a3` blocks executable Explorer messages. The port
uses the configured contract's `validate` method and respects that gate.
The shape checks used in simulation grant no native authority. The separate
supervised validator at `6146725` pins Explorer sources from A at `423e6b9`.
After an Explorer source change D must review the new hash and regenerate
the supervised schema, then C must rebuild the pinned Windows kit. Keep
diagnostic runs separate from official kit acceptance.

For search, `search_exact_count` and `disk_exact_count` both must be one to
report `file_exact_match`. Shell reports the full filename even with hidden
extensions. After `type_filename`, A waits within the existing settlement
timeout for Explorer to switch from the query field to its result list.
The wait only reads state. A matching query alone proves text entry.
Check `file_exact_match` after `type_filename` and fresh observation
before considering Enter. Treat a null count as unknown, and a count above one
as ambiguous. For folder creation, inspect `folder_state`, `artifact_present`,
`new_directory_count`, `folder_exact_count`, and `artifact_slot_ref`. After
STOP or correction, reconcile any directory whose creation or rename reached
the dispatch boundary. The port emits the proposed v0.4 evidence with opaque
references. A missing or ambiguous result produces no `document_found` fact.

Run the native check on an interactive Windows desktop with
`python -m examples.track_a_explorer_windows --report .venv/explorer_acceptance.json`.
For the cross-track simulation, point `SKYGLIDE_D_DRAFT_DIR` at the v0.4
draft directory from D and `SKYGLIDE_C_BASE` at its pinned v0.3 schema from C.
Run `python -m pytest -q tests/test_explorer_runtime_port.py`. The tests use
a simulated Explorer backend for draft shape verification and confirm that
the official draft validator keeps physical execution gated.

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
