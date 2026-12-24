# B · Lujain · Skill learning

[Setup and tests](../START.md) · [Interfaces](../INTEGRATION_CONTRACTS.md) · [Models](../MODELS.md)

Start with [the gateway](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/novel_gateway.py) and [the constrained decoder](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/constrained_discovery.py). Obtain only reviewed local evidence from A. Compare uniform sampling to change-centered windows that retain before, during and after states. Preserve chronology and flag missing intervals.

**From one example to a method.** Propose a goal, target roles and evidence ranges. Ask which actions are required and which values vary. With two recordings, align by operation and target role, then compare slots. Treat divergent routes as separate methods until the reviewer explicitly unifies them. A stable observed value can still be variable. Never infer user preference from frequency alone.

Recommended SQLite tables: `skill(id, owner, app)`, `version(id, revision, digest, graph, review_status)`, `evidence(digest, clip_ref, start_ms, end_ms)`, `alias(digest, language, text)`, `preference(owner, scope, digest)` and `review(digest, reviewer_ref, decision)`. Use a transaction for promotion. Store credentials and per-run literals outside the library. A correction creates a proposal for a new version only with permission.

Try exact aliases before top-k embeddings. Reject wrong app or scope before ranking. Resolve explicit method name before user-scoped default. Ask if the best scores are too close according to calibration on development data. C checks capabilities again after retrieval. Limit composed skills to reviewed acyclic dependencies pinned by digest.

**Handoff.** Send [the candidate shape](../examples/skill_candidate.json) and reviewer evidence to C. Track unsupported roles separately. Pass only when C can reject a tampered version and the held-out trace follows the user's selected route.
