# A · Wiam · Computer use

[Setup and tests](../START.md) · [Interfaces](../INTEGRATION_CONTRACTS.md) · [Models](../MODELS.md)

Start in [record_window](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/recording.py), [desktop](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/desktop.py) and [bookmarks](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/skyglide/bookmarks.py). Keep platform code behind the existing provider selection.

| Operation | Windows | macOS | Proof needed |
|---|---|---|---|
| Window video | WGC in source | ScreenCaptureKit in source | Native decodable video, revocation, no outside pixels |
| UI snapshot and target | UIA, scoped Chrome run reported | AX implementation | Repeat with scaled and moved UI |
| Invoke, field entry, Save | Chrome profile tested | AX actions and value setting in code | One new verified row |
| Pointer, scroll, drag, shortcuts | General SkyGlide profile pending | General SkyGlide profile pending | Disposable board, destination, modifier release and cancellation |
| Clipboard and text fallback | Disabled until scoped | Disabled until scoped | No secret copy or unrelated clipboard overwrite |
| App launch, focus and files | Separate allowlisted primitives proposed | Separate allowlisted primitives proposed | Reject paths outside a test root, check exact output and window |
| General browser interaction | Chrome bookmarks only established | Chrome profile needs native test | No inference of arbitrary-site support |

Capture is an ongoing source. Recording produces an MP4. Sampling selects timed frames. A multi-frame VLM sees a bounded ordered selection. A native video processor may decode and sample a clip internally. A live endpoint has its own pacing. UI events can trigger a newer observation independently of all of them.

**Experiment defaults.** Start with 8 fps teaching, 3 s rolling buffer, downscaled change scores and a periodic heartbeat for live views. Preserve transitions around clicks even when pixels change little. Keep raw dialog focus events on device. Optional approved narration gets a separate consent ID and audio clock. Never store key contents. Label click, focus, scroll, drag and text-change categories. Retain masked before/after evidence.

Map a point from resized crop to native pixels using crop origin plus image coordinate times original-to-model size ratio. Apply exactly one platform conversion to logical points using per-display scale. On rotation or monitor change invalidate previous transforms. Never use coordinates from a hidden or stale frame.

**Handoff.** Deliver one consented local clip to B, an operation/observable-effect matrix to C and revocation hooks to D. Repeat at 100%, 150% and Retina scale where available. A missed target or protected field must return a reason and zero commits.
