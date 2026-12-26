$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
 $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and $_.GetParameters().Length -eq 1
} | Select-Object -First 1
function Receive-Operation($op,[Type]$type) {
 $task=$asTask.MakeGenericMethod($type).Invoke($null,@($op))
 $task.GetAwaiter().GetResult()
}
$fileType=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$streamType=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$decoderType=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$bitmapType=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$ocrType=[Windows.Media.Ocr.OcrEngine,Windows.Media.Ocr,ContentType=WindowsRuntime]
$resultType=[Windows.Media.Ocr.OcrResult,Windows.Media.Ocr,ContentType=WindowsRuntime]
$languageType=[Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$engine=$ocrType::TryCreateFromLanguage($languageType::new('en-US'))
if ($null -eq $engine) {throw 'English Windows OCR language is unavailable'}
$file=Receive-Operation ($fileType::GetFileFromPathAsync($env:SKYGLIDE_OCR_IMAGE)) $fileType
$stream=Receive-Operation ($file.OpenAsync(0)) $streamType
try {
 $decoder=Receive-Operation ($decoderType::CreateAsync($stream)) $decoderType
 $bitmap=Receive-Operation ($decoder.GetSoftwareBitmapAsync()) $bitmapType
 try {
  $result=Receive-Operation ($engine.RecognizeAsync($bitmap)) $resultType
  $rows=@(foreach($line in $result.Lines) {
   $words=@(foreach($word in $line.Words) {
    $b=$word.BoundingRect
    @{ text=$word.Text; x=$b.X; y=$b.Y; w=$b.Width; h=$b.Height }
   })
   @{words=$words}
  })
  ConvertTo-Json -InputObject $rows -Depth 5 -Compress
 } finally { $bitmap.Dispose() }
} finally { $stream.Dispose() }
