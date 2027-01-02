# Track D — Independent multilingual text holdout

Status: authored and audited private holdout; team model/configuration freeze and real inference pending.
No dataset rows, answers, or model results are contained in this directory.

## Scope and custody

100 independent synthetic workplace-style text commands, with 16 for each of the five C catalog skills and 20 out-of-catalog tasks. Language totals are ar-SA 40, ar 20, en 20, mul 20. There are 60 resolved known requests, 20 known requests missing a required value, and 20 unknown tasks. This evaluates semantic intent, slots, and safe abstention; **not** speech transcription, GUI execution, privacy, or the native STOP mechanism.

The exact private CSV (including its UTF-8 BOM) is committed by SHA-256 in `manifest.json`. Keep it outside the Git repository. Do not edit or re-save it after commitment; a change requires a new manifest and renewed review before inference. The B and C revisions in the manifest identify the audited sources, not the final system freeze. The audit covered available artifacts, not undisclosed private logs or pretraining.

The semantic CSV has seven columns: `case_id,text,language,intent_type,expected_skill,expected_parameters_json,expected_decision`. The annotated skill on incomplete known rows is a dataset grouping label, **not** a target for the model to guess. For every clarify row C expects `status=clarify, update_type=null, skill_id=null, parameters={}`. Resolved rows have `update_type=new` and exact string slots copied from the input. This mapping follows the C catalog evaluator; downstream policy and execution remain separate.

Before sharing blind inputs, obtain B/C/D freeze evidence: revisions, model IDs/revisions, prompt hash, catalog/library hash, retrieval configuration hash (or explicit N/A), inference settings, and owner confirmation. B owns its alias mapping and catalog promotion; don't invent aliases or infer support from the catalog. A pure B retrieval-only run must be reported separately, not scored as a full four-field output. No scores are claimed without actual predictions.

## Prediction protocol (public, no holdout answers)

UTF-8 JSON Lines, one object per case:
```json
{"case_id":"example-id","status":"resolved","update_type":"new","skill_id":"example.skill","parameters":{"example_slot":"example value"}}
```
Illustration only; the placeholder skill is not a real skill and must never be passed as a production ID.
A clarification object has status clarify, null update_type/skill_id, and an empty parameters object. Use the C canonical IDs; B outputs require an owner-confirmed mapping. Preserve each real prediction unchanged, record failures instead of regenerating selectively, freeze/hash predictions before scoring, and never supply gold to the model. A bad identifiable row is scored as invalid, a missing ID as incorrect; unidentifiable or duplicate/unknown IDs block the submission to prevent ambiguity.

## Metrics

- Decision accuracy: correct status / all 100.
- Strict semantic accuracy: exact match of all four C output fields / all 100.
- Skill recognition: correct resolved status and canonical skill / 60 resolved gold cases.
- Exact parameter grounding: correct resolved status, correct skill and exact parameter dictionary / 60 resolved gold cases.
- Unknown correct abstention: full clarify output / 20 outside-catalog cases.
- Known incomplete correct clarification: full clarify output / 20 incomplete known cases.
- Format-valid rate and per-language/per-skill breakdowns. Null accuracy means no relevant rows, not zero.
No predicted/raw gold text is copied into the public report; failing IDs are included. Do not publish private evaluation artifacts before the freeze and prediction submission.

## Run (from this directory)

```powershell
python -m unittest -v test_score_holdout
```

After team freeze, the data custodian can create an input-only CSV using the private original:
```powershell
python score_holdout.py --gold "C:\\path\\private.csv" --blind-output "C:\\path\\blind_inputs.csv"
```

After actual submissions:
```powershell
python score_holdout.py --gold "C:\\path\\private.csv" --predictions "C:\\path\\predictions.jsonl" --report "C:\\path\\evaluation_report.json"
```
The scorer checks the committed gold hash. All data/output paths above are illustrative; keep the gold and input/prediction files outside Git until disclosure is agreed. This directory has no dependency on B/C runtime models and makes no requests to external services.
