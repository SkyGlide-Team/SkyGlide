# Track C compatibility review

[Current status](../../docs/track_c/INTEGRATION_TRACKER.md) · [Pinned inputs](pins.json) · [Reproduction runner](run_checks.py)

## Run from the isolated C worktree

The runner reads Git objects by SHA and extracts temporary dependency trees. It never checks out a teammate branch. The three original B ZIPs must be in the supplied directory under the filenames in `pins.json`. Python 3.11.9 on macOS was used for verification. The environment below is for software tests only.

```sh
cd "$HOME/Documents/ChatGPT/SkyGlide/track-c-next"
git status --short --branch
python3.11 -m venv .venv
.venv/bin/python -m pip install -r integration/track_c_review/requirements.txt
mkdir -p logs
set -o pipefail
.venv/bin/python integration/track_c_review/run_checks.py --packages "$HOME/Downloads" --loopback 2>&1 | tee logs/track-c-review.log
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
git diff --stat 1cf9c82..review/3
git diff --stat a6d79a3..review/5
```

Compare each changed input with its recorded SHA, inspect source and tests, then run the original pins and proposed pins separately. Adopt only changes with a reviewed compatibility result. Changing a ZIP requires reviewing both the exact payload and its evidence before updating any digest.

## What the review accepts

[Candidate intake](../../intelligence/candidate_review.py) uses the [compiler](../../intelligence/dynamic_skill_adapter.py) to inspect each immutable input. It checks the ZIP and JSON digests, raw prediction hashes, A's recording index, manifest hashes, elapsed times, sampled-to-original frame links, verification frames, canonical parameters, declared conditions and capability gaps. The Windows manifest hashes match after restoring CRLF to Git's LF files. All 64 sampled links match the four manifests. Frame and video hashes are declarations from the teams. The original media was unavailable for independent hashing. The recordings are agent demonstrations with no recorded session ID. Never invent a human source, session or missing action.

| Candidate | B steps / contract steps | Decision |
|---|---|---|
| `bookmarks.add_bookmark(bookmark_name, url)` | 5 / 5 | The Chrome folder capability cannot verify a new bookmark. Require one new row under the approved parent with both exact title and URL. |
| `bookmarks.search(query)` | 2 / 1 | B includes a search click. The plan only fills the field. Review focus separately. Require current query and one matching saved row with the intended URL, without writes. |
| `files.create_folder(folder_name)` | 3 / 4 | B omits opening New and describes a button where A uses a menu item. The first mutation is `choose_new_folder`. A visible tree item alone cannot prove creation. |
| `files.find_file(filename)` | 2 / 2 or 3 | Exact query, one Shell hit and one independent disk hit for the same file can finish after typing. Enter is optional. Ambiguity, stale focus, missing evidence or a prior submission prevents another Enter. |

The reports retain uncertainty and distinguish UI descriptions from verified predicates. Matching a Chrome control such as Save does not authorize its use for another operation. The file profile has no reviewed B-label alias map. All four inputs are ineligible for compilation into executable skills. Independent semantic review, capability checks and authorization remain separate.

## Explorer lifecycle and owner handoffs

`SkillProfile.explorer_review` compares A's `OPERATIONS`, capability manifest and D's draft. Its result has no registration or dispatch API. [Evidence review](../../intelligence/explorer_review.py) consumes A's local observations. A stopped, tracked default folder is `partial_creation`. Verified final names must match the current slot. Unknown, missing or previously renamed artifacts require reconciliation. Never retry creation or delete an artifact automatically. On uncertain dispatch pass `mutation_attempted=True`. For search, use a fresh read and the host's actual submission history. Sending Enter alone cannot establish `document_found`.

`WireSession.review_explorer_evidence` calls D's offline state/evidence checks, compares scope, task, window, version, slots, revisions, counts, stage and partial result linkage, then requires independent host attestation. The tests use D's synthetic pairs and a test-only authority. The saved draft continues to reject live file messages. The v0.3 contract SHA-256 remains `d0a8bebaa011394b46723b0aa2c1ef10feb678ea9afed8bc5416eb68077ce915`.

- **A** — Please supply an attested binding for `scope_ref`, `artifact_ref`, `observed_name_ref`, `observed_parent_ref`, `observation_id` and `independent_match_count` tied to the approved window, session and current revision. Keep literal paths local. Reject a swapped parent, stale capture and different artifact. Preserve identity across rename and STOP. Please also publish Chrome add/search capability profiles with the independent checks above.
- **B** — Please supply reviewed step mappings keyed by the candidate digests, resolve the inferred create trigger and search focus, and retain uncertainty history. Provide a reviewed legacy provenance rule with D or a new session-linked recording. Verify a new parameter and a changed layout independently before approval.
- **D** — Please reconcile A's approval requirements for choose/confirm with the draft's additional fill and optional submit approvals. C retains the stricter boundary. Confirm how to represent a prior-name commit, unknown outcome and early final rename. Test STOP before create, after partial creation and after confirmation. Keep the gate closed until A can attest the references and a supervised Windows run passes.

Historical benchmark results and the three older B checkpoint entries remain unchanged. No extraction model, alternate scheduler or shared contract was introduced.
