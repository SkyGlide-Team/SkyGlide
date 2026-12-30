# Starts the native host: eyes (UI Automation, window capture), hands (real input) and the
# demonstration recorder. It speaks JSON lines on stdin/stdout. ASCII only.
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'host.cs'), (Join-Path $PSScriptRoot 'sheets.cs') -ReferencedAssemblies Microsoft.CSharp, UIAutomationClient, UIAutomationTypes, WindowsBase, System.Drawing, System.Windows.Forms, System.Web.Extensions
[SkyGlide.Host]::Run()
