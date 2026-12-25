# Voice session engineering note

🟣 **D** Own each provider session. 🟢 **A** Provide an isolated source. 🟠 **C** Control actions. Verify current service availability and paid quotas before connecting. Never enable a continuously open microphone by default.

| Trial | Transport and limit | Handling |
|---|---|---|
| [Duplex 1](https://aistudio.google.com/docs/live-api/duplex) | Live Interactions v1beta, WebSocket or WebRTC. PCM input at 16 kHz or WebRTC audio, visual context around 1 fps. A stream leg can drain before the 60-minute maximum. | Test overlap, cutoff and headset echo. On `interaction.requires_reconnection`, pause dispatch and reconnect to the active conversation when permitted. Validate grants again. Never resend writes. |
| [Live 1](https://aistudio.google.com/docs/live-api/session-management) | On BidiGenerateContent without compression the documented audio-only limit is 15 min and audio/video limit 2 min. WebSocket lifetime is separate. | Test context compression and resumption on that protocol. For Live Interactions follow the [model-specific storage rule](https://aistudio.google.com/docs/models/gemini-live-1). Never apply these limits to a different transport by assumption. |
| Local | Host VAD, local transcript, task policy and cancellable local playback | Bounded audio queues, explicit push-to-talk alternative. Validate true simultaneous listening before claiming duplex. |

Start a test-only session with explicit microphone and video grants, short-lived credentials, a synthetic window and human confirmation for every external effect. Keep local transcript and intent binding authoritative. Tools may return only typed proposals. If a provider lacks a required tool mode, deliver local text intent separately. Scope transfer includes any preceding raw speech. The user must understand that spoken names can reach the provider before any transcript filtering.

Use a separate local channel for STOP. On new input, suppress pending audio, emit a local input epoch and cancel the previous proposal before asking for revised slots. Test a dropped socket, stale tool result, echo, accidental interruption, missing consent and a revoked screen source. Log no raw audio. [Hardware and billing](HARDWARE_AND_COMPUTE.md).
