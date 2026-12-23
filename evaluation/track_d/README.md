# Track D — Arabic intent examples

This folder contains synthetic development inputs for the team's `intent_catalog.json` v1.0 and `IntentUpdate` v0.3. It does not contain a trained model or evidence of live desktop execution.

## Files

- `commands.json`: 100 text commands with synthetic context: 40 Modern Standard Arabic, 40 Saudi Arabic, and 20 Arabic/English mixed. All are initial (`new`) requests.
- `interaction_cases.json`: separate development examples for correction, cancellation, clarification, and literal value handling. Its format is a local test fixture, not a new team wire contract.

The reviewed answer key remains separate from this repository at `outputs/skyglide_catalog_reviewed/answers.json` in the local project workspace. Share it directly with the teammate who scores the outputs. Do not include it in model prompts or tune on it and then report scores on the same commands as blind evaluation.

## First local check

From the repository root in the VS Code integrated terminal:

```powershell
& 'C:\ProgramData\Anaconda3\python.exe' -m track_d.demo_contract
& 'C:\ProgramData\Anaconda3\python.exe' -m unittest discover -s tests/track_d -v
```

`demo_contract` uses manually supplied semantic inputs. It only exercises the D message and temporary slot references. Arabic understanding, speech, B skill learning, C runtime integration, and Windows execution each need separate checks.

## Intended flow

1. Run text inference on `instruction` and the needed `context`, without the answer key.
2. Compare `skill_id`, extracted parameter values, update type, and clarification decision with the answer key.
3. Keep literal values in task-local memory and send only opaque slot references in `IntentUpdate` v0.3 to C.
4. Call C's input-onset gate before inference; test correction and cancellation independently.

The catalog classifies 20 intent types, but only the three bookmark types have a browser fixture adapter in the current v0.3 integration. Classification does not authorize execution. A production skill must come from B's reviewed skill flow and be supported by A's actual runtime.
