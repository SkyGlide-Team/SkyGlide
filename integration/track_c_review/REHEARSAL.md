# Supervised Mac demonstration

The digest below identifies the original distribution. For a separately reviewed rebuild, use the digest from its trusted builder and keep its reports separate.

Use the original private release at C `52cfd82`. It contains D's local voice handoff. Keep the package and results private. The release includes an Arabic guide. These English instructions use the same modes. Run from a directory containing the original ZIP and SHA256SUMS. Use Python 3.11, Node, installed English Chrome and macOS Calculator. Grant Accessibility and Screen Recording to the application launching the commands. The test needs no microphone, model weights or Gemini key. Installation requires access to the pinned Python packages.

## Verify and start

Run the following blocks in the same terminal. Stop if a command fails. Each mode creates a new results directory.

```sh
set -e
zip="$PWD/SkyGlide-RC.zip"
echo "437e0b78129e93f674001208223bb165c7eda56213db4a5f6827a5e7f79c031a  $zip" | shasum -a 256 -c -
work=$(mktemp -d)
unzip -q "$zip" -d "$work"
cd "$work"
python3.11 -m venv .venv
py="$work/.venv/bin/python"
"$py" -m pip install -r c/integration/track_c_review/mac-requirements.txt
"$py" -I -B launch.py preflight
```

Preflight checks source integrity, builds the supervised Explorer contract, exercises NB20 release boundaries, and runs D's media and local HTTP tests. No desktop effect is verified at this point.

## Review the learned method

```sh
"$py" -I -B launch.py learned --select "تغيير اسم مجلد المفضلة" --new "مشاريع Sky ٢٦"
```

Use synthetic names only. The runner opens a temporary offline Chrome profile through Playwright. Check the displayed old and new names. Enter SAVE only for the requested rename. STOP or any other reply cancels without a success receipt. The optional `--rehearse` switch supplies a synthetic test approval. Review learned.json for refusal of missing, duplicate and conflicting names, cancellation without a write, and one corrected Save. The post-close check compares the folder identity, parent and ordered children. The reviewed method is scoped to this test.

## Exercise native windows

Run one mode at a time. Keep the newly launched window in front and avoid competing desktop activity. Only the new process and its unique window are eligible. The tests supply synthetic approvals and local stops. If the window guard fails, inspect the report and any effect before a fresh run. Never repeat an uncertain mutation.

```sh
"$py" -I -B launch.py bookmarks
"$py" -I -B launch.py interruptions
"$py" -I -B launch.py record
"$py" -I -B launch.py transfer
open "$work/results"
```

- **bookmarks** checks denial and approval in separate profiles. Inspect disk_names and verified_before_stop.
- **interruptions** replays text through D for cancellation, STOP before Save and correction. Save counts must be 0, 0 and 1. Only revision 2 may save the correction.
- **record** records one test window for about 12 seconds. Verify the frame count, identity, dimensions and absence of audio.
- **transfer** tests a new Calculator process, a compound expression and a changed goal. Synthetic calculations may appear in Calculator history.

Do not share local paths, raw media, profiles or credentials. Windows and live voice require separate acceptance.
