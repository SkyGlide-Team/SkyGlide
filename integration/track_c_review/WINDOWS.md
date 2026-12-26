# Windows supervised acceptance

Use the supplied SkyGlide-Windows.zip in Downloads. Use an English Windows 11 test desktop with x64 Python 3.11, the Python launcher and English Chrome. Close personal windows. The new Chrome profile must contain no user data. The source kit includes the pinned A, C and D code, license and software fixtures. Pip needs network access. There is no model, microphone, recording or cloud service requirement.

Run the blocks in one PowerShell session. Stop on errors. Check the supplied ZIP digest against the one provided by C first.

```powershell
$ErrorActionPreference = "Stop"
$kit = "$HOME\Downloads\SkyGlide-Windows.zip"
Get-FileHash $kit -Algorithm SHA256
$work = Join-Path $env:TEMP ("SkyGlide-" + [guid]::NewGuid().ToString("N"))
Expand-Archive -LiteralPath $kit -DestinationPath $work
Set-Location $work
py -3.11 -m venv .venv
if ($LASTEXITCODE) { throw "Python 3.11 required" }
$python = "$work\.venv\Scripts\python.exe"
$review = "$work\c\integration\track_c_review"
& $python -m pip install -r "$review\requirements.txt" comtypes==1.5.0 pynput==1.8.2 six==1.17.0 colorama==0.4.6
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
    Expand-Archive "$work\SkyGlide-results.zip" "$work\review"
    $r = Get-Content "$work\review\acceptance.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    $r | Select-Object passed,native_requested,platform,failure_class
    Get-FileHash "$work\SkyGlide-results.zip" -Algorithm SHA256
    Write-Host "$work\SkyGlide-results.zip"
}
if ($code -or !$r.passed -or !$r.native_requested) { throw "Incomplete. Inspect state and do not retry Save." }
```

1. After automatic software preflight, confirm READY and TEST only in this disposable profile. Return to the approved Chrome window within six seconds when asked. HOLD stages the old approval. Review the revised Arabic name before typing SAVE. The first and third cases each create one new folder. The middle case requires zero Saves.
2. For STOP before Save and after verified Save use the printed loopback URL in the other window. Click STOP, verify the Arabic status and type DISPLAYED. Refocus the original window. After the before-Save case dismiss the uncommitted dialog manually before the next READY. Never click a native Save outside the test.
3. The runner checks exact direct-child folder counts both through A and from the disposable Bookmarks file. Confirm EXPLORER only for A's standalone seven-case lab. It creates temporary test data. Do not interact with Explorer during the run. Native C/D file dispatch remains gated.
4. Review acceptance.json locally. Return only **SkyGlide-results.zip** to C. If preflight alone failed, return software.zip if present. A failed stage may have no detailed report. Share the stage and sanitized failure class separately. Keep personal paths, desktop images, browser data and tokens private. Close the disposable profile manually. Never rerun an uncertain mutation.
