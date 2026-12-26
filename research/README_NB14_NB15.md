# Track B — NB14 / NB15 research checkpoint (2026-12-26)

## Included packages
- Contract v0.3 handoff and evaluation-readiness checkpoint (historical; not the final freeze).
- Four research-04.1 skill candidates and their evidence/raw predictions.
- Track A recording evidence index and timing manifests for the five canonical skills.

## Canonical inventory
| Skill ID | Required string parameters | Status |
| --- | --- | --- |
| bookmarks.create_folder | folder_name | Existing reviewed research skill; C reports v0.3 contract validation and Windows execution |
| bookmarks.add_bookmark | bookmark_name, url | Candidate; C reports programmatic support |
| bookmarks.search | query | Candidate; C reports programmatic support |
| files.create_folder | folder_name | Candidate; pending_adapter; folder_lab |
| files.find_file | filename | Candidate; pending_adapter; search_lab |

The four new candidates are not approved for execution. Evidence comes from agent demonstrations, not human recordings. Historical session IDs are unavailable; do not invent them. Reviewers must confirm UI roles and file adapter scope. Keep the research Sheets skills separate from the v0.3 integration contract.

## Reported NB14 experimental results
- Four recordings, 16 sampled frames each, 64 source frames; source frame hashes verified.
- Models evaluated: Qwen3-VL-4B, InternVL3.5-4B and GUI-Owl. Preprocessing varied across models, so this is an exploratory comparison.
- Qwen and GUI-Owl identified bookmark tasks and folder creation, but misidentified or misgrounded file search. InternVL also misidentified the file tasks.
- High-resolution few-shot GUI-Owl recovered the file-search intent but misspelled the filename; OCR grounding recovered the exact filename, skyglide-test-notes.txt. Free-text output still required structured review.
- Track A timing manifests for five recordings verified. Four new recordings had 64 linked sampled frames. The canonical registry reported five integrity passes.

## Reported NB15 development recognition
| Version | End-to-end exact match |
| --- | --- |
| V1 | 7/10 (70%) |
| V2 | 7/10 (70%) |
| V3 | 8/10 (80%) |
| V4 | 9/10 (90%) |

These are repeated development cases, NOT independent evaluation results. The latest run's console header still said V3. One ambiguous folder command was incorrectly marked ready. Clarification behavior must be agreed with Tracks C/D before the final freeze. 'ready' denotes recognition/grounding, not permission to execute.

## Pending
- Export latest live Colab notebook and actual NB14/NB15 runtime artifacts (including skill memory V3, canonical registry, and prediction/config files); this checkpoint includes the downloaded candidate bundles and a summary of the reported runs, not those missing runtime files.
- Freeze exact model revision, prompt, skill library and retrieval/recognition configuration before receiving D's 100 independent inputs.
- Evaluate recognition, parameter grounding and decision separately from execution. Files remain pending_adapter.
- No independent dataset labels, credentials, model weights or raw videos are included.

Source notebook: https://colab.research.google.com/drive/193l_h6VJfZqmNF4uBSt1F3X4nh7Nji3R
Track A evidence index: https://github.com/SkyGlide-Team/SkyGlide/blob/track-a/localdive-integration/docs/track_a_evidence/recording_index.json
