# Supervised MVP handoff

[Start the application](README.md) · [Pins, digests and results](evidence/release.json) · [Mac report](evidence/mac.json) · [Calculator report](evidence/calculator.json)

## Application

The private Mac ZIP uses C core 1afb4c6 and application b784946. The builder compares every bundled C core file with the kit revision. The only separate Mac harness change seeds the three permanent Chrome root identities. The initial random identifiers changed on first write and failed the independent parent check. A's rename extension supplies just its scoped module and integration code. The original 52cfd82 release and previous kits are unchanged.

The trusted local console owns one active task. A text edit or a manually armed audio turn invalidates pending approval. The D audio origin can stage an intent but cannot authorize a Save. D's supplied coordinator binds local slots, EventHost, RuntimeDriver and A's folder port. The console uses the existing scoped Chrome 159 AX aliases and rechecks the selected process and foreground window. STOP bypasses the request queue. A verified Save remains visible after STOP.

NB20 uses a separate task in the same console. The compiler checks the original B export, sampled evidence, reviewed meaning and pinned template. An explicit user decision releases only that version in the offline lab. The registry survives restart. A's rename port and the retrieved operators drive an isolated Chrome profile. Browser setup seeds synthetic folders. No generic desktop rename or unreviewed skill is enabled.

The B index at 304dc81 links 16 NB20 and 10 NB21 samples. Neither includes an attested source session. NB21 is assisted evidence only. All 13 NB19 file hashes matched. The builder maps supported controls, retains gaps for unsupported actions and blocks all five candidates. The approved recognition receipt at ab0826b matches the 11 frozen manifest entries and nine C locks. No blind inputs or predictions were used.

## Reproduce

Use a full clone with the team refs fetched and the authorized private D source ZIP outside the repository. Use a fresh output directory for each build. Set D_SOURCE to the absolute path of that file. Use detached checkouts for the following builds.

At 1afb4c61ff1457ef0a6836e32dde2f657e7394f3 run

```sh
python3.11 -B integration/track_c_review/make_windows_kit.py "$OUT/SkyGlide-Windows.zip"
python3.11 -B integration/track_c_review/make_voice_kit.py "$D_SOURCE" "$OUT/SkyGlide-Voice.zip"
```

At b784946b8add75dfff3fc05bd8d3f17146ab4f16 on Mac run

```sh
python3.11 -B integration/mvp/release.py "$D_SOURCE" "$OUT/SkyGlide-MVP.zip"
unzip -q "$OUT/SkyGlide-MVP.zip" -d "$OUT/test"
python3.11 -m venv "$OUT/env"
py="$OUT/env/bin/python"
"$py" -m pip install -r integration/track_c_review/mac-requirements.txt
"$py" -I -B integration/mvp/checks.py "$OUT/test"
"$py" -I -B integration/mvp/accept_mac.py "$OUT/test" "$OUT/mac.json"
```

The native test needs a free desktop and ports 8765 and 8766. It drives the visible console with Playwright and synthetic approvals in an isolated test account directory. It reads the new Bookmarks file independently and checks the learned rename after application exit. Use a clean extraction for every run. Do not reuse a profile after an uncertain write.

## Results and outstanding gates

- The installed launcher opened the Arabic console and shut down cleanly. A request without trusted origin and token returned 403. The packaged UI test corrected the first name, refused stale approval and saved only revision 2. STOP before and after Save produced zero and one writes. Cancellation produced zero. After restart, lookup refused an unknown alias and accepted the user alias. The new name persisted with the same folder identity, parent and two ordered children. Revocation passed.
- A separate bounded Calculator run changed only the two input goals and their arithmetic oracles in the existing Mac transfer harness. The displayed results were 22 and 13. The second task rejected an obsolete step. This required Calculator-specific button semantics and a numeric grammar. Calculator is outside the console.
- Software checks passed on Mac. One Windows UIA test was skipped. Text-to-voice correction used transcript replay and a software backend. Live audio, full duplex and new recording in the MVP were not tested. There was no configured provider key. Import uses the existing human export. Arbitrary new recordings still need B extraction and review.
- [Windows](../track_c_review/WINDOWS.md) requires the original 3 + 5 + 7 run with the clock fix. [Voice](../track_c_review/VOICE.md) requires four consented live returns. D 80f55c1 added closeout evidence only. The two packages retain bbd79b2 and a343d79. B's independent execution and D's scoring remain pending.
