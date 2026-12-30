param([int]$FromX, [int]$FromY, [int]$ToX, [int]$ToY)
# Drags with the real mouse between two physical screen points, then puts the pointer back. ASCII only.
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
using System.Threading;
public static class SgMouse {
  public struct P { public int X, Y; }
  [DllImport("user32.dll")] static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] static extern bool GetCursorPos(out P p);
  [DllImport("user32.dll")] static extern bool SetCursorPos(int x, int y);
  [DllImport("user32.dll")] static extern void mouse_event(uint flags, int dx, int dy, uint data, System.IntPtr extra);
  public static void Drag(int x1, int y1, int x2, int y2) {
    SetProcessDPIAware(); P before; GetCursorPos(out before);
    SetCursorPos(x1, y1); Thread.Sleep(250);
    mouse_event(2, 0, 0, 0, System.IntPtr.Zero); Thread.Sleep(200);
    for (int i = 1; i <= 25; i++) { SetCursorPos(x1 + (x2 - x1) * i / 25, y1 + (y2 - y1) * i / 25); mouse_event(1, 0, 0, 0, System.IntPtr.Zero); Thread.Sleep(20); }
    Thread.Sleep(200); mouse_event(4, 0, 0, 0, System.IntPtr.Zero); Thread.Sleep(200);
    SetCursorPos(before.X, before.Y);
  }
}
'@
[SgMouse]::Drag($FromX, $FromY, $ToX, $ToY)
