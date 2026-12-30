param([Parameter(Mandatory = $true)][string]$Request)
# Adds one Greater Than rule to an output copy using the installed desktop Excel.
$ErrorActionPreference = 'Stop'
$r = Get-Content -LiteralPath $Request -Raw -Encoding UTF8 | ConvertFrom-Json
$excel = $null; $book = $null; $code = 0
try {
  $excel = New-Object -ComObject Excel.Application
  $excel.Visible = $false
  $excel.DisplayAlerts = $false
  $excel.AutomationSecurity = 3
  $book = $excel.Workbooks.Open($r.file, 0, $false)
  $range = $book.Worksheets.Item($r.worksheet).Range($r.range)
  $rule = $range.FormatConditions.Add(1, 5, [double]$r.threshold)
  $rule.Interior.Color = [int]$r.color
  $book.Save()
} catch {
  [Console]::Error.WriteLine($_.Exception.Message)
  $code = 1
} finally {
  if ($book) { $book.Close($false) }
  if ($excel) { $excel.Quit(); [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($excel) }
}
exit $code
