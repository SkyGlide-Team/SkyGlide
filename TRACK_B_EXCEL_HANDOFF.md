# SkyGlide | Track B research handoff
## Status after the real Excel pilot

| Requirement | Current evidence | Open work |
|---|---|---|
| Real demonstrations | One actual human Excel recording, fictional data, 16 reviewed silent frames | More independent recordings across applications |
| Novel skill learning | Blind skill label detected outside original bookmark catalog; guided fields manually normalized | Autonomous extraction and acceptance of unseen operations |
| Dynamic skill extraction | Guided audit recovered selected range, comparison, value, style and highlighted rows | Complete blind steps, preconditions and effects with evidence; general automatic compiler |
| Skill generalization | Four offline workbook cases, including changed sheet layout, target column, number of rows and numeric threshold; primary result visually checked in Excel | Independent end-to-end replay on changed desktop/UI and initial states |
| Semantic grounding | Exact header resolution and range derivation in bounded workbook adapter | Live accessibility/visual grounding and dynamic UI state |
| Persistent skill memory | New candidates dynamically inserted and recovered after SQLite reopen; lookup-only | Review promotion and production integration |
| Arabic retrieval | Seven small authored positive/negative lexical tests, including Arabic, Saudi and mixed wording; ambiguous query abstains | Frozen multilingual independent benchmark; semantic retrieval and slot extraction |
| Independent evaluation | Separate workbook fixture plus strict boundary checks; 4 positive, 11 negative cases | Independent human recording split and frozen evaluation protocol |
| Integration | Candidate contract research-03.1 and explicit verification requirements | Track C v0.3 is bookmarks-only. Agree on Excel schema extension and runtime before promotion |

## Reproduce
Unzip the handoff bundle into a clean local directory. Install openpyxl in a Python environment. Run the notebook with the supplied fictional holdout and JSON file. Run candidate_memory.py for the local memory smoke test. No GPU or network is required for these checks once dependencies are installed.

The original 500 threshold and B3:B11 selection remain provenance; 750 and all numeric data rows are explicit test settings. The reported visual check confirms the generated file opens in desktop Excel, not autonomous UI replay. Neither the guided pass nor these authored tests establish independent generalization. No live-executable skill is exported.

## Privacy
Only fictional workbooks, code, typed metadata and evaluation evidence are included. No recordings, audio, frame archives, account information, model tokens, or SQLite database. The candidate memory is local, uses temporarily stored generic descriptors only, and never grants execution rights. Do not put user text or sensitive terms in descriptors. Raw demo media must not be committed.
