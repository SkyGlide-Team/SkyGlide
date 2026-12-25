# D · Atheer · Interaction and privacy

[Setup and tests](../START.md) · [Interfaces](../INTEGRATION_CONTRACTS.md) · [Models](../MODELS.md)

Start with [TaskSlots](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_bridge.py) and [intent policy](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/intent_policy.py). Build a compact, non-focus-stealing overlay with active app, listening/recording state, selected method, pending effect, Approve, Reject and local Stop. Arabic text reads right to left. Keep paths and URLs isolated left to right.

| Input | Expected local handling |
|---|---|
| “سو مجلد اسمه دراستي” | New intent and an opaque reference to the literal |
| “لا سمّه مصادري” | Freeze, update the name only, rebind and require fresh approval |
| “خله مثل أول” with two plausible methods | Hold and ask which version. No wire dispatch. |
| “لا توقف” | Freeze on speech onset, distinguish negation from cancellation before resuming |
| “سمّه وقف” | Preserve the literal as content |
| “خلاص وقف” or Stop button | Cancel pending work. A physical Stop latches locally before ASR. |
| User rejects Save | Deny this exact action. Discard approval on any revision. |

**Audio plan.** Use local voice activity detection, an echo reference from playback, headphones as a test control and separate input/output queues. On speech onset duck playback and freeze pending work. Audio interruption alone does not cancel an already committed side effect. Keep a keyboard or button Stop available. For local operation transcribe with ASR, validate intent and synthesize short verified feedback. For opt-in cloud operation use short-lived credentials, separate audio/video grants and the [current Live protocol](https://aistudio.google.com/docs/live-api). Restrict tool calls to intents and status queries. Pin model version and obtain current session limits from the selected provider before a trial. On rollover hold dispatch and rebind the local context without replaying actions.

**Handoff.** D sends approved slot references and an input epoch to C. A receives a revocable grant. Measure onset-to-freeze, false cancels and exact Saudi names under overlapping speech. Test the emergency path offline.

[Live session limits and recovery](../LIVE_PROTOCOL.md)
