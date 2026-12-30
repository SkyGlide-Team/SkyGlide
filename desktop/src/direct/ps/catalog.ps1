param([Parameter(Mandatory = $true)][string]$Request)
. (Join-Path $PSScriptRoot 'common.ps1')
try {
  $apps = @(Get-StartApps | ForEach-Object { @{ name = [string]$_.Name; id = [string]$_.AppID } })
  Send-Message @{ result = $apps }
} catch { Send-Failure $_ 'catalog_unavailable'; exit 1 }
