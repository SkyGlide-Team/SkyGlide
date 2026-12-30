param([Parameter(Mandatory = $true)][string]$Request)
# Creates one new document, types the lines into it and saves it under a new name.
# Other documents are never read, changed or closed. Word is left open for the user.
. (Join-Path $PSScriptRoot 'common.ps1')
$word = $null; $doc = $null; $code = 0
try {
  $r = Read-Request $Request
  if (Test-Path -LiteralPath $r.path) { throw 'the output file already exists' }
  Confirm-Step 'open_word'
  $word = New-Object -ComObject Word.Application
  $word.Visible = $true
  Complete-Step 'open_word'
  Confirm-Step 'new_document'
  $doc = $word.Documents.Add()
  # Direction is presentation only; a Word without RTL support still gets the text.
  if ($r.rtl) { try { $doc.Content.ParagraphFormat.ReadingOrder = 0 } catch {} }
  Complete-Step 'new_document'
  $lines = @($r.lines)
  for ($i = 0; $i -lt $lines.Count; $i++) {
    Confirm-Step ('line:' + ($i + 1))
    if ($i -gt 0) { $doc.Content.InsertParagraphAfter() }
    $doc.Content.InsertAfter([string]$lines[$i])
    Complete-Step ('line:' + ($i + 1))
    Start-Sleep -Milliseconds 250
  }
  Confirm-Step 'save'
  $doc.SaveAs2([string]$r.path, 16)
  Complete-Step 'save'
  $doc.Activate()
  $word.Activate()
  $window = Wait-Window ([IO.Path]::GetFileNameWithoutExtension($r.path)) 15
  $seen = $null
  if ($window) { $seen = @{ process = $window.process; title = $window.title } }
  Send-Message @{ result = @{ text = [string]$doc.Content.Text; fullName = [string]$doc.FullName; window = $seen } }
} catch {
  Send-Failure $_ 'word_failed'
  $code = 1
  # Only close an instance that holds nothing at all.
  try { if ($word -and $word.Documents.Count -eq 0) { $word.Quit() } } catch {}
} finally {
  if ($doc) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
  if ($word) { [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word) }
}
exit $code
