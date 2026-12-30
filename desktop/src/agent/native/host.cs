// SkyGlide native host. C# 5 only: Windows PowerShell compiles it at start-up.
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Automation;
using Map = System.Collections.Generic.Dictionary<string, object>;

namespace SkyGlide {
  public class Fail : Exception { public string Code; public Fail(string code, string text) : base(text) { Code = code; } }

  static class Native {
    public delegate bool EnumProc(IntPtr w, IntPtr s);
    public delegate IntPtr HookProc(int code, IntPtr w, IntPtr l);
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int L, T, R, B; }
    [StructLayout(LayoutKind.Sequential)] public struct Pt { public int X, Y; }
    [StructLayout(LayoutKind.Sequential)] public struct MouseInput { public int dx, dy; public int data; public uint flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct KeyInput { public ushort vk, scan; public uint flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Explicit)] public struct Union { [FieldOffset(0)] public MouseInput mouse; [FieldOffset(0)] public KeyInput key; }
    [StructLayout(LayoutKind.Sequential)] public struct Input { public uint type; public Union u; }
    [StructLayout(LayoutKind.Sequential)] public struct MouseHook { public Pt pt; public uint data, flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct KeyHook { public uint vk, scan, flags, time; public IntPtr extra; }
    [StructLayout(LayoutKind.Sequential)] public struct Msg { public IntPtr w; public uint m; public IntPtr a, b; public uint t; public Pt p; }
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc c, IntPtr s);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr w);
    [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr w);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr w);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr w, StringBuilder t, int m);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr w, StringBuilder t, int m);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr w, out uint p);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr w, out Rect r);
    [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr w, int a, out Rect r, int size);
    [DllImport("dwmapi.dll", EntryPoint = "DwmGetWindowAttribute")] public static extern int DwmGetInt(IntPtr w, int a, out int v, int size);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr w);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr w);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr w, int c);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr w, uint c);
    [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr w, uint f);
    [DllImport("user32.dll", EntryPoint = "GetWindowLongW")] public static extern int GetWindowLong(IntPtr w, int i);
    [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(Pt p);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out Pt p);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll", SetLastError = true)] public static extern uint SendInput(uint n, Input[] i, int size);
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint a, uint b, bool on);
    [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int k);
    [DllImport("user32.dll")] public static extern short GetKeyState(int k);
    [DllImport("user32.dll")] public static extern IntPtr GetKeyboardLayout(uint thread);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int ToUnicodeEx(uint vk, uint scan, byte[] state, StringBuilder o, int n, uint flags, IntPtr layout);
    [DllImport("user32.dll")] public static extern IntPtr SetWindowsHookEx(int id, HookProc p, IntPtr mod, uint thread);
    [DllImport("user32.dll")] public static extern bool UnhookWindowsHookEx(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr CallNextHookEx(IntPtr h, int c, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern int GetMessage(out Msg m, IntPtr w, uint a, uint b);
    [DllImport("user32.dll")] public static extern bool PostThreadMessage(uint t, uint m, IntPtr a, IntPtr b);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr GetModuleHandle(string n);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr c);
    [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr c);
    [StructLayout(LayoutKind.Sequential)] public struct GuiInfo { public int size, flags; public IntPtr active, focus, capture, menu, move, caret; public Rect box; }
    [DllImport("user32.dll")] public static extern bool GetGUIThreadInfo(uint thread, ref GuiInfo i);
    [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
    public static void Dpi() { try { SetThreadDpiAwarenessContext(new IntPtr(-4)); } catch { } }
  }

  /** One observed control. Rect is in physical screen pixels. */
  class Seen { public AutomationElement El; public Rectangle Box; public string Name, Role, Id; public bool Password; }

  public static class Host {
    static readonly object outLock = new object();
    static readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 64 };
    static TextWriter stdout;
    static volatile bool cancelled;
    static HashSet<uint> ignored = new HashSet<uint>();
    static Dictionary<int, Seen> seen = new Dictionary<int, Seen>();

    public static void Send(object o) { lock (outLock) { stdout.WriteLine(json.Serialize(o)); stdout.Flush(); } }

    public static void Run() {
      try { Native.SetProcessDpiAwarenessContext(new IntPtr(-4)); } catch { }
      stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false));
      var stdin = new StreamReader(Console.OpenStandardInput(), new UTF8Encoding(false));
      var work = new BlockingCollection<Map>();
      var worker = new Thread(delegate () { Native.Dpi(); foreach (var m in work.GetConsumingEnumerable()) Handle(m); });
      worker.SetApartmentState(ApartmentState.MTA); worker.IsBackground = true; worker.Start();
      Send(new Map { { "ready", true } });
      string line;
      while ((line = stdin.ReadLine()) != null) {
        if (line.Length == 0) continue;
        Map m;
        try { m = json.Deserialize<Map>(line); } catch { continue; }
        // Read here, not in the queue, so a stop reaches typing or a drag already in progress.
        if (Str(m, "cmd") == "cancel") { cancelled = true; continue; }
        cancelled = false;
        work.Add(m);
      }
      Recorder.Stop();
      Environment.Exit(0); // the app has gone: leave nothing behind
    }

    static void Handle(Map m) {
      object id; m.TryGetValue("id", out id);
      try { Send(new Map { { "id", id }, { "result", Dispatch(m) } }); }
      catch (Fail e) { Send(new Map { { "id", id }, { "error", e.Code }, { "message", e.Message } }); }
      catch (ElementNotAvailableException) { Send(new Map { { "id", id }, { "error", "target_gone" }, { "message", "The control is no longer there" } }); }
      catch (Exception e) { Send(new Map { { "id", id }, { "error", "native_error" }, { "message", e.GetType().Name + ": " + e.Message } }); }
    }

    static object Dispatch(Map m) {
      if (m.ContainsKey("ignore")) ignored = new HashSet<uint>(((System.Collections.IEnumerable)m["ignore"]).Cast<object>().Select(x => Convert.ToUInt32(x)));
      switch (Str(m, "cmd")) {
        case "ping": return true;
        case "windows": return Windows().Where(w => !ignored.Contains(w.Pid)).Take(30).Select(w => w.ToMap()).ToList();
        case "observe": return Observe(m);
        case "focus": return Focus(new IntPtr(Long(m, "window")));
        case "click": return Click(m);
        case "type": return Type(m);
        case "key": Guard(m); Keys(Str(m, "keys")); return true;
        case "scroll": return Scroll(m);
        case "drag": return Drag(m);
        case "read": return Read(Get(m));
        case "excel-books": try { return Sheets.Books(Windows().Where(w => w.Class == "XLMAIN" && !ignored.Contains(w.Pid)).Select(w => w.H)); } finally { Sheets.Release(); }
        case "excel-grid": try { return Sheets.Grid(new IntPtr(Long(m, "window"))); } finally { Sheets.Release(); }
        case "excel-read": try { return Sheets.Read(m); } finally { Sheets.Release(); }
        case "excel-select": Check(); try { return Sheets.Select(m); } finally { Sheets.Release(); }
        case "excel-write": Check(); try { return Sheets.Write(m); } finally { Sheets.Release(); }
        case "start": Process.Start(new ProcessStartInfo(Str(m, "file"), Str(m, "arguments") ?? "") { UseShellExecute = true }); return true;
        case "record": Recorder.Start(Str(m, "dir"), Int(m, "frames", 1) == 1); return true;
        case "record-pause": Recorder.Paused = Int(m, "on", 1) == 1; return true;
        case "record-stop": Recorder.Stop(); return true;
      }
      throw new Fail("unknown_command", Str(m, "cmd"));
    }

    // ---- helpers ------------------------------------------------------------------------
    public static string Str(Map m, string k) { object v; return m.TryGetValue(k, out v) && v != null ? Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture) : null; }
    static int Int(Map m, string k, int d) { object v; return m.TryGetValue(k, out v) && v != null ? Convert.ToInt32(v) : d; }
    static long Long(Map m, string k) { object v; return m.TryGetValue(k, out v) && v != null ? Convert.ToInt64(v) : 0; }
    static void Check() { if (cancelled) throw new Fail("cancelled", "Stopped"); }
    static void Pause(int ms) { for (int t = 0; t < ms; t += 15) { Check(); Thread.Sleep(Math.Min(15, ms - t)); } }
    public static string Cut(string s, int n) { return s == null ? "" : s.Length > n ? s.Substring(0, n) + "\u2026" : s; }

    // ---- windows ------------------------------------------------------------------------
    public class Win {
      public IntPtr H; public uint Pid; public string Title, Class, Process, App; public Rectangle Box; public bool Min;
      public Map ToMap() { return new Map { { "window", H.ToInt64() }, { "pid", Pid }, { "process", Process }, { "app", App }, { "title", Cut(Title, 160) }, { "minimized", Min }, { "box", new[] { Box.X, Box.Y, Box.Width, Box.Height } } }; }
    }
    static readonly Dictionary<uint, string[]> names = new Dictionary<uint, string[]>();
    static string[] Names(uint pid) {
      lock (names) {
        string[] n;
        if (names.TryGetValue(pid, out n)) return n;
        string process = "", app = "";
        try { using (var p = Process.GetProcessById((int)pid)) { process = p.ProcessName; app = process; try { app = p.MainModule.FileVersionInfo.FileDescription; } catch { } } } catch { }
        n = new[] { process, string.IsNullOrWhiteSpace(app) ? process : app.Trim() };
        names[pid] = n;
        return n;
      }
    }
    static Rectangle Frame(IntPtr h) {
      Native.Rect r;
      if (Native.DwmGetWindowAttribute(h, 9, out r, 16) != 0 || r.R <= r.L) Native.GetWindowRect(h, out r);
      return Rectangle.FromLTRB(r.L, r.T, r.R, r.B);
    }
    static string Text(IntPtr h) { var t = new StringBuilder(512); Native.GetWindowText(h, t, 512); return t.ToString(); }
    static string Class(IntPtr h) { var t = new StringBuilder(256); Native.GetClassName(h, t, 256); return t.ToString(); }
    public static Win Describe(IntPtr h) {
      uint pid; Native.GetWindowThreadProcessId(h, out pid);
      var n = Names(pid);
      return new Win { H = h, Pid = pid, Title = Text(h), Class = Class(h), Process = n[0], App = n[1], Box = Frame(h), Min = Native.IsIconic(h) };
    }
    static bool Shown(IntPtr h) {
      if (!Native.IsWindowVisible(h)) return false;
      int cloaked; return Native.DwmGetInt(h, 14, out cloaked, 4) != 0 || cloaked == 0;
    }
    /** Titled application windows, front to back. */
    public static List<Win> Windows() {
      var list = new List<Win>();
      Native.EnumWindows(delegate (IntPtr h, IntPtr s) {
        if (!Shown(h)) return true;
        bool tool = (Native.GetWindowLong(h, -20) & 0x80) != 0;
        if (tool) return true;
        var w = Describe(h);
        if (w.Title.Length > 0 && w.Class != "Progman" && (w.Min || (w.Box.Width > 60 && w.Box.Height > 40))) list.Add(w);
        return true;
      }, IntPtr.Zero);
      return list;
    }
    /** The window the user is working in: the foreground one, or the one behind SkyGlide. */
    static Win Current() {
      var fg = Native.GetAncestor(Native.GetForegroundWindow(), 2);
      if (fg != IntPtr.Zero && Shown(fg)) {
        var w = Describe(fg);
        if (!ignored.Contains(w.Pid) && w.Class != "Shell_TrayWnd" && w.Class != "Progman" && w.Class != "WorkerW" && w.Box.Width > 20) return w;
        if (w.Class == "Progman" || w.Class == "WorkerW") return w;
      }
      return Windows().FirstOrDefault(w => !ignored.Contains(w.Pid) && !w.Min);
    }
    static bool Focus(IntPtr h) {
      if (!Native.IsWindow(h)) throw new Fail("window_gone", "That window was closed");
      if (Native.IsIconic(h)) Native.ShowWindow(h, 9);
      for (int i = 0; i < 4; i++) {
        if (Native.GetForegroundWindow() == h) return true;
        uint dummy, me = Native.GetCurrentThreadId(), other = Native.GetWindowThreadProcessId(Native.GetForegroundWindow(), out dummy);
        // Windows lets a program hand over the foreground only right after input, so send a key with no meaning.
        Press(0xE8, false); Press(0xE8, true);
        bool joined = other != 0 && other != me && Native.AttachThreadInput(me, other, true);
        Native.BringWindowToTop(h); Native.SetForegroundWindow(h);
        if (joined) Native.AttachThreadInput(me, other, false);
        Pause(120);
      }
      if (Native.GetForegroundWindow() == h) return true;
      throw new Fail("focus_failed", "Windows did not bring that window to the front");
    }
    static uint PidOf(IntPtr h) { uint p; Native.GetWindowThreadProcessId(h, out p); return p; }
    /** Input may only ever go to the window the decision was made about. */
    static void Guard(Map m) {
      Check();
      var target = new IntPtr(Long(m, "window"));
      if (target == IntPtr.Zero) return;
      if (!Native.IsWindow(target)) throw new Fail("window_gone", "That window was closed");
      var fg = Native.GetForegroundWindow();
      if (fg == target || (PidOf(fg) == PidOf(target) && !ignored.Contains(PidOf(fg)))) return;
      Focus(target);
    }

    // ---- seeing -------------------------------------------------------------------------
    static readonly ControlType[] useful = { ControlType.Button, ControlType.Edit, ControlType.ComboBox, ControlType.CheckBox, ControlType.RadioButton, ControlType.Hyperlink, ControlType.ListItem,
      ControlType.MenuItem, ControlType.TabItem, ControlType.TreeItem, ControlType.DataItem, ControlType.Slider, ControlType.Spinner, ControlType.SplitButton, ControlType.Document, ControlType.HeaderItem };
    static CacheRequest Cache() {
      var c = new CacheRequest { AutomationElementMode = AutomationElementMode.Full, TreeFilter = Automation.ControlViewCondition };
      foreach (var p in new AutomationProperty[] { AutomationElement.NameProperty, AutomationElement.ControlTypeProperty, AutomationElement.AutomationIdProperty, AutomationElement.BoundingRectangleProperty, AutomationElement.IsEnabledProperty,
        AutomationElement.IsOffscreenProperty, AutomationElement.HasKeyboardFocusProperty, AutomationElement.IsPasswordProperty, AutomationElement.ClassNameProperty, ValuePattern.ValueProperty, TogglePattern.ToggleStateProperty,
        SelectionItemPattern.IsSelectedProperty, ExpandCollapsePattern.ExpandCollapseStateProperty }) c.Add(p);
      return c;
    }
    static object Cached(AutomationElement e, AutomationProperty p) { var v = e.GetCachedPropertyValue(p, true); return v == AutomationElement.NotSupported ? null : v; }
    static string Role(ControlType t) { return t.ProgrammaticName.Substring(t.ProgrammaticName.IndexOf('.') + 1); }
    static Rectangle Box(System.Windows.Rect r) {
      if (r.IsEmpty || double.IsInfinity(r.Width) || double.IsNaN(r.X)) return Rectangle.Empty;
      return new Rectangle((int)r.X, (int)r.Y, (int)r.Width, (int)r.Height);
    }
    static string DocumentText(AutomationElement e, int max) {
      try { object p; if (e.TryGetCurrentPattern(TextPattern.Pattern, out p)) return ((TextPattern)p).DocumentRange.GetText(max); } catch (Exception) { }
      return null;
    }

    static object Observe(Map m) {
      long wanted = Long(m, "window");
      var w = wanted != 0 && Native.IsWindow(new IntPtr(wanted)) ? Describe(new IntPtr(wanted)) : Current();
      var others = Windows().Where(x => !ignored.Contains(x.Pid) && (w == null || x.H != w.H)).Take(12).Select(x => x.ToMap()).ToList();
      if (w == null) { seen.Clear(); return new Map { { "window", null }, { "windows", others }, { "elements", new object[0] } }; }
      bool desktop = w.Class == "Progman" || w.Class == "WorkerW";
      if (Int(m, "bare", 0) == 1) return new Map { { "window", w.ToMap() }, { "desktop", desktop }, { "windows", others }, { "elements", new object[0] }, { "area", new[] { w.Box.X, w.Box.Y, w.Box.Width, w.Box.Height } } };
      // Menus and drop-downs are separate top-level windows of the same program.
      var roots = new List<Win> { w };
      Native.EnumWindows(delegate (IntPtr h, IntPtr s) {
        if (h == w.H || roots.Count > 5 || PidOf(h) != w.Pid || !Shown(h)) return true;
        var x = Describe(h);
        if (x.Box.Width < 12 || x.Box.Height < 12) return true;
        if (x.Class == "#32768" || Native.GetWindow(h, 4) == w.H || (x.Title.Length == 0 && x.Box.IntersectsWith(Rectangle.Inflate(w.Box, 40, 40)))) roots.Insert(1, x);
        return true;
      }, IntPtr.Zero);

      int max = Int(m, "max", 220);
      var found = new List<Seen>(); var rows = new List<Map>(); bool slow = false;
      var task = Task.Factory.StartNew(delegate () { Native.Dpi(); foreach (var r in roots) Collect(r, found, rows); }, TaskCreationOptions.LongRunning);
      try { slow = !task.Wait(Int(m, "timeout", 7000)); } catch (AggregateException) { }
      List<Map> kept;
      lock (rows) { kept = rows.ToList(); }
      int total = kept.Count;
      if (total > max) { // keep the usable controls first, but in their own order
        var chosen = new HashSet<Map>(kept.OrderBy(r => (int)r["rank"]).Take(max));
        kept = kept.Where(r => chosen.Contains(r)).ToList();
      }
      var next = new Dictionary<int, Seen>(); int n = 1;
      foreach (var r in kept) { next[n] = found[(int)r["at"]]; r.Remove("at"); r.Remove("rank"); r["id"] = n++; }
      seen = next;
      var result = new Map { { "window", w.ToMap() }, { "desktop", desktop }, { "windows", others }, { "elements", kept }, { "more", Math.Max(0, total - kept.Count) }, { "slow", slow } };
      if (Int(m, "shot", 0) == 1) {
        var area = w.Box;
        foreach (var r in roots.Skip(1)) area = Rectangle.Union(area, r.Box);
        area = Rectangle.Intersect(area, new Rectangle(Native.GetSystemMetrics(76), Native.GetSystemMetrics(77), Native.GetSystemMetrics(78), Native.GetSystemMetrics(79)));
        if (area.Width > 0 && area.Height > 0) {
          result["shot"] = Convert.ToBase64String(Capture(area, Int(m, "width", 1280)));
          result["area"] = new[] { area.X, area.Y, area.Width, area.Height };
        }
      }
      if (!result.ContainsKey("area")) result["area"] = new[] { w.Box.X, w.Box.Y, w.Box.Width, w.Box.Height };
      return result;
    }
    static void Collect(Win root, List<Seen> found, List<Map> rows) {
      AutomationElementCollection all;
      using (Cache().Activate()) all = AutomationElement.FromHandle(root.H).FindAll(TreeScope.Descendants, new PropertyCondition(AutomationElement.IsOffscreenProperty, false));
      string lastName = null; Rectangle lastBox = Rectangle.Empty;
      foreach (AutomationElement e in all) {
        try {
          var type = e.Cached.ControlType;
          bool main = useful.Contains(type);
          string name = (e.Cached.Name ?? "").Trim();
          bool side = name.Length > 0 && (type == ControlType.Text || type == ControlType.Image || type == ControlType.Custom || type == ControlType.Group || type == ControlType.Pane || type == ControlType.Header);
          if (!main && !side) continue;
          var box = Box(e.Cached.BoundingRectangle);
          if (box.Width < 3 || box.Height < 3 || !box.IntersectsWith(root.Box)) continue;
          if (side && name == lastName && lastBox.IntersectsWith(box)) continue; // the label inside a control already listed
          bool password = e.Cached.IsPassword;
          string value = password ? "" : Cached(e, ValuePattern.ValueProperty) as string;
          if (type == ControlType.Document && string.IsNullOrEmpty(value)) value = DocumentText(e, 1500);
          bool cell = type == ControlType.DataItem || type == ControlType.Custom;
          bool focus = e.Cached.HasKeyboardFocus;
          var state = new List<string>();
          if (focus) state.Add("focused");
          if (!e.Cached.IsEnabled) state.Add("disabled");
          if (password) state.Add("password");
          if (Equals(Cached(e, SelectionItemPattern.IsSelectedProperty), true)) state.Add("selected");
          var toggle = Cached(e, TogglePattern.ToggleStateProperty);
          if (toggle is ToggleState) state.Add((ToggleState)toggle == ToggleState.On ? "on" : "off");
          var open = Cached(e, ExpandCollapsePattern.ExpandCollapseStateProperty);
          if (open is ExpandCollapseState && (ExpandCollapseState)open == ExpandCollapseState.Expanded) state.Add("expanded");
          var row = new Map { { "role", Role(type) }, { "name", Cut(name, 120) }, { "box", new[] { box.X, box.Y, box.Width, box.Height } } };
          if (!string.IsNullOrEmpty(value) && value != name) row["value"] = Cut(value.Trim(), type == ControlType.Document ? 1500 : 200);
          if (!string.IsNullOrEmpty(e.Cached.AutomationId)) row["key"] = Cut(e.Cached.AutomationId, 60);
          if (state.Count > 0) row["state"] = string.Join(",", state);
          // Empty grid cells are the least informative rows, so they are the first to go.
          row["rank"] = focus ? 0 : side ? 3 : cell && !row.ContainsKey("value") ? 4 : name.Length == 0 && !row.ContainsKey("value") ? 2 : 1;
          lock (rows) { row["at"] = found.Count; found.Add(new Seen { El = e, Box = box, Name = name, Role = Role(type), Id = e.Cached.AutomationId, Password = password }); rows.Add(row); }
          lastName = name; lastBox = box;
        } catch (ElementNotAvailableException) { }
      }
    }
    public static byte[] Capture(Rectangle area, int width) {
      using (var full = new Bitmap(area.Width, area.Height, PixelFormat.Format24bppRgb)) {
        using (var g = Graphics.FromImage(full)) g.CopyFromScreen(area.Location, Point.Empty, area.Size);
        double k = Math.Min(1.0, (double)width / Math.Max(area.Width, area.Height));
        using (var small = new Bitmap(Math.Max(1, (int)(area.Width * k)), Math.Max(1, (int)(area.Height * k)), PixelFormat.Format24bppRgb)) {
          using (var g = Graphics.FromImage(small)) { g.InterpolationMode = System.Drawing.Drawing2D.InterpolationMode.HighQualityBicubic; g.DrawImage(full, 0, 0, small.Width, small.Height); }
          using (var s = new MemoryStream()) {
            var codec = ImageCodecInfo.GetImageEncoders().First(c => c.MimeType == "image/jpeg");
            var q = new EncoderParameters(1); q.Param[0] = new EncoderParameter(System.Drawing.Imaging.Encoder.Quality, 75L);
            small.Save(s, codec, q); return s.ToArray();
          }
        }
      }
    }

    // ---- acting -------------------------------------------------------------------------
    static Seen Get(Map m) {
      Seen s; if (!seen.TryGetValue(Int(m, "element", 0), out s)) throw new Fail("target_unknown", "No such element in the latest observation");
      return s;
    }
    static string Read(Seen s) {
      if (s.El.Current.IsPassword) throw new Fail("password_field", "Password fields are never read");
      object p;
      if (s.El.TryGetCurrentPattern(ValuePattern.Pattern, out p)) { var v = ((ValuePattern)p).Current.Value; if (!string.IsNullOrEmpty(v)) return Cut(v, 6000); }
      return DocumentText(s.El, 6000) ?? s.El.Current.Name;
    }
    static Native.Pt Spot(Map m) {
      if (Int(m, "element", 0) == 0) return new Native.Pt { X = Int(m, "x", 0), Y = Int(m, "y", 0) };
      var s = Get(m);
      if (!s.El.Current.IsEnabled) throw new Fail("target_disabled", "\"" + s.Name + "\" is disabled");
      if (s.El.Current.IsOffscreen) { object p; if (s.El.TryGetCurrentPattern(ScrollItemPattern.Pattern, out p)) { ((ScrollItemPattern)p).ScrollIntoView(); Pause(200); } }
      var box = Box(s.El.Current.BoundingRectangle);
      if (box.IsEmpty || box.Width < 1) throw new Fail("target_gone", "\"" + s.Name + "\" is no longer visible");
      return new Native.Pt { X = box.X + box.Width / 2, Y = box.Y + box.Height / 2 };
    }
    static void Mouse(uint flags, int data) {
      var i = new Native.Input[1]; i[0].type = 0; i[0].u.mouse.flags = flags; i[0].u.mouse.data = data;
      if (Native.SendInput(1, i, Marshal.SizeOf(typeof(Native.Input))) == 0) throw new Fail("input_refused", "Windows refused the input. The window may be running as administrator.");
    }
    static void MoveTo(Native.Pt to, int ms) {
      Native.Pt from; Native.GetCursorPos(out from);
      int steps = Math.Max(1, ms / 12);
      for (int i = 1; i <= steps; i++) { Check(); double k = (double)i / steps; k = k * k * (3 - 2 * k); Native.SetCursorPos((int)(from.X + (to.X - from.X) * k), (int)(from.Y + (to.Y - from.Y) * k)); Thread.Sleep(12); }
      Native.SetCursorPos(to.X, to.Y); Mouse(1, 0);
    }
    /** Refuses a point covered by another program, so a click cannot land in the wrong place. */
    static void Reach(Map m, Native.Pt at) {
      Guard(m);
      var target = new IntPtr(Long(m, "window"));
      if (target == IntPtr.Zero) return;
      var there = Native.GetAncestor(Native.WindowFromPoint(at), 2);
      if (there == target || PidOf(there) == PidOf(target)) return;
      Focus(target);
      there = Native.GetAncestor(Native.WindowFromPoint(at), 2);
      if (there != target && PidOf(there) != PidOf(target)) throw new Fail("target_covered", "Another window covers that place: " + Describe(there).App);
    }
    static object Click(Map m) {
      var at = Spot(m); Reach(m, at); at = Spot(m);
      MoveTo(at, 180); Pause(40);
      uint down = 2, up = 4; if (Str(m, "button") == "right") { down = 8; up = 16; }
      int n = Math.Max(1, Math.Min(3, Int(m, "count", 1)));
      for (int i = 0; i < n; i++) { Check(); Mouse(down, 0); Thread.Sleep(25); Mouse(up, 0); Thread.Sleep(45); }
      return new Map { { "x", at.X }, { "y", at.Y } };
    }
    static object Scroll(Map m) {
      var at = Spot(m); Reach(m, at); MoveTo(at, 90);
      int by = Int(m, "amount", 3), sign = Math.Sign(by); bool side = Str(m, "axis") == "x";
      for (int i = 0; i < Math.Min(30, Math.Abs(by)); i++) { Check(); Mouse(side ? 0x1000u : 0x800u, 120 * sign); Thread.Sleep(20); }
      return true;
    }
    static object Drag(Map m) {
      var points = ((System.Collections.IEnumerable)m["points"]).Cast<object>().Select(p => ((System.Collections.IEnumerable)p).Cast<object>().Select(v => Convert.ToInt32(v)).ToArray()).ToList();
      if (points.Count < 2) throw new Fail("bad_action", "A drag needs two points");
      Reach(m, new Native.Pt { X = points[0][0], Y = points[0][1] });
      MoveTo(new Native.Pt { X = points[0][0], Y = points[0][1] }, 150); Pause(50);
      Mouse(2, 0);
      try {
        Thread.Sleep(50);
        for (int i = 1; i < points.Count; i++) {
          int ax = points[i - 1][0], ay = points[i - 1][1], bx = points[i][0], by = points[i][1];
          int steps = Math.Max(1, (int)(Math.Sqrt((bx - ax) * (bx - ax) + (by - ay) * (by - ay)) / 12));
          for (int k = 1; k <= steps; k++) { Check(); Native.SetCursorPos(ax + (bx - ax) * k / steps, ay + (by - ay) * k / steps); Mouse(1, 0); Thread.Sleep(5); }
        }
        Thread.Sleep(60);
      } finally { Mouse(4, 0); } // the button is always released, also on a stop
      return true;
    }

    static void Press(ushort vk, bool up) {
      var i = new Native.Input[1]; i[0].type = 1; i[0].u.key.vk = vk;
      bool extended = (vk >= 0x21 && vk <= 0x28) || vk == 0x2D || vk == 0x2E || vk == 0x5B;
      i[0].u.key.flags = (up ? 2u : 0u) | (extended ? 1u : 0u);
      Native.SendInput(1, i, Marshal.SizeOf(typeof(Native.Input)));
    }
    static void Letter(char c) {
      var i = new Native.Input[2];
      i[0].type = 1; i[0].u.key.scan = c; i[0].u.key.flags = 4;
      i[1].type = 1; i[1].u.key.scan = c; i[1].u.key.flags = 6;
      if (Native.SendInput(2, i, Marshal.SizeOf(typeof(Native.Input))) == 0) throw new Fail("input_refused", "Windows refused the input. The window may be running as administrator.");
    }
    static readonly Dictionary<string, ushort> codes = new Dictionary<string, ushort> {
      { "ctrl", 0x11 }, { "control", 0x11 }, { "shift", 0x10 }, { "alt", 0x12 }, { "win", 0x5B }, { "enter", 0x0D }, { "return", 0x0D }, { "tab", 9 }, { "esc", 0x1B }, { "escape", 0x1B }, { "space", 0x20 },
      { "backspace", 8 }, { "delete", 0x2E }, { "del", 0x2E }, { "insert", 0x2D }, { "home", 0x24 }, { "end", 0x23 }, { "pageup", 0x21 }, { "pagedown", 0x22 }, { "left", 0x25 }, { "up", 0x26 }, { "right", 0x27 }, { "down", 0x28 },
      { "plus", 0xBB }, { "=", 0xBB }, { "-", 0xBD }, { ",", 0xBC }, { ".", 0xBE }, { ";", 0xBA }, { "/", 0xBF }, { "`", 0xC0 }, { "[", 0xDB }, { "\\", 0xDC }, { "]", 0xDD }, { "'", 0xDE }, { "apps", 0x5D } };
    static ushort Code(string k) {
      ushort v; int f;
      if (codes.TryGetValue(k, out v)) return v;
      if (k.Length == 1 && ((k[0] >= 'a' && k[0] <= 'z') || (k[0] >= '0' && k[0] <= '9'))) return (ushort)char.ToUpperInvariant(k[0]);
      if (k.Length > 1 && k[0] == 'f' && int.TryParse(k.Substring(1), out f) && f >= 1 && f <= 24) return (ushort)(0x6F + f);
      throw new Fail("bad_action", "Unknown key: " + k);
    }
    static void Keys(string combo) {
      var keys = combo.ToLowerInvariant().Split(new[] { '+' }, StringSplitOptions.RemoveEmptyEntries).Select(k => Code(k.Trim())).ToList();
      if (keys.Count == 0) throw new Fail("bad_action", "No key was given");
      var held = new Stack<ushort>();
      try { foreach (var k in keys) { Press(k, false); held.Push(k); Thread.Sleep(15); } } finally { while (held.Count > 0) { Press(held.Pop(), true); Thread.Sleep(8); } }
    }
    static bool OnGrid(IntPtr child) { return Sheets.ClassOf(child).StartsWith("EXCEL") || Sheets.ClassOf(Native.GetParent(child)).StartsWith("EXCEL"); }
    /** The cursor is in a worksheet cell. Known from the focused window itself, because Excel's accessibility tree can stall. */
    static bool InCells() {
      var top = Native.GetForegroundWindow(); if (!Sheets.IsMain(top)) return false;
      uint pid; var i = new Native.GuiInfo(); i.size = Marshal.SizeOf(typeof(Native.GuiInfo));
      return Native.GetGUIThreadInfo(Native.GetWindowThreadProcessId(top, out pid), ref i) && i.focus != IntPtr.Zero && OnGrid(i.focus);
    }
    static object Type(Map m) {
      if (Int(m, "element", 0) != 0) {
        var s = Get(m);
        if (s.Password || s.El.Current.IsPassword) throw new Fail("password_field", "SkyGlide never types into password fields");
        if (!s.El.Current.HasKeyboardFocus) { m["count"] = 1; Click(m); Pause(120); }
      }
      Guard(m);
      if (!InCells()) try { var f = AutomationElement.FocusedElement; if (f != null && f.Current.IsPassword) throw new Fail("password_field", "SkyGlide never types into password fields"); } catch (ElementNotAvailableException) { }
      if (Int(m, "clear", 0) == 1) { Keys("ctrl+a"); Pause(40); Keys("delete"); Pause(40); }
      string text = (Str(m, "text") ?? "").Replace("\r\n", "\n");
      for (int i = 0; i < text.Length; i++) {
        if (i % 12 == 0) Guard(m); // a window that steals the focus must not receive the rest
        Check();
        if (text[i] == '\n') Keys("enter"); else if (text[i] == '\t') Keys("tab"); else Letter(text[i]);
        Thread.Sleep(6);
      }
      if (Int(m, "enter", 0) == 1) { Pause(60); Keys("enter"); }
      return true;
    }

    // ---- watching a demonstration --------------------------------------------------------
    static class Recorder {
      class Note { public string Kind; public Native.Pt At, To; public List<int[]> Path; public long T; public string Text; public int Button; public Info Over; public Info Focus; public IntPtr Top; public bool Grid; public long Moved; }
      public class Info { public Map Data; public Rectangle Box; public long T; public bool Password; public AutomationElement El; public IntPtr Window; }
      public static volatile bool Paused;
      static volatile bool on; static string dir; static bool frames; static int shots; static uint hookThread;
      static BlockingCollection<Note> queue; static volatile Info hover, focus;
      static Native.HookProc mouseProc, keyProc; // kept alive for as long as the hooks exist
      static Native.Pt downAt; static long downT; static List<int[]> path; static Info downOver; static int downButton;
      static long Now() { return (long)(DateTime.UtcNow - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalMilliseconds; }

      public static void Start(string folder, bool withFrames) {
        if (on) throw new Fail("already_recording", "Already recording");
        dir = folder; frames = withFrames; shots = 0; Paused = false; hover = null; focus = null; queue = new BlockingCollection<Note>(); on = true;
        moved = 0; marks.Clear(); lock (sheets) sheets.Clear(); gridDone.Reset();
        Spawn(Watch); Spawn(Write); Spawn(WatchCells);
        var ready = new ManualResetEvent(false);
        Spawn(delegate () {
          hookThread = Native.GetCurrentThreadId(); mouseProc = OnMouse; keyProc = OnKey;
          var mod = Native.GetModuleHandle(null);
          IntPtr a = Native.SetWindowsHookEx(14, mouseProc, mod, 0), b = Native.SetWindowsHookEx(13, keyProc, mod, 0);
          ready.Set();
          Native.Msg msg; while (Native.GetMessage(out msg, IntPtr.Zero, 0, 0) > 0) { }
          Native.UnhookWindowsHookEx(a); Native.UnhookWindowsHookEx(b);
        });
        ready.WaitOne(3000);
      }
      static void Spawn(ThreadStart body) { var t = new Thread(delegate () { Native.Dpi(); body(); }); t.SetApartmentState(ApartmentState.MTA); t.IsBackground = true; t.Start(); }
      static ManualResetEvent written = new ManualResetEvent(true);
      public static void Stop() {
        if (!on) return;
        on = false; Native.PostThreadMessage(hookThread, 0x12, IntPtr.Zero, IntPtr.Zero);
        queue.CompleteAdding(); written.WaitOne(8000); gridDone.WaitOne(5000);
      }

      // ---- Excel cells ------------------------------------------------------------------
      // Edits are read from the workbook itself: typed, pasted, picked with the mouse or filled, the cell and its
      // real formula are the same fact. Keys and focus are only used to know when it happened.
      class Mark { public long T; public string Kind; }
      static readonly List<Mark> marks = new List<Mark>();
      static readonly Dictionary<IntPtr, bool> sheets = new Dictionary<IntPtr, bool>(); // true: Excel answers for this window
      static readonly ManualResetEvent gridDone = new ManualResetEvent(true);
      static long moved; // when the focus was last sent elsewhere
      static void AddMark(string kind, long t) { lock (marks) { marks.Add(new Mark { T = t, Kind = kind }); if (marks.Count > 4000) marks.RemoveRange(0, 1000); } }
      /** Excel windows are left to WatchCells. Asking the accessibility tree about them is slow and can stall Excel. */
      static bool Cells(IntPtr top) { bool ok; lock (sheets) if (sheets.TryGetValue(top, out ok)) return ok; return Sheets.IsMain(top); }
      static bool TypingInGrid(IntPtr top) {
        if (!Cells(top)) return false;
        uint pid; var i = new Native.GuiInfo(); i.size = Marshal.SizeOf(typeof(Native.GuiInfo));
        return !Native.GetGUIThreadInfo(Native.GetWindowThreadProcessId(top, out pid), ref i) || i.focus == IntPtr.Zero || i.focus == top || OnGrid(i.focus);
      }
      static void WatchCells() {
        var watcher = new Sheets.Watcher(); IntPtr top = IntPtr.Zero; long seenAt = Now(), fullAt = 0, freed = Now(), failing = 0; string where = null, selection = null, why = null; bool stopped = false;
        Func<bool, bool> look = delegate (bool full) {
          long started = Now(); List<Mark> recent; lock (marks) recent = marks.Where(k => k.T >= seenAt).ToList();
          full = full || recent.Count > 0 || started - fullAt > 900;
          var l = watcher.See(top, full); if (l == null) return true;
          lock (sheets) sheets[top] = true;
          if (full) fullAt = started;
          // An edit is dated to the act that finished it, so a save right after it stays after it.
          int typed = recent.FindIndex(k => k.Kind == "text"), done = recent.FindIndex(k => k.Kind == "edit" || (k.Kind == "commit" && recent.IndexOf(k) > typed));
          long at = done >= 0 ? recent[done].T - 1 : recent.Count > 0 ? recent[0].T - 1 : started;
          bool hand = recent.Any(k => k.Kind != "command");
          var place = new Map { { "book", l.Book }, { "path", l.Path }, { "sheet", l.Sheet } };
          if (l.Cells.Count > 0 || l.Many > 0) { var e = Event("cell", at, null, top); e["place"] = place; e["cells"] = l.Cells; e["many"] = l.Many; e["cause"] = hand ? "hand" : "command"; Send(e); }
          string now = l.Path + "|" + l.Sheet;
          if (now != where || l.Selection != selection) {
            var first = recent.FirstOrDefault(k => k.Kind == "commit" || k.Kind == "edit");
            var e = new Map { { "event", "select" }, { "t", (l.Cells.Count > 0 ? at + 1 : first != null ? first.T - 1 : started) }, { "place", place }, { "cell", l.Selection }, { "win", Describe(top).ToMap() } }; Send(e);
            where = now; selection = l.Selection;
          }
          seenAt = started; return true;
        };
        try {
          while (on) {
            Thread.Sleep(80);
            if (Paused) { stopped = true; continue; }
            if (stopped) { watcher.Forget(); seenAt = Now(); stopped = false; } // what was done during a pause is not part of the lesson
            var fg = Native.GetAncestor(Native.GetForegroundWindow(), 2);
            if (fg != top && Sheets.IsMain(fg) && !Ours(fg)) {
              if (top != IntPtr.Zero) try { look(true); } catch (Exception) { }
              top = fg; failing = 0;
            }
            if (top == IntPtr.Zero || !Native.IsWindow(top)) continue;
            try { look(false); failing = 0; } catch (Exception e) {
              // Being refused during an edit is normal. Any other failure hands the window back to the older way of watching.
              if (!(e is COMException) || ((uint)((COMException)e).ErrorCode != 0x80010001 && (uint)((COMException)e).ErrorCode != 0x800AC472 && (uint)((COMException)e).ErrorCode != 0x8001010A)) {
                why = e.GetType().Name + ": " + e.Message;
                if (++failing == 25) lock (sheets) if (!sheets.ContainsKey(top)) sheets[top] = false;
              }
            }
            if (Now() - freed > 4000) { freed = Now(); Sheets.Release(); }
          }
          // The last edit may still be settling. If a cell was left open, say so instead of dropping it silently.
          if (top != IntPtr.Zero && !stopped && Native.IsWindow(top)) {
            bool read = false;
            for (int i = 0; i < 10 && !read; i++) { try { read = look(true); } catch (Exception) { Thread.Sleep(150); } }
            bool open; lock (marks) open = marks.Any(k => k.T >= seenAt && k.Kind == "text");
            if (!read && open) Send(new Map { { "event", "unread" }, { "t", Now() }, { "why", why }, { "win", Describe(top).ToMap() } });
          }
        } catch (Exception) { } finally { Sheets.Release(); gridDone.Set(); }
      }

      static Info Inspect(AutomationElement e) {
        if (e == null) return null;
        AutomationElement c; using (Cache().Activate()) c = e.GetUpdatedCache(CacheRequest.Current);
        var box = Box(c.Cached.BoundingRectangle); bool password = c.Cached.IsPassword;
        var data = new Map { { "role", Role(c.Cached.ControlType) }, { "name", Cut((c.Cached.Name ?? "").Trim(), 120) }, { "id", c.Cached.AutomationId }, { "box", new[] { box.X, box.Y, box.Width, box.Height } } };
        if (password) data["password"] = true;
        else { var v = Cached(c, ValuePattern.ValueProperty) as string; if (!string.IsNullOrEmpty(v)) data["value"] = Cut(v, 300); }
        var hosts = new List<string>(); var walker = TreeWalker.ControlViewWalker; var up = e;
        for (int i = 0; i < 6 && hosts.Count < 3; i++) { up = walker.GetParent(up); if (up == null || up == AutomationElement.RootElement) break; var n = (up.Current.Name ?? "").Trim(); if (n.Length > 0 && n.Length < 80) hosts.Add(n); }
        data["hosts"] = hosts;
        return new Info { Data = data, Box = box, T = Now(), Password = password, El = e };
      }
      static bool Holds(AutomationElement e, Native.Pt p) {
        try { var r = e.Current.BoundingRectangle; return !r.IsEmpty && p.X >= r.Left && p.X < r.Right && p.Y >= r.Top && p.Y < r.Bottom; } catch (Exception) { return false; }
      }
      /**
       * The control under a point. Programs laid out right to left (Excel with a right-to-left sheet)
       * can answer with the control at the mirrored place, so an answer counts only if it contains the point.
       */
      static AutomationElement Under(Native.Pt p) {
        var hit = AutomationElement.FromPoint(new System.Windows.Point(p.X, p.Y));
        if (hit == null || Holds(hit, p)) return hit;
        var walker = TreeWalker.ControlViewWalker; var up = hit;
        for (int i = 0; i < 12; i++) {
          up = walker.GetParent(up);
          if (up == null || up == AutomationElement.RootElement) return null;
          if (!Holds(up, p)) continue;
          var r = up.Current.BoundingRectangle;
          try { var other = AutomationElement.FromPoint(new System.Windows.Point(r.Left + r.Right - 1 - p.X, p.Y)); if (other != null && other != up && Holds(other, p)) return other; } catch (Exception) { }
          var want = new CacheRequest(); want.Add(AutomationElement.BoundingRectangleProperty);
          using (want.Activate())
            foreach (AutomationElement child in up.FindAll(TreeScope.Children, Condition.TrueCondition)) {
              var b = child.Cached.BoundingRectangle;
              if (!b.IsEmpty && b.Contains(p.X, p.Y)) return child;
            }
          return up; // less precise, but true
        }
        return null;
      }
      /** Knows what is under the pointer before it is pressed: a menu can be gone a moment later. */
      static void Watch() {
        var last = new Native.Pt { X = -1 }; long at = 0, focusAt = 0;
        while (on) {
          try {
            Native.Pt p; Native.GetCursorPos(out p);
            if (!Paused && (p.X != last.X || p.Y != last.Y || Now() - at > 350)) {
              last = p; at = Now();
              var top = Native.GetAncestor(Native.WindowFromPoint(p), 2);
              if (!ignored.Contains(PidOf(top)) && !(Cells(top) && OnGrid(Native.WindowFromPoint(p)))) { var i = Inspect(Under(p)); if (i != null) { i.Window = top; hover = i; } }
            }
            if (!Paused && Now() - focusAt > 110) { focusAt = Now(); var fg = Native.GetForegroundWindow(); var f = TypingInGrid(fg) ? null : Inspect(AutomationElement.FocusedElement); if (f != null) { f.Window = fg; focus = f; } }
          } catch (Exception) { }
          Thread.Sleep(35);
        }
      }
      static bool Ours(IntPtr top) { return ignored.Contains(PidOf(top)); }
      static void Add(Note n) { try { if (!queue.IsAddingCompleted) queue.Add(n); } catch (InvalidOperationException) { } }
      static IntPtr OnMouse(int code, IntPtr w, IntPtr l) {
        if (code >= 0 && on && !Paused) {
          int m = w.ToInt32(); var h = (Native.MouseHook)Marshal.PtrToStructure(l, typeof(Native.MouseHook));
          if (m == 0x201 || m == 0x204) { downAt = h.pt; downT = Now(); downButton = m == 0x204 ? 1 : 0; path = new List<int[]> { new[] { h.pt.X, h.pt.Y } }; downOver = hover; }
          else if (m == 0x200 && path != null && path.Count < 400) path.Add(new[] { h.pt.X, h.pt.Y });
          else if ((m == 0x202 || m == 0x205) && path != null) {
            bool drag = Math.Abs(h.pt.X - downAt.X) + Math.Abs(h.pt.Y - downAt.Y) > 14;
            var child = Native.WindowFromPoint(downAt); var top = Native.GetAncestor(child, 2); bool grid = Cells(top) && OnGrid(child);
            moved = downT; AddMark(grid ? (drag ? "edit" : "commit") : "command", downT);
            Add(new Note { Kind = drag ? "drag" : "click", At = downAt, To = h.pt, Path = drag ? path : null, T = downT, Button = downButton, Over = downOver, Top = top, Grid = grid });
            path = null;
          }
        }
        return Native.CallNextHookEx(IntPtr.Zero, code, w, l);
      }
      static bool Down(int vk) { return (Native.GetAsyncKeyState(vk) & 0x8000) != 0; }
      static IntPtr OnKey(int code, IntPtr w, IntPtr l) {
        if (code >= 0 && on && !Paused && (w.ToInt32() == 0x100 || w.ToInt32() == 0x104)) {
          var h = (Native.KeyHook)Marshal.PtrToStructure(l, typeof(Native.KeyHook)); int vk = (int)h.vk;
          bool modifier = (vk >= 0x10 && vk <= 0x12) || (vk >= 0xA0 && vk <= 0xA5) || vk == 0x5B || vk == 0x5C || vk == 0x14 || vk == 0xE8;
          if (!modifier) {
            bool ctrl = Down(0x11), alt = Down(0x12), shift = Down(0x10), win = Down(0x5B) || Down(0x5C); string text = null;
            if (vk == 0xE7) text = ((char)h.scan).ToString(); // text sent by an input method
            else if (!win && ctrl == alt && vk != 0x0D && vk != 0x1B && vk != 9 && vk != 8) {
              uint pid; var state = new byte[256]; if (shift) state[0x10] = 0x80; if (ctrl) { state[0x11] = 0x80; state[0x12] = 0x80; } if ((Native.GetKeyState(0x14) & 1) != 0) state[0x14] = 1;
              var o = new StringBuilder(8); int n = Native.ToUnicodeEx(h.vk, h.scan, state, o, 8, 4, Native.GetKeyboardLayout(Native.GetWindowThreadProcessId(Native.GetForegroundWindow(), out pid)));
              if (n > 0 && !char.IsControl(o[0])) text = o.ToString().Substring(0, n);
            }
            var top = Native.GetForegroundWindow(); bool grid = TypingInGrid(top); long t = Now(), before = moved;
            if (text != null) { AddMark("text", t); Add(new Note { Kind = "text", Text = text, T = t, Focus = focus, Top = top, Grid = grid, Moved = before }); }
            else {
              string name = KeyName(vk);
              if (name != null) {
                string keys = (ctrl ? "ctrl+" : "") + (alt ? "alt+" : "") + (shift ? "shift+" : "") + (win ? "win+" : "") + name;
                AddMark(ctrl && "vxdrzy".Contains(name) || name == "delete" || name == "backspace" ? "edit" : ctrl && name == "s" || !ctrl ? "commit" : "command", t);
                if (name == "enter" || name == "tab") moved = t;
                Add(new Note { Kind = "key", Text = keys, T = t, Focus = focus, Top = top, Grid = grid, Moved = before });
              }
            }
          }
        }
        return Native.CallNextHookEx(IntPtr.Zero, code, w, l);
      }
      static string KeyName(int vk) {
        if ((vk >= 0x41 && vk <= 0x5A) || (vk >= 0x30 && vk <= 0x39)) return ((char)vk).ToString().ToLowerInvariant();
        if (vk >= 0x70 && vk <= 0x87) return "f" + (vk - 0x6F);
        return codes.Where(c => c.Value == vk && c.Key != "return" && c.Key != "escape" && c.Key != "del").Select(c => c.Key).FirstOrDefault();
      }

      /** The control that really has the focus. What was seen before the last click or Enter may be another one. */
      static Info Focused(Note n) {
        if (n.Focus != null && n.Focus.T > n.Moved && n.Focus.Window == n.Top) return n.Focus;
        try { if (Native.GetForegroundWindow() == n.Top) { var f = Inspect(AutomationElement.FocusedElement); if (f != null) { f.Window = n.Top; return f; } } } catch (Exception) { }
        return n.Focus != null && n.Focus.Window == n.Top ? n.Focus : null;
      }
      static readonly Info cellInfo = new Info { Data = new Map { { "role", "DataItem" }, { "name", "" }, { "id", "" }, { "hosts", new string[0] } } };

      static void Write() {
        written.Reset();
        var text = new StringBuilder(); Info field = null; long since = 0; IntPtr where = IntPtr.Zero;
        Action flush = delegate () {
          if (text.Length == 0) return;
          bool secret = field == null || field.Password;
          try { if (field != null && field.El != null && field.El.Current.IsPassword) secret = true; } catch (Exception) { }
          var e = Event(secret ? "secret" : "text", since, field, where);
          if (!secret) e["text"] = text.ToString();
          text.Clear(); field = null; Send(e);
        };
        try {
          while (true) {
            Note n;
            if (!queue.TryTake(out n, 1200)) { if (queue.IsCompleted) break; continue; }
            try {
              if (n.Kind == "text") {
                var fg = n.Top; if (Ours(fg)) continue;
                if (n.Grid) { flush(); continue; } // the workbook itself says what was entered, and where
                if (text.Length > 0 && (fg != where || n.Moved > since)) flush();
                if (text.Length == 0) { since = n.T; field = Focused(n); where = fg; }
                text.Append(n.Text); continue;
              }
              if (n.Kind == "key") {
                var fg = n.Top; if (Ours(fg)) continue;
                if (n.Grid) { flush(); var g = Event("key", n.T, cellInfo, fg); g["keys"] = n.Text; g["grid"] = true; Send(g); continue; }
                if (n.Text == "ctrl+v") n.Focus = Focused(n);
                if (n.Text == "backspace" && text.Length > 0) { text.Length--; continue; }
                flush();
                var k = Event("key", n.T, n.Focus, fg); k["keys"] = n.Text;
                if (n.Text == "ctrl+v" && n.Focus != null && !n.Focus.Password) { Thread.Sleep(250); try { object p; if (n.Focus.El.TryGetCurrentPattern(ValuePattern.Pattern, out p)) k["value"] = Cut(((ValuePattern)p).Current.Value, 500); } catch (Exception) { } }
                Send(k); continue;
              }
              if (n.Grid) { flush(); if (Ours(n.Top)) continue; var g = Event(n.Kind, n.T, cellInfo, n.Top); g["button"] = n.Button == 1 ? "right" : "left"; g["grid"] = true; Send(g); continue; }
              var top = Native.GetAncestor(Native.WindowFromPoint(n.At), 2);
              var over = n.Over;
              if (over == null || !over.Box.Contains(n.At.X, n.At.Y) || n.T - over.T > 2500) { over = Inspect(Under(n.At)); if (over != null) over.Window = top; }
              if (over != null && over.Window != IntPtr.Zero && Native.IsWindow(over.Window)) top = over.Window;
              if (Ours(top)) { flush(); continue; }
              flush();
              var c = Event(n.Kind, n.T, over, top); c["button"] = n.Button == 1 ? "right" : "left"; c["at"] = new[] { n.At.X, n.At.Y };
              if (n.Path != null) { int step = Math.Max(1, n.Path.Count / 60); var few = n.Path.Where((p, i) => i % step == 0).ToList(); few.Add(new[] { n.To.X, n.To.Y }); c["path"] = few; }
              Send(c);
            } catch (Exception) { }
          }
          flush();
        } finally { written.Set(); }
      }
      static Map Event(string kind, long t, Info el, IntPtr top) {
        var w = Describe(top);
        // Dialogs and menus belong to the program window that owns them.
        var e = new Map { { "event", kind }, { "t", t }, { "el", el == null ? null : el.Data }, { "win", w.ToMap() } };
        if (frames && shots < 300 && kind != "secret" && (el == null || !el.Password) && w.Box.Width > 0 && w.Box.Height > 0) {
          try {
            var area = Rectangle.Intersect(w.Box, new Rectangle(Native.GetSystemMetrics(76), Native.GetSystemMetrics(77), Native.GetSystemMetrics(78), Native.GetSystemMetrics(79)));
            string file = (++shots).ToString("0000") + ".jpg"; File.WriteAllBytes(Path.Combine(dir, file), Capture(area, 1100)); e["frame"] = file;
          } catch (Exception) { }
        }
        return e;
      }
    }
  }
}
