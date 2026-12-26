# Track A evidence for Learn by Watching

## Supported end-to-end trial

Use the existing `bookmarks.create_folder` capability and Chrome Bookmark Manager in a disposable, English Chrome profile. Start on Bookmarks bar. The human uses Organize, Add new folder, the name field and Save. Keep the initial state and the resulting folder visible in the capture.

Use `Human Demo Review` for the demonstration and `Human Replay Review` for the later evaluation. Give the extractor only the video. Keep the reference skill and the replay name out of the extraction input. Retain the extracted candidate and its source recording ID through review and execution so the replay can be attributed to the video. This trial measures learning and parameter reuse for an existing skill.

Share `video.mp4`, `frames.json` and `recording_identity.json` from the same output directory. The human operator should confirm who performed the actions. The five entries in [the existing recording index](track_a_evidence/recording_index.json) all identify `computer_use_agent`. Their recorded session IDs are null.

## Chrome UI Automation evidence

Observed in Chrome Bookmark Manager on Windows with an isolated profile.

| Skill | Label | Observed UIA role | Locator notes |
|---|---|---|---|
| Add bookmark | Organize | Button | `menuButton` scoped to the main toolbar |
| Add bookmark | Add new bookmark | MenuItem | Scope to the open Organize menu |
| Add bookmark | Name | Edit | `input` scoped to the Add bookmark dialog and Name label |
| Add bookmark | URL | Edit | Also `input`. Scope to the dialog and URL label |
| Add bookmark | Save | Button | `saveButton` scoped to the dialog |
| Search | Search bookmarks | Edit | `searchInput` scoped to Bookmark Manager |
| Search | Matching bookmark row | DataItem | Observed `bookmark_0` for the single result. Match the row contents and avoid depending on the ordinal |

Added `SkyGlide QA Reference` with URL `https://example.com/skyglide-qa` through the dialog. Chrome's local Bookmarks file independently showed one exact title-and-URL match under the Bookmarks bar root and a single matching record across its roots. Searching by title returned one matching row. Resolve its URL and parent from the stored bookmark when the search accessibility tree exposes only the title. These observations support B's review of add and search. The current published executable profile for the human trial is [create folder](chrome_bookmarks_capabilities.json).

## Independent Explorer evidence

In [the native Windows report](track_a_evidence/explorer_windows.json), `corrected_folder_and_stop_after_rename` tracks the same physical artifact from creation through rename. It shows the folder in `folder_lab`, an exact-name count of one after rename, and `artifact_identity_survived_rename: true`. The [test implementation](../examples/track_a_explorer_windows.py) checks the directory identity and scoped path directly.

In `unique_search_without_submit`, Explorer and the filesystem each reported one exact full-name match within `search_lab`. The test verifies the proven path below `Notes`. The ambiguous case reported two exact matches in both reads and withheld unique proof. Neither case dispatched Enter.
