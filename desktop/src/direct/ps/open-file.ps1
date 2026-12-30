param([Parameter(Mandatory = $true)][string]$Request)
# Opens a file SkyGlide just created in Paint or Notepad. Nothing else is touched.
. (Join-Path $PSScriptRoot 'common.ps1')
try {
  $r = Read-Request $Request
  if (-not (Test-Path -LiteralPath $r.file)) { throw 'file missing' }
  if ($r.app -eq 'paint') {
    $exe = Join-Path $env:LOCALAPPDATA 'Microsoft\WindowsApps\mspaint.exe'
    if (-not (Test-Path -LiteralPath $exe)) { $exe = Join-Path $env:WINDIR 'System32\mspaint.exe' }
  } elseif ($r.app -eq 'notepad') {
    $exe = Join-Path $env:WINDIR 'System32\notepad.exe'
  } else { throw 'unsupported app' }
  if (-not (Test-Path -LiteralPath $exe)) { throw 'the app launcher was not found' }
  Confirm-Step 'open'
  Start-Process -FilePath $exe -ArgumentList ('"{0}"' -f $r.file)
  Complete-Step 'open'
  $window = Wait-Window ([IO.Path]::GetFileNameWithoutExtension($r.file)) 25
  $seen = $null
  if ($window) { $seen = @{ process = $window.process; title = $window.title } }
  Send-Message @{ result = @{ window = $seen } }
} catch { Send-Failure $_ 'open_failed'; exit 1 }
