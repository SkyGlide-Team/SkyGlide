# Windows File Explorer UIA handoff for A, C and D

Observed in a disposable File Explorer window on Windows build `26300.10251`
with an Arabic UI. The [machine-readable observation](explorer_uia_observed.json)
records the actual UIA properties and patterns. The logical Control IDs below
are proposed wire names for coordination. Windows supplies the separate
`AutomationId` values. Verify matching on other supported builds and locales.

| Proposed Control ID | Observed identity | Role and operation |
|---|---|---|
| `files_new_menu` | `AutomationId` empty. Arabic name `جديد`, class `AppBarButton`, parent ID `FileExplorerCommandBar`. | `button` (50000). `Invoke` and `ExpandCollapse` advertised. Opening the menu reveals its entries. |
| `files_new_folder` | `AutomationId` empty. Arabic name `مجلد`, class `MenuFlyoutItem`, parent class `MenuFlyout`. | `menuitem` (50011), `Invoke` advertised. Invoking this command is the first filesystem mutation. |
| `files_folder_name` | `AutomationId` empty. Class `UIRenameTextElement`, parent class `UIItemsView`, focused during rename. Its name reflects the edited item. | `textbox` (50004), `Value` and `Text` advertised. This run used text entry and Enter. Verify native `ValuePattern` writing separately. |
| `search_input` | `AutomationId=TextBox`, class `TextBox`, parent `FileExplorerSearchBox`. The address bar also uses `TextBox` but its parent is `PART_AutoSuggestBox`. | `textbox` (50004). LocalDive's `ValuePattern.SetValue` wrote the exact test query and read it back. |

## Creation boundary and evidence

1. Read the approved Explorer HWND, PID and parent directory. Check for the
   requested name independently in that parent before creating. The New menu
   can be opened for inspection before approval.
2. Authorize the exact current intent and action before choosing **Folder**.
   The disposable directory listing already contained **مجلد جديد** while the
   rename editor was open. Treat Ctrl+Shift+N as a mutation at key dispatch too.
3. After entering the name and pressing Enter, the UI showed the intended
   folder as `UIItem`, role `listitem` (50007) under `UIItemsView`. An
   independent listing confirmed exactly one folder with the requested name
   and no leftover default-named folder in this run. The row's observed ID
   `1` is positional and must be resolved afresh.
4. If STOP or a changed intent arrives after the first mutation, report the
   artifact that actually exists, with whether rename finished. Gate the next
   mutation and reconcile first.

Proposed sequence for C/D: `open_new_menu`, `choose_new_folder`,
`fill_folder_name`, `confirm_folder_name`. Map the first mutation to the
approval boundary. Bind `folder_name` through a task-local slot and keep the
approved directory in the trusted host scope.

## File search and evidence

- Bind `search_input` only when its parent ID is `FileExplorerSearchBox`.
  The Explorer adapter checks that parent during observation and native dispatch.
- `SetValue` alone triggered search results on this build while the input
  retained focus. The adapter checks the query, Shell search view, result paths
  and independent file count. A verified result can settle the skill after
  `type_filename`.
- Each visible row was a `UIItem` `listitem` under `UIItemsView`. Observed
  child properties include `System.ItemNameDisplay` and
  `System.ItemFolderPathDisplay`, exposed as `UISmartProperty` with Value.
  The displayed filename omitted `.txt` in the tested view. Verify one
  visible match using the actual filename and resolved parent, and confirm
  that the file exists inside the approved root. The independent read
  returned one exact match in the disposable search root.

See the [local capability manifest](explorer_capabilities.json) and the
[Track A handoff](TRACK_A_TEAM_HANDOFF.md#explorer-integration-for-c-and-d)
for the adapter entry point, acceptance results and v0.4 mapping.
