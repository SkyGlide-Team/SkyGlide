param([Parameter(Mandatory = $true)][string]$Request)
# Opens one Start menu entry. The id was taken from Get-StartApps by the caller.
. (Join-Path $PSScriptRoot 'common.ps1')
try {
  $r = Read-Request $Request
  # The caller has just matched this id against the Start menu; listing it again takes seconds.
  if ([string]$r.id -match '["\r\n]') { throw 'bad app id' }
  $before = @(Get-TopWindows | ForEach-Object { $_.handle })
  Confirm-Step 'launch'
  Start-Process -FilePath 'explorer.exe' -ArgumentList ('"shell:AppsFolder\{0}"' -f $r.id)
  Complete-Step 'launch'
  $end = (Get-Date).AddSeconds(15)
  $new = @()
  do {
    Start-Sleep -Milliseconds 400
    $new = @(Get-TopWindows | Where-Object { $before -notcontains $_.handle })
    $match = @($new | Where-Object { $_.title.IndexOf([string]$r.name, [StringComparison]::OrdinalIgnoreCase) -ge 0 })
  } while ($match.Count -eq 0 -and (Get-Date) -lt $end)
  Send-Message @{ result = @{
    matched = @($match | ForEach-Object { @{ process = $_.process; title = $_.title } })
    opened = @($new | ForEach-Object { @{ process = $_.process; title = $_.title } })
  } }
} catch { Send-Failure $_ 'launch_failed'; exit 1 }
