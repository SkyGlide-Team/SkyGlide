# Shared protocol. Keep these files ASCII: Windows PowerShell reads them as ANSI.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

function Send-Message($value) {
  [Console]::Out.WriteLine((ConvertTo-Json -InputObject $value -Compress -Depth 5))
  [Console]::Out.Flush()
}
# Ask before an action. Anything but "go" ends the script without doing it.
function Confirm-Step([string]$name) {
  Send-Message @{ gate = $name }
  if ([Console]::In.ReadLine() -ne 'go') { throw "SG_STOP:$name" }
}
function Complete-Step([string]$name) { Send-Message @{ done = $name } }
function Send-Failure($record, [string]$code) {
  $text = [string]$record.Exception.Message
  if ($text.StartsWith('SG_STOP:')) { Send-Message @{ stopped = $text.Substring(8) } }
  else { Send-Message @{ error = $code; message = $text } }
}
function Read-Request([string]$path) { Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json }

Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class SgWindows {
  delegate bool Callback(IntPtr window, IntPtr state);
  [DllImport("user32.dll")] static extern bool EnumWindows(Callback callback, IntPtr state);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr window);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr window, StringBuilder text, int max);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
  public static List<string[]> List() {
    var found = new List<string[]>();
    EnumWindows(delegate (IntPtr window, IntPtr state) {
      if (!IsWindowVisible(window)) return true;
      var text = new StringBuilder(512);
      if (GetWindowText(window, text, text.Capacity) == 0) return true;
      uint process;
      GetWindowThreadProcessId(window, out process);
      found.Add(new string[] { window.ToInt64().ToString(), process.ToString(), text.ToString() });
      return true;
    }, IntPtr.Zero);
    return found;
  }
}
'@

function Get-TopWindows {
  foreach ($w in [SgWindows]::List()) {
    $name = (Get-Process -Id ([int]$w[1]) -ErrorAction SilentlyContinue).ProcessName
    [pscustomobject]@{ handle = $w[0]; process = $name; title = $w[2] }
  }
}
# Waits for a visible window whose title contains the text.
function Wait-Window([string]$contains, [int]$seconds) {
  $end = (Get-Date).AddSeconds($seconds)
  do {
    $hit = Get-TopWindows | Where-Object { $_.title.IndexOf($contains, [StringComparison]::OrdinalIgnoreCase) -ge 0 } | Select-Object -First 1
    if ($hit) { return $hit }
    Start-Sleep -Milliseconds 300
  } while ((Get-Date) -lt $end)
  return $null
}
