param([Parameter(Mandatory = $true)][string]$Exe, [Parameter(Mandatory = $true)][string]$Icon)
# Puts the project's .ico into a built copy of the runtime, replacing its icon groups. ASCII only.
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.IO;
using System.Runtime.InteropServices;
public static class SgIcon {
  delegate bool NameProc(IntPtr module, IntPtr type, IntPtr name, IntPtr state);
  delegate bool LangProc(IntPtr module, IntPtr type, IntPtr name, ushort lang, IntPtr state);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr LoadLibraryEx(string file, IntPtr h, uint flags);
  [DllImport("kernel32.dll")] static extern bool FreeLibrary(IntPtr module);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool EnumResourceNames(IntPtr module, IntPtr type, NameProc proc, IntPtr state);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool EnumResourceLanguages(IntPtr module, IntPtr type, IntPtr name, LangProc proc, IntPtr state);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr BeginUpdateResource(string file, bool deleteAll);
  [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] static extern bool UpdateResource(IntPtr update, IntPtr type, IntPtr name, ushort lang, byte[] data, int size);
  [DllImport("kernel32.dll", SetLastError = true)] static extern bool EndUpdateResource(IntPtr update, bool discard);

  public static int Apply(string exe, string ico) {
    var groups = new List<object[]>();
    IntPtr module = LoadLibraryEx(exe, IntPtr.Zero, 2);
    if (module == IntPtr.Zero) throw new Win32Exception();
    EnumResourceNames(module, (IntPtr)14, delegate (IntPtr m, IntPtr t, IntPtr name, IntPtr s) {
      // Named resources are copied, because their pointer dies with the module.
      object key = ((ulong)name >> 16) == 0 ? (object)name : (object)Marshal.PtrToStringUni(name);
      EnumResourceLanguages(m, t, name, delegate (IntPtr a, IntPtr b, IntPtr c, ushort lang, IntPtr d) { groups.Add(new object[] { key, lang }); return true; }, IntPtr.Zero);
      return true;
    }, IntPtr.Zero);
    FreeLibrary(module);
    if (groups.Count == 0) throw new InvalidOperationException("the file has no icon group");

    byte[] file = File.ReadAllBytes(ico);
    int count = BitConverter.ToUInt16(file, 4);
    var directory = new MemoryStream();
    directory.Write(file, 0, 6);
    for (int i = 0; i < count; i++) {
      directory.Write(file, 6 + i * 16, 12);
      directory.Write(BitConverter.GetBytes((ushort)(1000 + i)), 0, 2);
    }
    IntPtr update = BeginUpdateResource(exe, false);
    if (update == IntPtr.Zero) throw new Win32Exception();
    foreach (var group in groups) {
      ushort lang = (ushort)group[1];
      for (int i = 0; i < count; i++) {
        var image = new byte[BitConverter.ToInt32(file, 6 + i * 16 + 8)];
        Array.Copy(file, BitConverter.ToInt32(file, 6 + i * 16 + 12), image, 0, image.Length);
        if (!UpdateResource(update, (IntPtr)3, (IntPtr)(1000 + i), lang, image, image.Length)) throw new Win32Exception();
      }
      bool named = group[0] is string;
      IntPtr name = named ? Marshal.StringToHGlobalUni((string)group[0]) : (IntPtr)group[0];
      var data = directory.ToArray();
      bool ok = UpdateResource(update, (IntPtr)14, name, lang, data, data.Length);
      if (named) Marshal.FreeHGlobal(name);
      if (!ok) throw new Win32Exception();
    }
    if (!EndUpdateResource(update, false)) throw new Win32Exception();
    return groups.Count;
  }
}
'@
$groups = [SgIcon]::Apply((Resolve-Path -LiteralPath $Exe).Path, (Resolve-Path -LiteralPath $Icon).Path)
Write-Output "icon groups replaced: $groups"
