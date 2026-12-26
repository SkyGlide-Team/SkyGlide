# Track A desktop handoff

Track A bridges one approved Chrome window to Track C. It also provides a local, silent window-video recorder for Track B. The shared v0.3 JSON schema stays intact.

## Runtime integration

1. The trusted host opens English Chrome Bookmark Manager in a disposable profile, selects **Bookmarks bar**, and passes the approved native window ID to `skyglide.desktop.open_bookmarks(window_id)`. Use the HWND on Windows and the Quartz window number on macOS. Keep that window in the foreground for execution.
2. Create a `FolderRuntime` with this backend and the shared session, window, and task IDs. Wrap it in `skyglide.runtime_port.RuntimePort` and supply it to Track C's `RuntimeDriver`.
3. When C accepts an intent, the trusted host calls `runtime.set_intent(intent_revision, plan_revision, slot_ref, name)`. Retrieve the literal value from the host's task-local slot authority. C's subsequent replans can advance the plan revision at dispatch while retaining the bound intent and observation.
4. Call `capture()` for the initial or refreshed observation. C calls `authorize_and_start(action, approval)` under its dispatch gate. Pass approval only after the local approval UI and C have authenticated the decision. The port starts a single action and returns true at the native commit boundary.
5. Call `poll_result()` for `(ActionResult, Observation)`. If an action has already committed, reconcile the actual UI state. When the approved window cannot be read, the port surfaces the reconciliation failure and retains the outstanding result. Never retry a Save automatically.
6. `request_cancel(identity)` affects only the released action with the matching session, task, window, action, and revision IDs, before native commit. A true result acknowledges the request. Close the port before closing the Windows backend.

The real C wire uses authority callbacks for local observations, slots, and approvals. Pass observations from this approved runtime into the host's evidence attestation and route inputs and approval decisions through the host. C's current wire fixture exercises the dispatch protocol. A live C/D desktop host remains a team integration check.

## Capability handoff

The compiler input [Chrome Bookmarks bar capability profile](chrome_bookmarks_capabilities.json)
matches Track C's internal `CapabilityProfile` at `6c54f2c`. Pass only the
reviewed profile from the trusted host. Bind its scope ID to an approved English
Chrome Bookmark Manager window with **Bookmarks bar** selected.

| Semantic target | v0.3 operation | Observable effect |
|---|---|---|
| Organize button | `open_organize` | `menu_visible` |
| Add new folder menu item | `choose_add_folder` | `folder_dialog_visible` |
| Name textbox | `fill_name` | `name_entered` |
| Save button | `save` | `folder_exact_name` confirmed against the before/after folder list |

The string-valued facts bind to the authorized task slot. Resolve them only
through the local slot authority. This profile describes compile-time coverage.
The runtime still accepts the fixed v0.3 workflow. Dynamic dispatch needs a
host mapping and its own acceptance run. Native Windows Chrome execution has
been reported in the disposable profile. The corresponding macOS native check
is pending. Select, arbitrary clicks or keys, visual fallback and other
applications fall outside this profile.

## Video handoff

See [the current handoff to B, C and D](TRACK_A_TEAM_HANDOFF.md) for recording
IDs, the available execution profile and the proposed Explorer contract.

For a manual Windows sample, open a disposable window with fictional data and
run the following from the checkout. Choose its listed HWND and confirm the
recording. Switch to that window during the countdown and keep it foreground.
The default duration is 30 seconds. Keep the output outside the repository.

```powershell
.\.venv\Scripts\python.exe -m skyglide.record_demo --output ..\track-a-demos --seconds 20
```

Give B the entire local demonstration directory with `video.mp4` and
`frames.json` together. Before handing it off, review the clip for sensitive
content and confirm the decoded frame count equals the manifest count. Use the
manifest's elapsed times to align demonstration evidence. The fixed-rate MP4
and the sampled elapsed times describe different timing domains.

Install the optional recorder dependencies after the standard SkyGlide setup.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-recording.txt
```

On a host worker call `record_window(window_id, Path("recordings"), consent=consent_is_active, stop=stop_event)` after the user approves Teach Mode and selects the window. Keep it in the foreground. `consent_is_active` is the host's live consent check and must be safe to read from a capture thread. Stop the recording by setting the event. Revoking consent discards the staged recording.

The host receives a local MP4 and `frames.json`. The manifest gives the video frame index and elapsed wall-clock sample time for each encoded frame. Windows Graphics Capture and macOS ScreenCaptureKit target the selected window. Static content can produce repeated samples. Window changes or loss of capture stop the recording. Keep the output and any extracted frames out of Git. Send metadata and reviewed evidence to B through the team's local handoff.

New recordings also publish `recording_identity.json` alongside the video
and timing manifest. Pass the current host `session_id` to `record_window`
when the capture belongs to an existing session. Standalone capture creates
its own ID. The demonstration ID is the capture's actual output folder name.
Older captures have no recorded session ID. The index leaves those values
unavailable and preserves the original demonstration and frame identifiers.

### Review the video timing with Track B

Write a local JSON list of visual intervals. Use the last frame showing the
previous state and the first frame showing the change. Example for one clip:

```json
[{"before_frame": 89, "after_frame": 90, "observation": "Organize menu becomes visible"}]
```

```powershell
.\.venv\Scripts\python.exe -m skyglide.align_demo --manifest ..\demo\frames.json --annotations ..\demo\reviewed_frames.json --output ..\demo\visual_timeline.json
```

Give B the sidecar alongside its original recording and manifest. The tool uses
the captured elapsed times from the manifest, including irregular sampling.
Visual evidence brackets when a change became visible. The exact time of the
click or other input remains unknown. Capture-approved event categories on the
same monotonic clock are the next alignment step. Keep user input values and
keystroke contents out of annotation files.

## Local live stream

`WindowStream` uses the same native window capture as Teach Mode. It keeps a
single latest frame in memory. Slow consumers skip intermediate frames. Native
timestamps use the local monotonic clock. The stream creates no files and opens
no network connections.

On Windows a stationary window may stop producing Graphics Capture callbacks.
After 250 ms without a new callback the live reader requests a fresh capture
of that same foreground window and process. Only a native frame advances the
timestamp. Focus loss, capture failure and permission withdrawal stop the stream.
Consumers still enforce their frame age limit.

```python
from skyglide.stream import WindowStream

last_seen = 0
with WindowStream(approved_window_id, consent=grant.is_set) as live:
    frame = live.latest(after_sequence=last_seen, max_age_ms=1000)
    if frame is not None:
        last_seen = frame.sequence
        # Use frame.width, frame.height and packed RGB frame.rgb locally.
    # The host can call live.revoke() immediately on permission withdrawal.
```

Supply the current trusted window grant and discard previously received frames
when it is withdrawn. Call `latest` again for each read. The frame is scoped to
the selected window. Privacy filtering, any provider upload and binding this
stream to live observations are separate integration steps. Use the macOS
main run loop setup below when driving ScreenCaptureKit.

## macOS setup

Use Python 3.11+ and macOS 13+ for the recording path. From the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ./vendor/localdive
.venv/bin/python -m pip install -r requirements.txt -r requirements-recording.txt pytest
.venv/bin/python -X utf8 -m pytest -q tests vendor/localdive/tests/test_a11y_ax.py
```

In macOS System Settings, grant Accessibility and Screen Recording to the trusted host running the workflow. Run the host with a functioning macOS main run loop and start the capture on a worker. The native AX profile limits interaction to the selected English Chrome bookmarks document, and implements named AX actions and value setting. The video uses a desktop-independent ScreenCaptureKit window stream with audio disabled.

Native acceptance on a Mac still needs to confirm that Chrome exposes the expected accessibility identifiers, that approved Save creates one exact Arabic folder name, and that the selected window produces a decodable MP4. The Windows-run tests exercise platform dispatch, scoping, consent, and the shared runtime with simulated AX observations.

## Verification

The local tests cover the runtime port's result ordering, exact-action cancellation, lookup of a moved mock control, and decoding the recorded MP4 against its frame manifest. A software smoke test used the Track C `RuntimeDriver` from `772be58` and the Track A port to correct the Arabic name, reject stale approval, and save the corrected folder exactly once. The previously reported live Chrome run verified the bookmark-folder outcome using a disposable profile. The team acceptance run still needs the shared host handling real approval and Stop, plus a live Windows Graphics Capture of the approved window and a changed-layout UI test. The automated capture smoke attempt could not focus its synthetic window in the test session.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests vendor/localdive/tests/test_a11y_uia.py
```
