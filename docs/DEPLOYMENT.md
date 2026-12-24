# Repository and release workflow

## Proposed integration tree

Existing packages on feature branches keep their names. A plus sign marks a proposed addition. The documentation branch does not install or move any runtime component.

```text
SkyGlide/
  vendor/localdive/             A    pinned source, notices and narrow patches
  skyglide/                     A    native runtime, platform backends, v0.3 checks
    + stream.py                 A    bounded consumers and timing
    + grounding.py              A    target resolver and geometry
  + learning/                   B    alignment, extraction, review and storage
  research/                     B    frozen notebook and offline research tools
  intelligence/                 C    planner, search, binding and runtime driver
    + router.py                 C    typed decision provider
  track_d/                      D    local intent and policy
    + session.py                D    speech, consent and privacy adapters
  + host/                       C+D  session lifetime, app, authority and UI wiring
  + providers/                  B+C  inference adapters with per-request isolation
  + config/                     All  non-secret defaults, schemas and feature flags
  tests/                        All  fixtures, contract tests and native checks
  integration/ac_handoff/       A+C  reproducible supervised runner
  evaluation/                   All  split manifests and sanitized metrics
  + packaging/                  A+D  per-OS launchers, permissions and notices
  docs/                         All  guides and research artifacts
```

Keep dependencies one-way. The host owns instances. Providers see only sanitized requests and cannot import input adapters. The skill store does not control the desktop. UI decisions pass through the trusted gate. Keep GPU dependencies out of the portable host environment.

## Branch to release

1. Create `track-<letter>/<small-change>` or `integration/<milestone>` from the agreed base. Keep changes reviewable. The PR lists the affected interface, negative check, OS, provider and rollback flag. Request a review from the receiving track. Do not silently overwrite another branch's README.
2. On pull requests, run Python 3.11 and 3.12 contract fixtures on Windows and macOS, plus B/C/D offline regressions, reference checks and SVG parsing. Assert no network calls for the mock. A green headless runner never proves foreground permission.
3. On provider or prompt changes run a separately approved synthetic benchmark job. Compare exact intent, method, abstention, p95 and unauthorized effects with a pinned baseline. Keep credentials out of forks and logs. Publish redacted summaries and coverage gaps.
4. Before tagging, test live foreground control on dedicated disposable profiles. Verify fresh install, permission denial, consent revocation, reconnect, emergency stop, uncertain Save and application shutdown on both platforms. Archive model digests and environment lock files.
5. For Windows build in a clean Windows environment. Verify signed installer and input scope under a normal user account. For macOS test a signed, notarized bundle, stable app identity, Accessibility and Screen Recording grants and CPU architecture. These are future distribution tasks. Until then use [the development setup](START.md).
6. Version host, contract, prompts and skills separately. Keep an offline installer or pinned checkout for rollback. On a failed update disable the new provider and restore compatible reviewed versions. Never repeat an unresolved write after restart.

## Observability and release record

Emit structured IDs, component and policy versions, monotonic timings, status codes, queue age and anonymized counters. Exclude screen content, literal names, key presses, audio and task-local addresses. Give reviewers a short diagnostic without raw provider errors. For a staged launch, progress from mock → read-only shadow → disposable native profile → supervised pilot. Never enable remote capture merely because a key is present.
