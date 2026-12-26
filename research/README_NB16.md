# Track B — NB16 Runtime-Aligned Skill Handoff

Date: 2026-12-26. Status: reviewed research candidates, pending team approval and shared runtime integration. This is NOT an executable v0.4 contract, validation certificate, capability grant, or final recognition freeze.

## Contents
- candidates/: five version-2 research review wrappers; each preserves its previous skill payload (including research-04.1 where applicable), previous evidence references, canonical parameters, proposed runtime conditions, and review status.
- evidence_index.json: five original A demonstration IDs, 69 previously linked evidence frames, 1,068 original frame timing records, source manifest and video hashes. Frame indices are zero-based original video indices. captured_elapsed_ms is recorder timing; video_timestamp_sec is index / fps, not wall-clock time. Legacy session IDs remain null. The four recent recordings and earlier Chrome recording are agent demonstrations, not human recordings.
- candidate_registry.json: per-skill status and source registry hash.
- validation_report.json: 111 offline assertions covering identity, frame links/timestamps, ordinal mapping, counts, source manifest hashes, canonical parameters and blocked execution.
- SHA256SUMS.txt: integrity hashes of package files (excluding itself).

## Mapping source and limits
A's documented Explorer RuntimePort at commit 423e6b9212e3a252ebce201c3e5e9fe39916454b:
https://github.com/SkyGlide-Team/SkyGlide/blob/423e6b9/docs/TRACK_A_TEAM_HANDOFF.md#explorer-integration-for-c-and-d

The prior candidate registry was reconstructed from saved inputs rather than recovered byte-for-byte from the vanished Colab runtime. Runtime alignment adds requirements derived from A's documentation, not new observed video actions. Raw prediction hashes are preserved as provenance; this pack does not claim to contain or revalidate the lost raw outputs or video bytes. No recordings, images, machine-specific local paths, or live session credentials are included.

| Skill | Native evidence | Shared execution |
|---|---|---|
| bookmarks.create_folder | A/C fixed Chrome v0.3 profile tested; B supervised visual generalization | Existing fixed profile only; NB16 does not authorize execution |
| bookmarks.add_bookmark | Agent recording and reviewed candidate | Adapter/integration pending |
| bookmarks.search | Agent recording and reviewed candidate | Adapter/integration pending |
| files.create_folder | A native Windows test passed | Shared A/C/D v0.4 integration pending |
| files.find_file | A native Windows test passed | Shared A/C/D v0.4 integration pending |

## File skill review requirements
- folder_lab resolves locally to an approved, disposable SkyGlide-Folder-Lab root. The alias is not an access grant. Verify exact name, directory type, exact parent, one new directory and one exact match via independent read. Default creation and final rename are separate mutation boundaries; fresh approvals and intent revision required. STOP/correction reconciles the already-created item, with partial_creation evidence when appropriate; never create twice or silently delete.
- search_lab resolves locally to an approved SkyGlide-Search-Lab root. Demo fixture: Notes/skyglide-test-notes.txt. Verify exact full filename (including extension), correct path within root, and both search_exact_count and disk_exact_count == 1. No opening or writing. Skip Enter once verification succeeds; ambiguities/unknown counts cannot claim success.
- C and D retain responsibility for selecting executable operation/control bindings, contract and validator, approval interpretation, and shared runner. B awaits A/C/D Windows integration and team approval before changing any execution flags.
- Recognition/parameter grounding is separate. No independent evaluation input or labels used; NB15 V4 9/10 remains development-only. Final freeze is a separate gate.

## Requested review
A: Confirm approved scope resolution and actual Explorer evidence fields/settlement semantics against these requirements.
C: Review proposed bindings and compile only under the agreed contract after capability and approval validation. Keep all new candidates disabled until appropriate gates pass.
D: Keep recognition evaluation separate. Confirm wire contract / decision policy and use the 179 development exclusion hashes from NB15 prefreeze before blind inputs are released.
