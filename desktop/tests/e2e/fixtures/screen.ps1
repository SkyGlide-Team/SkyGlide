param([string]$Find, [string]$Place, [string]$Shot, [int]$X, [int]$Y, [int]$W, [int]$H, [string]$Owners, [string]$Out)
# Puts one of the test's own windows under the island, or photographs a piece of the real screen. ASCII only.
# A photograph is refused when a window that does not belong to the test would be in it.
$ErrorActionPreference = 'Stop'
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Runtime.InteropServices;
public static class SgScreen {
  [StructLayout(LayoutKind.Sequential)] public struct P { public int X, Y; }
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr w, IntPtr a, int x, int y, int cx, int cy, uint f);
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr w, int c);
  [DllImport("user32.dll")] static extern IntPtr WindowFromPoint(P p);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr w, out uint p);
  public static void Place(IntPtr w, int x, int y, int cx, int cy) {
    ShowWindow(w, 4);
    SetWindowPos(w, new IntPtr(-1), x, y, cx, cy, 0x50); SetWindowPos(w, new IntPtr(-2), x, y, cx, cy, 0x50);
  }
  delegate bool Callback(IntPtr w, IntPtr s);
  [DllImport("user32.dll")] static extern bool EnumWindows(Callback c, IntPtr s);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr w);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr w, System.Text.StringBuilder t, int m);
  public static string Find(string title) {
    string hit = "null";
    EnumWindows(delegate (IntPtr w, IntPtr s) {
      var t = new System.Text.StringBuilder(512); GetWindowText(w, t, 512); uint p;
      if (!IsWindowVisible(w) || t.ToString().IndexOf(title, StringComparison.OrdinalIgnoreCase) < 0) return true;
      GetWindowThreadProcessId(w, out p); hit = "{\"handle\":\"" + w.ToInt64() + "\",\"pid\":" + p + "}"; return false;
    }, IntPtr.Zero);
    return hit;
  }
  public static uint Owner(int x, int y) { uint p; GetWindowThreadProcessId(WindowFromPoint(new P { X = x, Y = y }), out p); return p; }
  public static void Save(int x, int y, int w, int h, string file) {
    using (var b = new Bitmap(w, h)) using (var g = Graphics.FromImage(b)) { g.CopyFromScreen(x, y, 0, 0, b.Size); b.Save(file, System.Drawing.Imaging.ImageFormat.Png); }
  }
}
'@
[void][SgScreen]::SetProcessDPIAware()
if ($Find) { [SgScreen]::Find($Find); exit 0 }
if ($Place) { [SgScreen]::Place([IntPtr][int64]$Place, $X, $Y, $W, $H); exit 0 }
$mine = @($Owners -split ',')
for ($i = 0; $i -le 8; $i++) { for ($j = 0; $j -le 8; $j++) {
  $o = [SgScreen]::Owner($X + [int](($W - 1) * $i / 8), $Y + [int](($H - 1) * $j / 8))
  if ($mine -notcontains [string]$o) { Write-Output 'foreign'; exit 0 }
} }
[SgScreen]::Save($X, $Y, $W, $H, $Out); Write-Output 'saved'
