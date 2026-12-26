# Windows practice board

The board represents folders inside a disposable app. Each successful action
adds one line to the supplied local evidence file. Both routes reach the same
editor. Standard and Alternate swap the launcher positions. Keep the evidence
files and binary outside Git.

Build from the checkout with the Windows .NET Framework compiler:

```powershell
$fx = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319'
$wpf = Join-Path $fx 'WPF'
$source = (Resolve-Path examples/track_a_practice/PracticeBoard.cs).Path
$output = (New-Item -ItemType Directory -Force ../skyglide-practice-output).FullName
$board = Join-Path $output 'SkyGlidePracticeBoard.exe'
& "$fx/csc.exe" /nologo /target:winexe "/out:$board" "/r:$wpf/PresentationFramework.dll" "/r:$wpf/PresentationCore.dll" "/r:$wpf/WindowsBase.dll" "/r:$fx/System.Web.Extensions.dll" "/r:$fx/System.Xaml.dll" $source
$process = Start-Process -FilePath $board -ArgumentList @('Standard', ('"' + (Join-Path $output 'standard.jsonl') + '"')) -PassThru
$process.Refresh()
$process | Select-Object Id, MainWindowHandle, MainWindowTitle
```

Bring the dedicated test board to the foreground. Set the approved window
handle and process ID from the process output after its window appears.

```powershell
.\.venv\Scripts\python.exe -m skyglide.practice_board --window $process.MainWindowHandle --pid $process.Id --layout Standard --route menu --name "مصادري" --report "$output/menu.json"
```

Repeat with the toolbar route and use a fresh board or a different fictional
name. Compare the UIA action trace with the board's separate JSONL evidence.
The caller supplies the route explicitly. For the learning experiment, reset
both boards to the same starting state, provide a reviewed demonstration and
have C choose the corresponding route. This adapter is scoped to the board.

## Visual grounding experiment

Launch the board with `VisualUnique` or `VisualDuplicate` and an output PNG
path. Each case draws buttons without automation peers. The first renders one
New folder button. The second renders two identical buttons with that label.
The PNG is a render of the fixture's content. Test the native stream separately
on an interactive desktop.

Start a local llama.cpp server bound to `127.0.0.1:8092` with the selected
Deixis GGUF weights and matching vision projector. Give it the alias
`deixis-local`. Run the read-only probe against an approved fixture image:

```powershell
.\.venv\Scripts\python.exe -m skyglide.visual_probe --image "$output/VisualUnique.png" --target "The button labeled New folder"
```

Repeat on VisualDuplicate. Verify the point against the visual fixture and
require abstention for duplicates. Report any false selection. The probe
produces image-relative candidates and never calls native input. A future
executor needs independent uniqueness, current window and freshness checks.

For visible English text, compare the two images with the local Windows OCR
probe. It requires the English Windows OCR language pack. A repeated or
missing full-line label has no point. A unique OCR match returns the center
of the text as an image-coordinate candidate for review:

```powershell
.\.venv\Scripts\python.exe -m skyglide.ocr_probe --image "$output/VisualDuplicate.png" --label "New folder"
```

OCR can miss or merge labels. A single recognized line does not establish
that the entire interface contains one matching control. Use this probe for
label matching and ambiguity tests before adding any native action.
