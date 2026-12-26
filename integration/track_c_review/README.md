# Integration and release checks

[Mac demonstration](REHEARSAL.md) · [Windows](WINDOWS.md) · [Voice](VOICE.md) · [Product audit](../../docs/track_c/PRODUCT_READINESS.md) · [Pinned inputs](pins.json)

## Software launch from source

Use a full checkout with access to the team repository, Python 3.11 and Node. From the repository root, install the [review requirements](requirements.txt) in a virtual environment. The following commands fetch objects into local tracking refs without switching branches. The runner exports the reviewed commits into temporary directories.

```sh
set -e
python3.11 -m venv .venv
py="$PWD/.venv/bin/python"
"$py" -m pip install -r integration/track_c_review/requirements.txt
git fetch --no-tags https://github.com/SkyGlide-Team/SkyGlide.git 'refs/heads/*:refs/remotes/skyglide/*' 'refs/pull/*/head:refs/remotes/review/*'
lab=$(mktemp -d)
mkdir "$lab/a" "$lab/d"
git archive 24b07ba skyglide tests/test_runtime.py vendor/localdive/src | tar -x -C "$lab/a"
git archive bbd79b2 track_d | tar -x -C "$lab/d"
"$py" -B integration/ac_event_host/run_event_host_acceptance.py --a-root "$lab/a" --c-root . --d-root "$lab/d" --mock --scenario correction --report "$lab/correction.json"
"$py" -B integration/track_c_review/run_checks.py --loopback
```

The correction run uses one EventHost with an A test backend and D slots. Expect zero old folders and one new folder. The suite checks C regression, A software, D contracts, B artifact links, Explorer, window monitoring, local STOP and Chrome scenarios. Node is required for media tests. The loopback flag enables local HTTP checks. No credentials, held-out commands or personal data are needed. The optional `--packages DIRECTORY` checks separate copies of B's original candidate ZIPs.

## Runtime boundaries

D must signal input onset before interpretation. Bind the new epoch and slots to the session and A's current revision before releasing capture. Keep the port open until outstanding effects settle. STOP prevents a new start. A verified earlier effect remains visible to the user.

The [Explorer supervisor](shared_explorer.py) uses a scoped contract and separate approvals for creation, filling, confirmation and optional search submission. The normal catalog stays gated. WindowChanges requires fresh frames and the same session, task and window grant. A visual hint never replaces a current structural read or authorizes a click.

For dynamic skills, compare the exact source, frame hashes, reviewed meaning and capability profile before registration. A candidate is inert. [DynamicWireProfile](../../intelligence/dynamic_wire.py) also checks the authorized link between the compiled digest, wire skill and capability. [compiled_chrome.py](compiled_chrome.py) is a software-only fixture. The isolated [NB20 path](learned_rename.py) has a separate lab release.

## Frozen recognition policy

Keep [V4](decision_lock.json) and [the scorer](decision_policy.py) at e4023a6. Use ready for one supported skill with complete explicit literal values. For a known skill with conflicting or missing values, clarify with only confirmed partial slots. For an ambiguous supported destination, clarify with unknown and empty parameters. For an unsupported request, return unknown with empty parameters. Preserve Arabic characters, case, punctuation, order and extensions. Never fill values from examples.

Evaluate modify and cancel separately. D retains references, checks IDs and scores missing or invalid predictions as invalid without repair. B recorded joint approval at ab0826b for recognition only. The pinned closeout check still verifies the earlier pre-approval receipt as historical evidence. Recognition confers no execution authority.

## Original package builders

Use separate detached checkouts at the indicated commits to reproduce original packages. Run the command from the respective checkout root with the pinned objects present. Create a fresh output directory and set OUT to its absolute path. Set D_SOURCE to the original approved private ZIP for the two commands that need it. Never commit that input or an exported kit.

| Checkout | Command |
|---|---|
| a7a6ce6 | `python3.11 -B integration/track_c_review/make_windows_kit.py "$OUT/SkyGlide-Windows.zip"` |
| bee143d | `python3.11 -B integration/track_c_review/make_voice_kit.py "$D_SOURCE" "$OUT/SkyGlide-Voice.zip"` |
| 52cfd82 | `python3.11 -B integration/track_c_review/make_release.py "$D_SOURCE" "$OUT/SkyGlide-RC.zip"` |

Windows and Voice rebuilds may differ in ZIP member times. Compare uncompressed contents and verify the original distribution against [its published hashes](evidence/rc-rehearsal.json). Builders run from this review branch can include different documentation or commit metadata. Never substitute a rebuild for the pinned package.

For a returned Windows file run `python3.11 -B integration/track_c_review/verify_return.py SkyGlide-results.zip` from this checkout. Confirm the source and the single original run separately.
