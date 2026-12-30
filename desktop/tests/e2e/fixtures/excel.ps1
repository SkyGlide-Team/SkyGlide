param([Parameter(Mandatory = $true)][long]$Window, [Parameter(Mandatory = $true)][string]$Do, [string]$File = '')
# Test helper: works on the one Excel that owns the given window, never on another one. ASCII only.
$ErrorActionPreference = 'Stop'
Add-Type @'
using System; using System.Runtime.InteropServices; using System.Text;
public static class XlTest {
  delegate bool P(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, P p, IntPtr l);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("oleacc.dll")] static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid g, [MarshalAs(UnmanagedType.IDispatch)] out object o);
  public static object Get(IntPtr top) {
    IntPtr f = IntPtr.Zero;
    EnumChildWindows(top, (h, l) => { var s = new StringBuilder(99); GetClassName(h, s, 99); if (s.ToString() == "EXCEL7") { f = h; return false; } return true; }, IntPtr.Zero);
    var g = new Guid("00020400-0000-0000-C000-000000000046"); object o; Marshal.ThrowExceptionForHR(AccessibleObjectFromWindow(f, 0xFFFFFFF0, ref g, out o)); return o;
  }
}
'@
$w = [XlTest]::Get([IntPtr]$Window)
switch ($Do) {
  'open' { [void]$w.Application.Workbooks.Open($File) }
  'close' { $w.Parent.Close($false) }
  'quit' { $app = $w.Application; $app.DisplayAlerts = $false; foreach ($b in @($app.Workbooks)) { $b.Close($false) }; $app.Quit() }
}
