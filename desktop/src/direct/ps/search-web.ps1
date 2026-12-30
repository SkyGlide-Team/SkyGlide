param([Parameter(Mandatory = $true)][string]$Request)
# Opens one Google results page in a new Chrome window. Only the titles of windows that
# match this search are returned; other tabs are never read. ASCII only.
. (Join-Path $PSScriptRoot 'common.ps1')
try {
  $r = Read-Request $Request
  if ([string]$r.url -notmatch "^https://www\.google\.com/search\?q=[A-Za-z0-9%._~!*'()-]+$") { throw 'not a search address' }
  $chrome = $null
  foreach ($root in 'HKCU:', 'HKLM:') {
    $key = "$root\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    if (-not $chrome -and (Test-Path $key)) { $chrome = (Get-ItemProperty $key).'(default)' }
  }
  if (-not $chrome -or -not (Test-Path -LiteralPath $chrome)) { throw 'chrome.exe was not found' }
  $arguments = @()
  if ($r.profile) { $arguments += ('--user-data-dir="{0}"' -f $r.profile), '--no-first-run', '--no-default-browser-check' }
  $arguments += '--new-window', ('"{0}"' -f $r.url)
  $before = @(Get-TopWindows | ForEach-Object { $_.handle })
  Confirm-Step 'search'
  Start-Process -FilePath $chrome -ArgumentList $arguments
  Complete-Step 'search'
  $end = (Get-Date).AddSeconds(20)
  $hit = $null
  do {
    Start-Sleep -Milliseconds 400
    $hit = Get-TopWindows | Where-Object { $before -notcontains $_.handle -and $_.process -eq 'chrome' -and
      $_.title.IndexOf([string]$r.query, [StringComparison]::OrdinalIgnoreCase) -ge 0 } | Select-Object -First 1
  } while (-not $hit -and (Get-Date) -lt $end)
  Send-Message @{ result = @{ title = $(if ($hit) { $hit.title } else { $null }) } }
} catch { Send-Failure $_ 'search_failed'; exit 1 }
