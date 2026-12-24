# Research implementation | NB04–NB06

This directory contains the privacy-cleaned notebook, original pinned NB04 code-only archives and their readable source, plus the NB05 semantic runtime cell as a Python source reference. NB05/NB06 benchmark and discovery cells are in the notebook; they require the notebook state and top-level async execution. See RESEARCH_V06.md and results/benchmark_v06.json in the parent research directory for historical results and limitations.

## Reproduce
1. Open `SkyGlide_NB04_NB06_clean.ipynb` in Colab, select a GPU, and install the pinned notebook dependencies. Run the setup cells with the original approved `demo04_reviewed_frames.zip` (12 reviewed frames, SHA-256 checked). Upload the two unchanged code-only ZIPs separately when prompted. No raw recordings are included.
2. Execute the constrained discovery and synthetic holdout cells. The browser dependency retry is historical; run it only if needed. The historical freeze is recorded in the notebook. Model inference is remote, not local privacy.
3. Execute NB05 on the frozen candidate. The readable `nb05_semantic_runtime.py` is the extracted notebook cell (not an independent entry point). Test files are included for source-level inspection.
4. For NB06, privately provide `/content/reviewed_nb06_frames.json` (two lists of two approved base64-encoded JPEGs) and `/content/reviewed_nb06_retry_frames.json` (two lists of richer ordered reviewed frames). Optional `/content/reviewed_nb06_evidence.json` is a list of six reviewed outcome images. Do not commit these inputs. The recorded Computer Use observations are historical, not automated real-UI execution; a rerun must use independently collected outcomes, not treat the historical report as a fresh test.

The sanitized notebook omits all historical code outputs, embedded image bytes, private test links, account labels, and the superseded exploratory appendix; preserves completed NB04–NB06 source and Markdown. A browser dependency installation step and separate code archive upload prompt were adjusted for usability. Original artifacts remain in Drive. No new GPU run is claimed.
