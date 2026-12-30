# Milliseconds since the person last touched the mouse or keyboard. ASCII only.
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class SgIdle { [StructLayout(LayoutKind.Sequential)] struct L { public uint s, t; } [DllImport("user32.dll")] static extern bool GetLastInputInfo(ref L l); public static uint Get() { var l = new L(); l.s = 8; GetLastInputInfo(ref l); return (uint)Environment.TickCount - l.t; } }'
[SgIdle]::Get()
