// Excel's own object model, reached through the exact window on screen. It names cells and
// formulas directly, so nothing here depends on pixels or on the accessibility tree.
// C# 5 only. Windows PowerShell compiles this file together with host.cs.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using Map = System.Collections.Generic.Dictionary<string, object>;

namespace SkyGlide {
  static class Sheets {
    delegate bool EnumProc(IntPtr w, IntPtr s);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumProc p, IntPtr s);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder t, int n);
    [DllImport("oleacc.dll")] static extern int AccessibleObjectFromWindow(IntPtr h, uint id, ref Guid iid, [MarshalAs(UnmanagedType.IDispatch)] out object o);

    public static string ClassOf(IntPtr h) { var t = new StringBuilder(128); GetClassName(h, t, 128); return t.ToString(); }
    public static bool IsMain(IntPtr top) { return ClassOf(top) == "XLMAIN"; }

    // Excel turns callers away while a cell is being edited or a dialog is open.
    static bool Busy(Exception e) {
      var c = e as COMException; if (c == null) return false;
      uint code = (uint)c.ErrorCode; return code == 0x80010001 || code == 0x8001010A || code == 0x800AC472;
    }
    static T Patient<T>(Func<T> work, int ms) {
      for (long end = Environment.TickCount + ms; ; Thread.Sleep(120)) {
        try { return work(); } catch (Exception e) {
          if (!Busy(e)) throw;
          if (Environment.TickCount > end) throw new Fail("excel_busy", "Excel is busy: a cell is being edited or a dialog is open");
        }
      }
    }
    static void English() { Thread.CurrentThread.CurrentCulture = System.Globalization.CultureInfo.GetCultureInfo("en-US"); }
    /** Leaves no reference behind: one would keep Excel running after the user closes it. */
    public static void Release() { GC.Collect(); GC.WaitForPendingFinalizers(); }

    /** The Excel Window object behind a top-level window, or null when it shows no workbook. */
    public static dynamic Of(IntPtr top) {
      English();
      IntPtr grid = IntPtr.Zero;
      EnumChildWindows(top, delegate (IntPtr h, IntPtr s) { if (ClassOf(h) != "EXCEL7") return true; grid = h; return false; }, IntPtr.Zero);
      if (grid == IntPtr.Zero) return null;
      var iid = new Guid("00020400-0000-0000-C000-000000000046"); object o;
      int hr = AccessibleObjectFromWindow(grid, 0xFFFFFFF0, ref iid, out o);
      if (hr != 0) Marshal.ThrowExceptionForHR(hr);
      return o;
    }
    static Map State(IntPtr top, dynamic w) {
      dynamic book = w.Parent; var names = new List<string>();
      foreach (dynamic s in book.Worksheets) names.Add((string)s.Name);
      return new Map { { "window", top.ToInt64() }, { "book", (string)book.Name }, { "path", (string)book.FullName }, { "sheet", (string)w.ActiveSheet.Name }, { "sheets", names }, { "saved", (bool)book.Saved } };
    }
    public static List<Map> Books(IEnumerable<IntPtr> tops) {
      var list = new List<Map>();
      foreach (var top in tops) { var h = top; var m = Patient<Map>(delegate () { dynamic w = Of(h); return w == null ? null : State(h, w); }, 2500); if (m != null) list.Add(m); }
      return list;
    }
    /** The named sheet of the named workbook in that window. Anything else is refused, never guessed. */
    static dynamic SheetOf(Map m, out dynamic window) {
      window = Of(new IntPtr(Convert.ToInt64(m["window"])));
      if (window == null || (string)window.Parent.FullName != Host.Str(m, "path")) throw new Fail("workbook_changed", "That window no longer shows the workbook");
      foreach (dynamic s in window.Parent.Worksheets) if ((string)s.Name == Host.Str(m, "sheet")) return s;
      throw new Fail("worksheet_not_found", Host.Str(m, "sheet"));
    }
    static Map Cell(dynamic c) {
      object v = c.Value2; string formula = Convert.ToString(FormulaOf(c)), text = Convert.ToString(c.Text);
      string kind = (bool)c.HasFormula ? "formula" : v is double ? "number" : v is bool ? "boolean" : v == null ? "empty" : "text";
      return new Map { { "cell", (string)c.Address(false, false) }, { "kind", kind }, { "formula", formula }, { "text", text }, { "value", v is int ? text : v }, { "error", v is int } }; // errors arrive as integers
    }
    // Formula2 keeps dynamic arrays as they were written. Older versions of Excel do not have it.
    static object FormulaOf(dynamic range) { try { return range.Formula2; } catch (Exception e) { if (Busy(e)) throw; return range.Formula; } }

    public static object Read(Map m) {
      return Patient<object>(delegate () {
        dynamic w, s = SheetOf(m, out w);
        return ((System.Collections.IEnumerable)m["cells"]).Cast<object>().Select(a => (object)Cell(s.Range[Convert.ToString(a)])).ToList();
      }, 4000);
    }
    /** The part of the sheet in use, for when the accessibility tree does not answer: filled cells and the empty ones around them. */
    public static object Grid(IntPtr top) {
      return Patient<object>(delegate () {
        dynamic w = Of(top); if (w == null) return null;
        dynamic sheet = w.ActiveSheet, used = sheet.UsedRange, view = w.VisibleRange;
        int r1 = (int)view.Row, c1 = (int)view.Column, r2 = Math.Min(r1 + (int)view.Rows.Count - 1, Math.Max(r1 + 7, (int)used.Row + (int)used.Rows.Count + 2)), c2 = Math.Min(c1 + (int)view.Columns.Count - 1, Math.Max(c1 + 6, (int)used.Column + (int)used.Columns.Count + 1));
        r2 = Math.Min(r2, r1 + 39); c2 = Math.Min(c2, c1 + 14);
        object v = sheet.Range[sheet.Cells[r1, c1], sheet.Cells[r2, c2]].Value2; var many = v as object[,]; if (many == null) return null;
        string active = (string)w.ActiveCell.Address(false, false); var cells = new List<Map>();
        for (int r = 0; r <= r2 - r1; r++) for (int c = 0; c <= c2 - c1; c++) {
          object one = many[r + 1, c + 1]; string name = Letters(c1 + c) + (r1 + r);
          var m = new Map { { "name", name } }; if (one != null) m["value"] = Host.Cut(one is int ? (string)sheet.Cells[r1 + r, c1 + c].Text : Convert.ToString(one), 200);
          if (name == active) m["state"] = "focused"; cells.Add(m);
        }
        var state = State(top, w); state["cells"] = cells; return state;
      }, 3000);
    }
    static string Letters(int n) { var s = ""; for (; n > 0; n = (n - 1) / 26) s = (char)('A' + (n - 1) % 26) + s; return s; }
    public static object Select(Map m) {
      return Patient<object>(delegate () { dynamic w, s = SheetOf(m, out w); w.Activate(); s.Activate(); s.Range[Host.Str(m, "cell")].Select(); return true; }, 4000);
    }
    /** Puts one value or formula into one cell and reads it back. */
    public static object Write(Map m) {
      return Patient<object>(delegate () {
        dynamic w, s = SheetOf(m, out w); dynamic c = s.Range[Host.Str(m, "cell")];
        w.Activate(); s.Activate(); c.Select();
        string text = Host.Str(m, "text") ?? "", from = Host.Str(m, "from"), kind = Host.Str(m, "kind"); object before = FormulaOf(c);
        try {
          if (text.Length == 0) c.MergeArea.ClearContents();
          else if (kind == "number") c.Value2 = double.Parse(text, System.Globalization.CultureInfo.InvariantCulture);
          else if (text[0] == '=' && from != null) {
            // Same rule at another place: relative references move with it, absolute ones stay.
            object moved = w.Application.ConvertFormula(text, 1, -4150, Type.Missing, s.Range[from]);
            try { c.Formula2R1C1 = moved; } catch (Exception e) { if (Busy(e)) throw; c.FormulaR1C1 = moved; }
          } else if (text[0] == '=') {
            try { c.Formula2 = text; } catch (Exception e) { if (Busy(e)) throw; c.FormulaLocal = text; } // typed with the separators of this computer
          } else c.FormulaLocal = text; // read the way typing is read, so a date stays a date
        } catch (COMException e) { if (Busy(e)) throw; throw new Fail("cell_refused", Host.Str(m, "cell") + ": " + e.Message); }
        bool valid = true; try { valid = (bool)c.Validation.Value; } catch (Exception e) { if (Busy(e)) throw; }
        if (!valid) { c.Formula = before; throw new Fail("cell_refused", Host.Str(m, "cell") + ": the workbook's own rule does not allow this value"); }
        if ((int)w.Application.Calculation != -4105) c.Calculate();
        return Cell(c);
      }, 5000);
    }

    // ---- watching ---------------------------------------------------------------------
    /** What a sheet held at one moment, so that an edit is found by comparing contents, not by guessing from keys. */
    class Snap { public int R1, C1, R2, C2; public bool Whole; public Dictionary<long, string> F = new Dictionary<long, string>();
      public bool Knows(long k) { int r = (int)(k >> 20), c = (int)(k & 0xFFFFF); return Whole || (r >= R1 && r <= R2 && c >= C1 && c <= C2); } }
    public class Look { public List<Map> Cells = new List<Map>(); public string Selection, Sheet, Book, Path; public int Many; }
    const int WholeLimit = 20000, EditLimit = 60;

    static Snap Take(dynamic w, dynamic sheet) {
      dynamic area = sheet.UsedRange; var s = new Snap { Whole = true };
      if ((double)area.CountLarge > WholeLimit) {
        s.Whole = false; dynamic part = w.Application.Intersect(area, w.VisibleRange);
        if (part == null) { s.R1 = s.C1 = 1; return s; }
        area = part;
      }
      s.R1 = (int)area.Row; s.C1 = (int)area.Column; s.R2 = s.R1 + (int)area.Rows.Count - 1; s.C2 = s.C1 + (int)area.Columns.Count - 1;
      object v = FormulaOf(area); var many = v as object[,];
      if (many == null) { var one = Convert.ToString(v); if (one.Length > 0) s.F[((long)s.R1 << 20) | (uint)s.C1] = one; return s; }
      int lr = many.GetLowerBound(0), lc = many.GetLowerBound(1);
      for (int r = 0; r < many.GetLength(0); r++) for (int c = 0; c < many.GetLength(1); c++) { var t = Convert.ToString(many[r + lr, c + lc]); if (t.Length > 0) s.F[((long)(s.R1 + r) << 20) | (uint)(s.C1 + c)] = t; }
      return s;
    }
    static string Header(dynamic sheet, int row, int col) {
      if (row < 2) return "";
      int first = Math.Max(1, row - 200); object v = sheet.Range[sheet.Cells[first, col], sheet.Cells[row - 1, col]].Value2;
      var many = v as object[,]; if (many == null) return v as string ?? "";
      for (int r = many.GetLowerBound(0); r <= many.GetUpperBound(0); r++) { var t = many[r, many.GetLowerBound(1)]; if (t == null) continue; return t as string ?? ""; }
      return "";
    }
    public class Watcher {
      readonly Dictionary<string, Snap> snaps = new Dictionary<string, Snap>();
      public void Forget() { snaps.Clear(); }
      /** Cells whose content changed since the last look at this sheet. The first look only learns the starting point. */
      public Look See(IntPtr top, bool contents) {
        dynamic w = Of(top); if (w == null) return null;
        dynamic sheet = w.ActiveSheet, book = w.Parent;
        var look = new Look { Sheet = (string)sheet.Name, Book = (string)book.Name, Path = (string)book.FullName };
        look.Selection = (string)w.RangeSelection.Address(false, false);
        string key = look.Path + "|" + look.Sheet; Snap old; snaps.TryGetValue(key, out old);
        if (!contents && old != null) return look;
        Snap now = Sheets.Take(w, sheet);
        if (old != null) {
          var changed = now.F.Keys.Union(old.F.Keys).Where(k => old.Knows(k) && now.Knows(k)).Where(k => { string a, b; old.F.TryGetValue(k, out a); now.F.TryGetValue(k, out b); return a != b; }).OrderBy(k => k).ToList();
          if (changed.Count > EditLimit) look.Many = changed.Count;
          else foreach (var k in changed) {
            int r = (int)(k >> 20), c = (int)(k & 0xFFFFF); dynamic cell = sheet.Cells[r, c];
            try { if ((bool)cell.HasSpill && (string)cell.SpillParent.Address(false, false) != (string)cell.Address(false, false)) continue; } catch (Exception e) { if (Busy(e)) throw; } // filled by a formula elsewhere
            Map m = Sheets.Cell(cell); string was; old.F.TryGetValue(k, out was); m["before"] = was ?? "";
            if ((string)m["kind"] == "formula") m["r1c1"] = Convert.ToString(cell.FormulaR1C1);
            else if (cell.Value is DateTime && !((string)m["text"]).StartsWith("#")) m["formula"] = m["text"]; // a date as the user reads it, not its serial number
            m["header"] = Host.Cut((string)Sheets.Header(sheet, r, c), 60); look.Cells.Add(m);
          }
        }
        snaps[key] = now; // only now, so that a look cut off by an edit is repeated in full
        return look;
      }
    }
  }
}
