# Track C compatibility review

[Current status](../../docs/track_c/INTEGRATION_TRACKER.md) · [Pinned inputs](pins.json) · [Reproduction runner](run_checks.py)

## Run from the isolated C worktree

The runner reads Git objects by SHA and extracts temporary dependency trees. It never checks out a teammate branch. The default uses B’s pinned archives from Git. Add `--packages "$HOME/Downloads"` to compare separate copies with the same digests. Python 3.11.9 on macOS was used for verification. The environment below is for software tests only.

```sh
cd "$HOME/Documents/ChatGPT/SkyGlide/track-c-next"
git status --short --branch
python3.11 -m venv .venv
.venv/bin/python -m pip install -r integration/track_c_review/requirements.txt
mkdir -p logs
set -o pipefail
.venv/bin/python integration/track_c_review/run_checks.py --loopback 2>&1 | tee logs/track-c-review.log
git diff --check
git diff --stat 2df9cb5..HEAD
git rev-parse HEAD > logs/track-c-commit.txt
zip -j logs/track-c-review.zip logs/track-c-review.log logs/track-c-commit.txt integration/track_c_review/pins.json
```

Use a fresh environment or the existing review environment. Keep `.venv` out of Git. The last command packages only the log, C revision and pins for local review. Inspect `logs/track-c-review.zip` for paths or errors before sharing. The optional `--loopback` runs D's HTTP tests on 127.0.0.1 with synthetic data. No cloud or desktop access is needed. Success ends with “Selected software checks passed.”

For a new milestone, refresh read-only tracking refs first. Review changed branch and PR heads before changing the pins. If a ref diverges, inspect it separately. Never force an update.

```sh
git fetch --no-tags https://github.com/SkyGlide-Team/SkyGlide.git 'refs/heads/*:refs/remotes/skyglide/*' 'refs/pull/*/head:refs/remotes/review/*'
git for-each-ref --format='%(refname:short) %(objectname) %(subject)' refs/remotes
gh pr list --repo SkyGlide-Team/SkyGlide --state all --json number,title,state,headRefOid,updatedAt
git diff --stat 423e6b9..review/3
git diff --stat 956f567..skyglide/track-b-research-v06
git diff --stat a6d79a3..review/5
```

Compare each changed input with its recorded SHA, inspect source and tests, then run the original pins and proposed pins separately. Adopt only changes with a reviewed compatibility result. Changing a ZIP requires reviewing both the exact payload and its evidence before updating any digest.

## What was actually verified

| Scope | Result at the pinned inputs |
|---|---|
| Controller, streaming, learning and compiler | 179 C tests. Exercises interrupts during ranking and capture, evidence freshness, repeated-state recovery, lookalike controls, typed reuse and learning suspension. |
| A and D | 74 A tests, one Windows UIA skip, 21 D draft tests. D interaction handoff, both authenticated HTTP cases and C's STOP-only page passed separately. |
| Cross-track | 12 package and compatibility tests, 11 Explorer integration tests, five stream and visual point tests. Total with the two rows above is **302 passed and one skipped**, excluding separate scripts. |
| Chrome | Nine software runs covering correction, STOP before Save and STOP after verified Save in three configurations. A/C fixture, A/C/D with actual D TaskSlots, and compiled synthetic fixture with A/C/D. All closed cleanly. |
| Native evidence | Earlier team Windows runs remain historical. A's seven Explorer results are adapter-only. There was no new native desktop, model, voice or human learning run on this branch. |

The [decisions and source matrix](../../docs/track_c/SHARED_BRAIN_DECISIONS.md) explains the model choices. [Build the Windows kit](make_windows_kit.py) from a clean C commit with the pinned Git objects available. From the worktree root run `.venv/bin/python integration/track_c_review/make_windows_kit.py logs/SkyGlide-Windows.zip` with a new output path. Verify the printed digest and follow [the Windows procedure](WINDOWS.md) for installation, supervised execution, independent disk counts, verification and packaging. The native path is limited to the existing reviewed browser folder fixture and A's standalone Explorer lab.

## Use one control path

- Supply D's authenticated input onset before interpretation. Bind the accepted epoch to the new goal and D's committed slots. Set A's revision and local value before releasing the capture barrier. Rejected updates cannot authorize an old action. A task retains one EventHost and at most one outstanding action.
- Optionally construct `WindowChanges(live, native_window=hwnd, grant=owns_window)` and pass it as `window_changes` to EventHost. Enter A's WindowStream before starting the host and close the host before leaving the stream. Use one stream per task. The grant checks session, task, wire window and native window together. Use a live source with a heartbeat faster than the configured frame age. A dropped baseline, grant or heartbeat closes the gate. Each accepted change requires a new structural capture. Three no-plan retries per intent/progress point are allowed by default. A trusted manual refresh can recover after that. A must still recheck focus, consent and the exact target at dispatch.
- For repeated controls, a trusted `ControlContext` can bind a reviewed control to a semantic container on the current observation. All enabled siblings need sufficient independent evidence. An unconfirmed point from `skyglide.visual_probe.decode_point` stays a hint. D must attest an element reference. Do not infer a parent from pixels, a generic label or a previous observation.
- The optional DecisionRouter ranks feasible alternatives with the same or lower symbolic cost. Default shadow mode keeps the symbolic decision. It passes ordinal choices and structural metrics only. Use the bounded RollingContext decision summary. Stale calls lose authority and a blocked transport occupies at most one call per router. This is software-tested cancellation of results, not termination of a GPU kernel.
- For files, use `ExplorerProfile.from_sources` for compatibility and `ExplorerContract` with D's real validator for any live boundary. `ExplorerSkillProfile` and `ExplorerWireSession` reuse the existing scheduler. Bind the host-owned scope reference, trusted provenance, exact slot resolver, independent current A read, `port.set_intent` and `RuntimeDriver(..., stop_runtime=port.stop)`. D rejects file Skill construction and C's catalog remains pending. The offline shape validator and fixture availability override exist only in [the isolated software exercise](explorer_checks.py).
- STOP closes the start gate immediately. Keep the host and port alive while reconciliation is required. A 30-second default overdue check retains the original identity and issues STOP. Never repeat Save or create, rename an unknown artifact or delete it for cleanup. Preserve a verified completion across STOP in the user-facing outcome. A v0.3 cancellation state can describe a closed gate after a successful effect.

## Candidate review and controlled execution

[Candidate intake](../../intelligence/candidate_review.py) checks unchanged payloads against [pins](pins.json), recording IDs, declared hashes, sampled indices and verification frames. All four research-04.1 envelopes passed intake with 64 frame links to A's manifests. The archive and JSON checks do not prove the media contents. Some manifest bytes require the original CRLF representation. The agent demonstrations have no recorded session ID. All five reconstructed NB15 rows have pending review, execution disabled and human demonstration false. SQLite integrity, row digests and source equivalence passed with only whole-valued recovered frame times normalized for comparison.

| Skill and payload digest prefix | Demonstration evidence and compiler finding | Controlled test decision |
|---|---|---|
| `bookmarks.create_folder(folder_name)` · separate v0.3 handoff | D validates the candidate shape. The reviewed profile correctly rejects this pending input. A supports the four folder operations. | **First candidate for supervised review.** Test the existing reviewed fixture now. A reviewed B release still needs linked evidence and authorization. |
| `bookmarks.add_bookmark(bookmark_name, url)` · `72b61bc0` | Five steps. Organize menu, add bookmark and URL lack exact mappings in the folder manifest. Inferred actions and exact URL verification are unresolved. | Correct labels and obtain an A add capability. Require one new direct child with both name and URL. A folder Save does not prove this. |
| `bookmarks.search(query)` · `64d82a0f` | Two demo steps vs one wire operation. Review focus as a precondition or supply an agreed operation. Partial and empty results are untested. | Needs B focus alignment and A read-only search support. Require current query, saved row identity and unchanged bookmark data. |
| `files.create_folder(folder_name)` · `07ca9119` | Three demo steps vs four wire operations. Opening New is absent. New folder role and confirmation are inferred. | Correct the evidence before compiling. Exercise A's own lab now. A supervised C run needs D release and separate authorization for choose, fill and confirm. |
| `files.find_file(filename)` · `2aa658f7` | Focus and typing align in sequence. Role mapping, hidden extensions and trigger remain uncertain. An exact match may complete after typing. | Best file candidate for read-only review. Test no-Enter and ambiguous cases now with a separate fixture. Candidate execution needs a reviewed mapping and D release. |

None of the four unchanged payloads compiles into an executable skill today. The compiler rejects unresolved uncertainties independently of agent provenance. Keep the original and its history. B can supply a corrected, versioned candidate with its own digest and frame-linked resolution, plus detached ReviewedMeaning. A controlled agent demonstration can qualify after independent review and runtime checks. It cannot count as learning from a human.

For an independently reviewed, representable browser release, use [DynamicWireProfile](../../intelligence/dynamic_wire.py). It requires the reviewed registry entry, closed wire Skill, current capability and trusted approval of the three digests. The [compiled exercise](compiled_chrome.py) uses an authored example in a temporary database. It checks candidate refusal, separate mapping authority and revocation, then retrieves the release by Arabic alias and reuses it after correction. Its injected fixture path is blocked in native mode. Never reuse its synthetic authorities for a team candidate.

For non-wire tasks, C supports `string[]` only with explicit `set_options` capability, task-local handles, typed ownership, ordered host read and independent per-observation read-back. Values contain 1–64 nonblank strings, each at most 256 characters, up to 8192 encoded JSON bytes. Order and repeats matter. A change requires a new handle. A bare NB13 `array` lacks an item guarantee and is never silently retyped. This capability has no v0.3 transport or A native executor.

## Separate human demonstration acceptance

1. Use a consenting human and a clean disposable profile. Record who attests the human source, session, approved window, recording digest, frame hashes, timing and consent boundaries through A/D. Demonstrate one new folder with value X. Keep the original local. No agent-generated or replayed trace qualifies.
2. B extracts a pending skill and preserves its exact source, links and uncertainty history. An independent reviewer checks each role, operation, causal frame, initial condition, parameter replacement and success condition. Reject ambiguous or missing evidence. Record the version and sanitized review IDs.
3. Compile and register with storage consent in an isolated registry. Before review, assert no retrieval, proposal or start. Obtain independent skill, mapping and runtime review. Pin exact digests. Do not modify an existing B row in place.
4. Retrieve in a fresh session with a changed layout and an unseen Arabic value Y. Correct to Z before Save. Verify X and Y absent, exactly one direct child Z, one authorized Save, old approval rejected, matching UIA and persisted Bookmarks counts. Repeat with another unseen value in a new scope-authorized task. Require a separate STOP-before-Save run with no new artifact.
5. Keep task values local. Return only sanitized hashes, review IDs, source classification, versions, boolean identity checks, counts, STOP and settlement status. Mark incomplete if any gate or independent verification is missing. **Pending** until the human source and actual reviewed release exist.

## Messages ready for the team

### Track A

Please confirm the trust boundary for PR #3 at `423e6b9`. Your `skyglide/explorer_runtime_port.py` now binds opaque references in `_observation` from `ExplorerAdapter.capture().proof`, with `_result` for interrupted creation. C compares scope, parent and artifact continuity and performs a second local read. The read alone cannot translate the port's private reference table. Please document how a trusted host authenticates the first observation and same-artifact identity on a separate read, including replacement under the same name. Keep paths local. Confirm a replaced parent, stale grounding, duplicate name and revision during rename all block false success. Run [the Windows kit](WINDOWS.md) and return the reviewed ZIP. Please also publish scoped Chrome add/search operations and independent row/URL verifiers. The present `docs/chrome_bookmarks_capabilities.json` covers only folder creation.

### Track B

Please retain the original hashes and return versioned corrections with step-to-frame evidence for the four rows above. Prioritize find-file focus, extension identity and optional submission, then the missing New-menu trigger and confirmation. Separate browser search focus from the one-step fill, and align bookmark add roles and URL proof with A. Include the fifth folder release's provenance, detached semantic review, and a source/session attestation where available. Keep agent and human demonstrations separate. For list parameters please declare ordered string items and supply actual target semantics. Acceptance requires successful inspection, inert compilation, rejection before review, and reuse with a different value after approval.

### Track D

Please review A `423e6b9` against `integration/contracts/v04_draft/validator_v04_draft.py` at `a6d79a3`. `DraftValidator.validate` still rejects file Skill and Action via BLOCKED_KINDS. The offline parser accepts linked evidence only for review. Confirm the release criteria for `ExplorerEvidence` with matching scope, observation, artifact, parent, observed name and independent count. Require approvals on choose, fill, confirm and optional submit. Confirm the status for a prior-revision final rename and an unknown commit. Test STOP before creation, partial creation after the first mutation, correction during creation, verified completion before STOP and search completion in two or three operations. Keep v0.3 unchanged. The historical `tests/track_d/run_native_d_stop.py` pins A `6062472` and C `9933de9`. Please review the new C supervisor's use of your live TaskSlots and LocalControl APIs and update your independent runner when compatible.
