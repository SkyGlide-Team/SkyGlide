param([string]$Contains, [string]$Out, [string]$CloseUnder, [switch]$NoWordBefore, [string]$Handles, [string]$Close, [uint32]$OwnerPid)
# Independent look at one window: finds it by title and saves only that window's pixels. ASCII only.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
if ($CloseUnder) {
  # Closes only Paint windows and Word instances whose documents came from this test's folder,
  # or, when no Word was running before the test, blank documents that were never saved.
  $names = @(Get-ChildItem -LiteralPath $CloseUnder -File | ForEach-Object { $_.Name })
  foreach ($p in Get-Process mspaint -ErrorAction SilentlyContinue) {
    if ($names | Where-Object { $p.MainWindowTitle.StartsWith($_) }) { [void]$p.CloseMainWindow() }
  }
  $seen = @()
  for ($i = 0; $i -lt 6; $i++) {
    try { $w = [Runtime.InteropServices.Marshal]::GetActiveObject('Word.Application') } catch { break }
    $docs = @($w.Documents)
    $foreign = @($docs | Where-Object { -not ($names -contains $_.Name) -and ($_.Path -or -not $NoWordBefore) })
    if ($foreign.Count) { break }
    $seen += @($docs | ForEach-Object { @{ name = $_.Name; saved = [bool]$_.Path; text = ([string]$_.Content.Text).Trim() } })
    $w.Quit(0)
    [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($w); $w = $null; $docs = $null; [GC]::Collect(); [GC]::WaitForPendingFinalizers()
    Start-Sleep -Milliseconds 1200
  }
  ConvertTo-Json -Compress -Depth 4 -InputObject @{ closed = $seen }
  exit 0
}
if ($Handles -or $Close) {
  # Window handles of one process. Titles are not printed: they can be the user's own pages.
  . (Join-Path $PSScriptRoot '..\..\..\src\direct\ps\common.ps1')
  if ($Handles) { ConvertTo-Json -Compress -InputObject @(Get-TopWindows | Where-Object { $_.process -eq $Handles } | ForEach-Object { $_.handle }); exit 0 }
  Add-Type -Namespace Sg -Name Native -MemberDefinition '[DllImport("user32.dll")] public static extern bool PostMessage(System.IntPtr w, uint m, System.IntPtr a, System.IntPtr b);'
  [void][Sg.Native]::PostMessage([IntPtr][int64]$Close, 0x10, [IntPtr]::Zero, [IntPtr]::Zero); exit 0
}
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Runtime.InteropServices; using System.Text;
public static class SgShot {
  delegate bool Callback(IntPtr w, IntPtr s);
  [StructLayout(LayoutKind.Sequential)] public struct R { public int L, T, Rt, B; }
  [DllImport("user32.dll")] static extern bool EnumWindows(Callback c, IntPtr s);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr w);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr w, StringBuilder t, int m);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr w, out uint p);
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr w, out R r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr w, IntPtr dc, uint f);
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  public static string Title;
  public static IntPtr Find(string text, uint owner) {
    IntPtr hit = IntPtr.Zero;
    EnumWindows(delegate (IntPtr w, IntPtr s) {
      if (!IsWindowVisible(w)) return true;
      if (owner != 0) { uint p; GetWindowThreadProcessId(w, out p); if (p != owner) return true; }
      var t = new StringBuilder(512); GetWindowText(w, t, 512);
      if (t.ToString().IndexOf(text, StringComparison.OrdinalIgnoreCase) < 0) return true;
      hit = w; Title = t.ToString(); return false;
    }, IntPtr.Zero);
    return hit;
  }
  public static int[] Save(IntPtr w, string file) {
    SetProcessDPIAware(); R r; GetWindowRect(w, out r);
    int red = 0, wd = r.Rt - r.L, ht = r.B - r.T;
    using (var b = new Bitmap(wd, ht)) {
      using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); PrintWindow(w, dc, 2); g.ReleaseHdc(dc); }
      for (int y = 0; y < ht; y += 2) for (int x = 0; x < wd; x += 2) { var c = b.GetPixel(x, y); if (Math.Abs(c.R - 214) < 12 && Math.Abs(c.G - 32) < 12 && Math.Abs(c.B - 72) < 12) red++; }
      b.Save(file, System.Drawing.Imaging.ImageFormat.Png);
    }
    return new int[] { wd, ht, red * 4 };
  }
}
'@
$w = [SgShot]::Find($Contains, $OwnerPid)
if ($w -eq [IntPtr]::Zero) { Write-Output 'null'; exit 0 }
$p = 0; [void][SgShot]::GetWindowThreadProcessId($w, [ref]$p)
$s = [SgShot]::Save($w, $Out)
ConvertTo-Json -Compress @{ title = [SgShot]::Title; process = (Get-Process -Id $p).ProcessName; width = $s[0]; height = $s[1]; heartRedPixels = $s[2] }
