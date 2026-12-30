param([Parameter(Mandatory = $true)][string]$Request)
# Speaks each line of a JSON list {text, path} with the installed Arabic voice. Offline. Keep this file ASCII.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$streamType = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime]
$voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices | Where-Object { $_.Language -like 'ar-*' } | Select-Object -First 1
if (-not $voice) { throw 'No Arabic voice is installed.' }
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetParameters().Count -eq 1 -and
  $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$speaker = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$speaker.Voice = $voice
$items = Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($item in $items) {
  $result = $asTask.MakeGenericMethod($streamType).Invoke($null, @($speaker.SynthesizeTextToStreamAsync($item.text))).GetAwaiter().GetResult()
  $source = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($result)
  $target = [System.IO.File]::Create($item.path)
  try { $source.CopyTo($target) } finally { $target.Dispose(); $source.Dispose(); $result.Dispose() }
}
$speaker.Dispose()
Write-Output $voice.DisplayName
