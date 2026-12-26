# D independent text evaluation v3 — pre-freeze
This is an offline adapter to C's decision_policy.py at e4023a6, as supplied by D from Git. The original C policy is included unchanged apart from LF/trailing newline normalization. Verify the actual Git object before using it in a team freeze. No model, microphone, desktop access, private commands, per-case labels, or execution results are included in this public directory.

The separate private v3 gold preserves all 100 IDs, text, languages, grouping skills and row order from v2. 60 resolved become ready, 20 outside-catalog clarify become unknown, 20 incomplete known remain clarify; four incomplete add-bookmark cases retain confirmed literal names. The set has no standalone ambiguous-destination unknown/clarify row; evaluate that condition separately rather than claiming coverage. Gold hash changes; v2 remains historical. 179 B hashes checked under NFKC + casefold + collapsed whitespace: zero overlap. Prior lexical/manual review does not prove absence of all semantic paraphrases or hidden leakage.

Prediction CSV headers: case_id,predicted_skill,predicted_parameters_json,predicted_decision. Keep exact strings. Invalid and missing rows count as incorrect; reject duplicate or foreign IDs. Metrics use C's score exactly for all rows and each language. No actions or wire messages are produced.

PowerShell (repository root):
```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B evaluation/track_d/bc_alignment_03/test_score_v3.py
& $py -B evaluation/track_d/bc_alignment_03/score_v3.py --gold "$HOME\Downloads\Track_D_Independent_100_Private_v3.csv" --verify-c .
```

Retain gold outside Git. Only after B/C/D approve the exact model, prompts, library/retrieval settings and freeze manifest, supply blind inputs only. Retain predictions unchanged and score with --predictions and --report; the scorer itself does not certify freeze. No inference has been run.
