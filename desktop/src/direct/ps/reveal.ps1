param([Parameter(Mandatory = $true)][string]$Request)
# Shows one found file, selected, in File Explorer. The file itself is not opened. ASCII only.
. (Join-Path $PSScriptRoot 'common.ps1')
try {
  $r = Read-Request $Request
  if (-not (Test-Path -LiteralPath $r.file)) { throw 'the file is no longer there' }
  Confirm-Step 'reveal'
  Start-Process -FilePath 'explorer.exe' -ArgumentList ('/select,"{0}"' -f $r.file)
  Complete-Step 'reveal'
  Send-Message @{ result = @{ shown = $true } }
} catch { Send-Failure $_ 'reveal_failed'; exit 1 }
