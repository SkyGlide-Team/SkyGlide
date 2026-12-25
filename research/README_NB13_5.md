# Track B research checkpoint — NB13.5

Snapshot of the continuation notebook through the saved MT03 and MT04 results (25 December 2026). This is a research checkpoint, not a final production release.

## Files

- `SkyGlide_NB04_NB13_5_checkpoint.ipynb`: 146 saved cells, source and textual outputs; images, rich display data, widget metadata, private document links and identifiers removed. Replace test document placeholders with your own authorized test documents before rerunning.
- `skills_nb13_draft.json`: three exact frozen skill payloads with their original SHA-256 digests and review states; all marked as not approved for autonomous execution. This is a research catalog, not a validated Track C/D production contract.
- `evaluation_nb13_5.json`: checkpoint metrics and exact MT03/MT04 report objects.
- `SkyGlide_NB07_NB13_5_artifacts.zip`: NB07 replayable synthetic benchmark/code, restored SQLite skill memory, frozen retrieval configuration, detailed NB11.4/NB12 result files, text model predictions, and saved Chrome evaluation records. NB12 artifacts were recovered from the notebook's embedded recovery bundle without model inference; the three original payload digests and frozen configuration hash were verified.

## Results and limitations

| Stage | Observed result | Scope |
| --- | --- | --- |
| NB07 | 8/8 positive goals; 12/12 negative cases; 20/20 verification agreement | Authored synthetic development cases |
| NB09 | 7/7 boundary checks; 8/8 real Sheets cells | Human-reviewed semantic repair; API parameter transfer |
| NB10 | 5/5 verified cells | Novel dropdown candidate; real Sheets API execution with supervision |
| NB11.4 | Qwen 7/12; GUI-Owl 9/12; MAI-UI 9/12 | Small authored state-text action benchmark, not live end-to-end comparison |
| NB12 | 3 stored skills; V3 retrieval 24/24 with 0 false positives | Development regression set; not independent blind evaluation |
| NB13 MT03 | Nested folder created under the correct parent; 60% baseline action accuracy | Human-assisted visual method transfer; recovery and separate verification |
| NB13 MT04 | STOP_ALREADY_EXISTS; one matching folder; no execution required | One supervised real-app duplicate-prevention case |

## Next steps

- Freeze and independently evaluate new real-app recordings, including unseen interfaces and negative cases.
- Improve autonomous grounding, termination and bounded recovery; record interventions and end-to-end success separately.
- Finalize Track C/D schema compatibility, team review and integration tests before enabling execution.

No model weights, raw recordings, screenshot files, personal documents, or authentication secrets are included. Colab is a remote runtime, not fully local processing. The notebook relies on separately managed reviewed input frames and private evaluation resources; this checkpoint is not a standalone GPU rerun package.
