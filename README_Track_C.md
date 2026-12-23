# SkyGlide — Track C foundation

First implementation checkpoint for the internal symbolic reasoning core. It
does not modify the shared wire schemas, A's runtime, B's skill library, or D's
interaction layer. The agreed example JSON is accepted as input by an adapter.

## Run

Use Python 3.11+ and Pydantic 2.x (match the shared project environment).
From this directory:

```bash
python -m pip install 'pydantic>=2,<3'
python -m unittest discover -s tests/track_c -v
```

## Components

- `models.py`: internal state, predicates, actions, transitions, provenance, and plan status.
- `world_state.py`: validates sanitized observation and evidence references, excludes inferred facts from trusted planning.
- `skill_adapter.py`: compiles structured Skill input into candidate operators.
- `knowledge_store.py`: local SQLite transition history, explicit evidence review and revision control.
- `planner.py`: bounded state-space search using only approved operators; predictions do not mutate actual state.
- `verification.py`: checks expected effects against a newer actual same-window observation.
- `learning.py`: proposes transition hypotheses from allowlisted observed state changes.

## Integration

1. A provides a sanitized Observation. A *does not* have to output semantic facts yet.
   C's state-grounding adapter must populate EvidenceFact from reliable UI evidence (model
   hypotheses are inferred, not trusted). The current build accepts grounded facts as an
   explicit argument; real visual grounding is not yet implemented.
2. B provides the agreed Skill JSON. This draft supports primitive typed predicates and
   concrete effects. Optional parameter references used by the tests are a proposed
   extension; confirm with B. Explicit step dependencies must be represented by
   preconditions before compiling. Never interpret free text as executable code.
3. C compiles candidate knowledge; persistence requires the caller's informed data
   policy approval. A trusted review operation supplies explicit reviewer/evidence to
   promote an operator version (review logic/UI and authentication are not built here).
4. The planner returns a predicted sequence. In the integrated product, only the next
   freshly grounded, authorized action is sent to A. After the action, C must observe
   and verify again; a predicted goal is NOT task success.
5. D sends an IntentUpdate once the integration exists. The next checkpoint will
   implement intent/plan revisions, state machine, cancellation, policy, action envelope,
   and a shared dispatch gate with A; this first checkpoint cannot control a desktop.

## Privacy boundary

This core does not capture screenshots, transmit data, or log raw recordings. It
assumes that A/D supply sanitized observations and that B supplies privacy-reviewed
skill content. SQLite stores structured operator content, which may itself be sensitive;
the caller must apply value-level minimization/approval, access control, and deletion
policy before calling add_candidate. A flag alone is not proof of sanitization or data
authorization. Do not put production values in tests, Git, or example knowledge.
Learned hypotheses cannot be used as approved operators without review. No automatic
causal claim is made from a single before/after pair.

## Tests

Synthetic fixtures are deliberately isolated in `tests/track_c`; they are not a
computer-use benchmark or real model evaluation. They check planner logic, unknown
facts, approved knowledge only, reuse of finished work, scope isolation, persistence,
Arabic parameter preservation, and observed verification.

## Merge plan

This checkpoint is isolated in `track-c/intelligence`. Review the shared contracts
and integration adapters with the team before merging. The A, B and D runtime
components have not been integrated or tested end to end.
