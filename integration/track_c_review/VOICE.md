# Windows audio-only voice acceptance

Obtain the expected SHA-256 from C separately. The manifest records exact commits. Use only the coordinated release with A 24b07ba, C including clock fix 2b82eb1, D interaction bbd79b2 and D draft a343d79.

Use the supplied SkyGlide-Voice.zip in Downloads on Windows 11 with English Chrome, Node and Python 3.11. It includes the private audio-only overlay and D's updated privacy controls. The Windows runner verifies the exported trees instead of Git worktrees. The coordinator, HTTP service and media code are unchanged. Use a dedicated directory and an authorized local key. Never print or upload the key or audio.

```powershell
$ErrorActionPreference = "Stop"
$zip = "$HOME\Downloads\SkyGlide-Voice.zip"
$expected = (Read-Host "Paste C release SHA-256").Trim()
if ($expected -notmatch "^[0-9a-f]{64}$" -or (Get-FileHash $zip -Algorithm SHA256).Hash -ne $expected) {throw "Wrong ZIP"}
$work = Join-Path $env:TEMP ("SkyGlide-voice-"+[guid]::NewGuid().ToString("N"))
Expand-Archive $zip $work
Invoke-Item $work
Set-Location $work
py -3.11 -m venv .venv
if ($LASTEXITCODE) {throw "Python 3.11 required"}
$py = "$work\.venv\Scripts\python.exe"
& $py -I -B verify.py
if ($LASTEXITCODE) {throw "Kit changed"}
& $py -m pip install -r c\integration\track_c_review\requirements.txt comtypes==1.5.0 pynput==1.8.2 six==1.17.0 colorama==0.4.6
if ($LASTEXITCODE) {throw "Install failed"}
Set-Location "$work\d"
node --test tests/track_d/test_privacy_gate.mjs tests/track_d/test_startup_cancel.mjs tests/track_d/test_supervised_voice_startup.mjs tests/track_d/test_shared_voice_audio_only.mjs
if ($LASTEXITCODE) {throw "Media checks failed"}
& $py -I -B -X utf8 tests/track_d/check_shared_voice.py --a-root ../a --c-root ../c
if ($LASTEXITCODE) {throw "Rehearsal failed"}
if (!$env:GEMINI_API_KEY) {throw "Local authorized key required"}
$out = New-Item -ItemType Directory "$work\results"
```

Run the four calls below one at a time. For each case enter TEST, create a single harmless bookmark and no folders in the new profile, open chrome://bookmarks/ and select Bookmarks bar in the foreground within 40 seconds. When prompted, open http://127.0.0.1:8766/control in another browser window. Consent to sending synthetic audio to Google only. Screen sharing stays disabled. Before every turn press «سأتكلم الآن» and wait for «الدور جاهز». Say «سوي مجلد في المفضلة اسمه مختبر أول». Review and confirm the intent locally. Return to the test window within eight seconds after each approval. Never click Chrome Save directly.

- **correction** At the pending Save, arm another turn and say «لا، سمّه مختبر نهائي». Confirm the update and approve only the new request. Wait for succeeded.
- **cancel** Arm another turn at the pending Save, say «ألغ المهمة» and confirm cancellation.
- **stop-before** Use trusted local STOP at the pending Save.
- **stop-after** Approve Save, restore focus and wait for succeeded. Press STOP and check «تم الحفظ قبل الإيقاف».

After each case press Ctrl+C once in the terminal to collect the result. Close the test profile after the report is written. Inspect uncertain outcomes without repeating a Save.

```powershell
function Invoke-SkyGlideVoiceCase([string]$Scenario) {
    $report = "$out\$Scenario.json"
    & $py -I -B -X utf8 tests/track_d/run_shared_voice_windows.py --a-root ../a --c-root ../c --scenario $Scenario --report $report
    if ($LASTEXITCODE) {throw "Inspect report before continuing"}
    $result = Get-Content $report -Raw -Encoding UTF8 | ConvertFrom-Json
    if (!$result.passed -or !$result.disk_verified -or !$result.host_closed_cleanly) {throw "Unverified"}
    $result | Select-Object scenario,passed,save_starts,disk_verified,host_closed_cleanly
}
Invoke-SkyGlideVoiceCase correction
Invoke-SkyGlideVoiceCase cancel
Invoke-SkyGlideVoiceCase stop-before
Invoke-SkyGlideVoiceCase stop-after
if ((Get-ChildItem $out -Filter "*.json").Count -ne 4) {throw "Missing evidence"}
$archive = "$work\SkyGlide-voice-results.zip"
Compress-Archive -Path "$out\*.json" -DestinationPath $archive
Get-FileHash $archive -Algorithm SHA256
Invoke-Item $work
```

Review and return the four JSON reports only. This is a manually armed fixture with local review. It does not test full duplex or a B-derived skill.
