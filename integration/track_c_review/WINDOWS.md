# Windows supervised acceptance

Obtain the expected SHA-256 from C separately. The manifest records exact commits. Use only the coordinated release with A 24b07ba, C including clock fix 2b82eb1, D interaction bbd79b2 and D draft a343d79.

Use the supplied SkyGlide-Windows.zip in Downloads. Use an English Windows 11 test desktop with x64 Python 3.11, the Python launcher and English Chrome. Close personal windows. The new Chrome profile must contain no user data. The source kit includes the pinned A, C and D code, license and software fixtures. Pip needs network access. There is no model, microphone, recording or cloud service requirement.

Run the blocks in one PowerShell session. Stop on errors. Check the supplied ZIP digest against the one provided by C first.

```powershell
$ErrorActionPreference = "Stop"
$kit = "$HOME\Downloads\SkyGlide-Windows.zip"
$expected = (Read-Host "Paste C release SHA-256").Trim()
if ($expected -notmatch "^[0-9a-f]{64}$" -or (Get-FileHash $kit -Algorithm SHA256).Hash -ne $expected) {throw "Wrong ZIP"}
$work = Join-Path $env:TEMP ("SkyGlide-" + [guid]::NewGuid().ToString("N"))
Expand-Archive -LiteralPath $kit -DestinationPath $work
Set-Location $work
Invoke-Item $work
Get-Content .\manifest.json -Raw | ConvertFrom-Json | Select-Object -ExpandProperty commits
py -3.11 -m venv .venv
if ($LASTEXITCODE) { throw "Python 3.11 required" }
$python = "$work\.venv\Scripts\python.exe"
$review = "$work\c\integration\track_c_review"
& $python -m pip install -r "$review\requirements.txt" windows-capture==2.0.1 comtypes==1.5.0 pynput==1.8.2 six==1.17.0 colorama==0.4.6
if ($LASTEXITCODE) { throw "Installation failed" }
& $python -X utf8 "$review\windows_acceptance.py" --output "$work\software.zip"
if ($LASTEXITCODE) { throw "Stop after software failure" }
$chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
if (!(Test-Path $chrome)) { throw "Locate the installed Chrome executable before continuing" }
$profile = "$work\Disposable"
& $chrome "--user-data-dir=$profile" --no-first-run --disable-sync --disable-extensions --lang=en-US "chrome://bookmarks/"
```

Keep sync off. In this new profile create a single harmless placeholder bookmark so Chrome writes its Bookmarks file. Open chrome://bookmarks/ and select Bookmarks bar. Keep unrelated applications closed. Set up a separate browser window for the D page. The page URL is printed only at STOP checkpoints. No terminal approval is implicit in running the script.

```powershell
Set-Location $work
$bookmarks = "$profile\Default\Bookmarks"
if (!(Test-Path $bookmarks)) { throw "Disposable Bookmarks file missing" }
& $python -X utf8 "$review\windows_acceptance.py" --native-bookmarks $bookmarks --output "$work\SkyGlide-results.zip"
$code = $LASTEXITCODE
if (Test-Path "$work\SkyGlide-results.zip") {
    Start-Process explorer.exe -ArgumentList ('/select,"' + "$work\SkyGlide-results.zip" + '"')
    Expand-Archive "$work\SkyGlide-results.zip" "$work\review"
    $r = Get-Content "$work\review\acceptance.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $r | Select-Object passed,native_requested,platform,failure_class
    $r.explorer_native.cases | ConvertTo-Json -Depth 5
    Get-FileHash "$work\SkyGlide-results.zip" -Algorithm SHA256
    if (!$r.explorer_native.passed -or !$r.explorer_native.native) { throw "Missing native Explorer evidence" }
    Write-Host "$work\SkyGlide-results.zip"
}
if ($code -or !$r.passed -or !$r.native_requested) { throw "Incomplete. Inspect state and do not retry Save." }
```

1. After automatic software preflight, confirm READY and TEST only in this disposable profile. Return to the approved Chrome window within six seconds when asked. HOLD stages the old approval. Review the revised Arabic name before typing SAVE. The first and third cases each create one new folder. The middle case requires zero Saves.
2. For STOP before Save and after verified Save use the printed loopback URL in the other window. Click STOP, verify the Arabic status and type DISPLAYED. Refocus the original window. After the before-Save case dismiss the uncommitted dialog manually before the next READY. Never click a native Save outside the test.
3. The runner checks exact direct-child folder counts both through A and from the disposable Bookmarks file.

4. Arrange the terminal beside Explorer. Type TEST once per system-authored file scenario to allow capture of the newly opened temporary window and test-only profile registration. Leave Explorer focused and the mouse still. No recording is saved. Use **Ctrl+Alt+Y** once per displayed action only after checking the name and operation. Expiry or changed pixels require a fresh proposal. **Ctrl+Alt+S** calls D LocalControl directly at any time while the case is active. When prompted to stop, press it even after success. The first case stops before creation, the second just after creation. The third fills Original draft, supersedes its confirmation, then fills and confirms مجلد المراجعة ٢. The final two search cases require no approval or Enter. Stop if any prompt is unexpected. The runner fails closed on missing shortcuts, focus loss or stalled frames. Inspect remaining temporary folders before any new run.
5. Confirm EXPLORER for A's standalone seven-case comparison. It creates separate test data. Do not interact with Explorer during this comparison.
6. Review acceptance.json locally. Return only **SkyGlide-results.zip** to C. A failed stage may be incomplete. Return software.zip if preflight alone failed. Share the stage and sanitized failure class separately. Keep personal paths, desktop images, browser data and tokens private. Close the disposable profile manually. Never rerun an uncertain mutation.

The runner verifies every source hash from manifest.json, records all four commit IDs and automatically writes the results ZIP even on a failed stage. A passed software report uses synthetic frames and A's software UI. Only explorer_native is joint native Explorer evidence. D's bookmark-specific verified_before_stop flag is never used as Explorer proof.

## Joint result review

Use the clock-fixed kit for a single uninterrupted run of 3 Chrome, 5 shared Explorer and 7 standalone Explorer cases. Preserve the original ZIP on any failure, even if a later check throws. A refreshes the idle stream. C checks the host after potentially blocking UIA reads. Foreground loss must stop the test. In acceptance.json inspect port_starts and the intent revision for each case. No obsolete name confirmation or search Enter may start. Two matches must remain unselected. Return the original report and the failed stage if any. Do not pool separate runs.
