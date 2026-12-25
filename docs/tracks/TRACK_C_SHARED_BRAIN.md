# C · Leen · Shared brain

[Setup and tests](../START.md) · [Interfaces](../INTEGRATION_CONTRACTS.md) · [Models](../MODELS.md)

Inspect [the driver](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/runtime_driver.py), [dynamic binding](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/dynamic_binding.py) and [current planner](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/planner.py). Keep A and D independent of the model provider. Freeze one set of observed facts, eligible actions and method constraints per request.

**Choice protocol.** Include current epoch, revision and observation references in host state. Present sanitized option descriptions with opaque IDs. Include ASK, VERIFY and REPLAN. A dedicated model ranks the options. Validate request identity, expiry, option membership, target and scope again after inference. Never interpret an absent answer as consent. A clear choice still passes the same gate as a planned proposal.

When a required effect is unknown, schedule a read before considering another write. If the current route is unsupported, ask to change methods. Search can minimize time only among method-preserving paths. When a correction changes one slot, release all stale bindings, retain unaffected verified facts and explicitly invalidate all evidence dependent on the old value.

**Shadow experiment.** Run planner-only, deterministic prototype and neural choices on identical frozen cases. Compare end-to-end wall time including queueing, state updates, fallback, native execution and verification. Count cases where a fast decision adds a call or would have chosen an unavailable action. Hold stale work and keep STOP independent of scoring.

**Handoff.** Return one proposal to the local host. Return verified progress, unresolved outcomes or questions to D. Never let model text directly invoke A.
