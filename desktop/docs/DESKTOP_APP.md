# SkyGlide desktop app

Don't program it. Teach it. Windows, Electron, no build step.

SkyGlide has two separate abilities:

| | Live Execution | Learning by Watching |
|---|---|---|
| Needs a saved skill | No | Creates one |
| Who chooses the steps | A model, looking at the current window | You, by doing the work once |
| Needs a provider | Yes (Gemini, OpenAI, or an OpenAI-compatible server) | No. A provider improves names and the split between data and method |

## Live Execution

`src/agent/agent.js` looks at the window (UI Automation controls and, if allowed, a picture), asks the model for the next actions, sends real mouse and keyboard input, and looks again. A separate check of the final screen decides between "verified" and "completed, not confirmed". There is no list of commands: `src/agent/actions.js` holds the generic actions (click, type, key, drag, scroll, open).

- **Consent.** Nothing is seen or sent until it is turned on from the home page: text and controls only, or with window pictures. Pictures cover the window being worked on and its menus, never SkyGlide itself.
- **Control.** Typing, speaking, Stop or `Ctrl+Shift+Backspace` interrupts at once, also in the middle of typing or a drag. What you say next continues the same conversation, so "no, make it purple" corrects the work.
- **Limits enforced by the app, not the model** (`src/agent/policy.js`): deleting, sending, buying, publishing and similar controls wait for a yes. Terminals, the Run box, password fields, programs, and files outside your own folders are refused. The list works on control names, so an unlabelled or unusually named button can get past it; the model is told to flag those itself.

## Talking to the island

The wave button (or `Ctrl+Alt+Space`) starts and ends one continuous conversation over Gemini Live (`gemini-live-1`, WebSocket). Speech and work go on together: speaking interrupts the reply and pauses the task, and what you say next corrects it.

- **Three permissions**, all off at first and changed with the shield button: sending your voice, acting on the computer, and what is sent from the screen. Withdrawing one works at once. `SKYGLIDE_VOICE_ENABLED=1` in the provider file counts as voice permission until it is changed in the app.
- **States**: connecting (microphone, then server), listening, speaking, executing, interrupted, reconnecting, error. No step waits forever: the microphone has 10 seconds and the server 15. A refused connection is looked up, so a bad key, a missing permission, a missing model, a used-up quota and a dead network each say so.
- After a dropped connection a new session opens with the last ten lines of the conversation as context.

## Learning by Watching, any program

Choose "Any program", do the work, stop, review. Steps are stored as controls by role and name, never as screen positions; a drawing stroke is kept relative to its canvas. Typed text becomes a value that changes each time and formulas stay part of the method; both can be switched in the review. A saved method can be edited later and each edit is a new version.

With a provider allowed, a taught method guides the live agent, which must carry out every required step before it may finish. Without one, `src/agent/replay.js` finds each control again and stops instead of guessing.

## Run from source

To use the finished app, download it from the repository's Releases page instead. From this `desktop/` folder:

```
pnpm install
pnpm start
```

`Ctrl+Shift+Space` shows the floating assistant. `Ctrl+Shift+Backspace` stops the current task. Closing the workspace leaves SkyGlide in the tray.

Chrome must be installed for bookmarks. Desktop Excel is needed only for the "Through installed Excel" setting. Environment variables are listed in `.env.example`; none are required.

## Voice

Press `Ctrl+Alt+Space` (or the mic), speak, then press it again. `Esc` discards the clip. The transcript appears in the box; check it and press Enter. Writes still need approval.

Voice needs a provider key in `%APPDATA%\skyglide\.env`, in `.env` beside `package.json` when run from source, or in the environment. `SKYGLIDE_VOICE_ENABLED=1` enables Gemini or OpenAI for microphone transcription while typed requests stay local. The mic also offers cloud processing when voice is off. Pressing the mic or typing pauses a running task locally. A short spoken status is available if the system exposes a matching voice.

`pnpm run test:e2e:voice` plays a WAV into a virtual microphone, using real Gemini and real Chrome. Set `SKYGLIDE_VOICE_FIXTURE` to the clip first. It does not exercise a physical microphone or the system-wide shortcut.

## Live voice and direct commands

Press the wave button on the floating assistant (or `Ctrl+Alt+Space`) and speak, for example «افتحي كروم», «افتح الوورد واكتب قصيدة بالعربي» or «افتح الرسام وارسم قلب». Say «وقفي» to stop. Direct commands need no saved skill and never create one.

- The default model is `gemini-live-1`, voice `Sulafat` (labelled female by Google), `ar-SA`, with Saudi wording requested in the prompt. Google lists no Saudi-accented preset. `SKYGLIDE_GEMINI_LIVE_MODEL` overrides the model; `gemini-live-duplex-1` often skipped the desktop tool in our tests.
- Commands come from a transcript of your speech, not from the model's tool arguments. Nothing runs unless Gemini Live also heard words in that turn, because noise can be transcribed as a command.
- Any detected speech stops a running direct task before its next step. The step already in progress finishes. Words that are already in an unsaved Word document stay there.
- A spoken success or failure that comes before the desktop result, or contradicts it, is not played. This is a word list, so unusual phrasing can get past it. The overlay always shows the real result.
- The heart is a PNG that SkyGlide writes and opens in Paint. It is not drawn with Paint's tools.
- Files go to `skyglide-data/desktop-output` in the app's data folder.

`pnpm run test:e2e:live` and `pnpm run test:e2e:live-open` drive this with the real service and real apps, using synthesized Arabic clips in a virtual microphone and a temporary profile. They need the Windows Arabic voice and a Gemini key, take about 90 seconds, and open visible windows: do not touch those while they run. `node scripts/live-summary.js live` prints the evidence. Set `SKYGLIDE_KEEP_WINDOWS=1` to keep Word and Paint open.

## Test

| Command | What it drives |
|---|---|
| `pnpm run check` | Parses every source file and checks interface strings |
| `pnpm test` | Language, state machine, storage and workbook tests |
| `pnpm run test:e2e` | Electron and the Practice Board |
| `pnpm run test:e2e:chrome` | Electron and installed Chrome in a temporary profile |
| `pnpm run test:e2e:conversation` | Permissions and connection states of the island against a **local stand-in**, not Gemini |
| `pnpm run test:e2e:live-agent` | **Real Gemini, may be billed.** Spoken Saudi Arabic operates real Excel, with a correction, an interruption and a follow-up |
| `pnpm run test:e2e:agent` | Live Execution and Learning by Watching with real Excel, mouse and keyboard. **The model is scripted.** Waits for 15 idle seconds, then takes the mouse for about a minute |
| `pnpm run test:e2e:excel` | Electron and the ExcelJS file workflow |
| `pnpm run test:e2e:excel-native` | Electron and desktop Excel |

Each e2e run writes screenshots and `report.json` to `artifacts/e2e/<name>`. In e2e runs a script plays the user: it clicks the real target and SkyGlide records those events.

## عرض تجريبي

1. شغّل التطبيق واختر «ابدأ»، ثم «تعليم مهارة» و«مفضلة Chrome» و«ابدأ التسجيل».
2. في Chrome: القائمة ⋮ ثم Add new folder، اكتب اسماً، ثم Save. عد إلى SkyGlide واضغط «إنهاء التسجيل».
3. راجع الخطوات ثم «حفظ المهارة».
4. اكتب: «سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي» ثم وافق.
5. قبل الحفظ اكتب: «لا، سمّه مصادري». تتوقف المهمة وتُلغى الموافقة السابقة. وافق على الخطة الجديدة.
6. تظهر النتيجة بعد مطابقتها مع ملف المفضلة الذي يكتبه Chrome على القرص.

لزيادة وقت التعديل قبل الحفظ، ارفع «مهلة التراجع قبل الحفظ» من الإعدادات.

## How it works

- `src/adapters/semantic.js` runs in the target page. It records trusted clicks and typing by role, name and ancestry, and finds the same control again at run time.
- `src/core/learner.js` compares the target before and after the demonstration to find the effect, the name value and the saving step.
- `src/core/tasks.js` is the only dispatcher. An approval token is tied to one plan. A correction, pause or stop invalidates the running attempt, and that check happens immediately before the single write.
- Chrome runs in a profile owned by SkyGlide, controlled over a private pipe. "Verified" needs both the live bookmarks tree and Chrome's `Bookmarks` file on disk to agree.
- Excel learns from the rule added between two saved copies. Runs write a new file, then reopen it and compare rules, values and formulas with the source.

## Limits

- Live Execution depends on the chosen model. Its success rate over many tasks has not been measured. The `agent` scenario uses a scripted stand-in; `live-agent` and `live-skill` use the real service.
- Programs running as administrator refuse input, and programs that expose no controls need window pictures.
- Without a model, a taught method runs step for step. It cannot adapt to a different number of rows or a changed dialog.
- The older bookmark and Excel-rule sources support two kinds of skill: creating a folder, and an Excel Greater Than rule with a fixed number and one of five fill colors.
- Chrome supports the single Bookmark Manager route. Route switching is shown on the Practice Board.
- For Excel, SkyGlide learns the resulting rule, not the clicks used to create it.
- Recordings are sampled frames, about two a second at most, not video. Importing a clip is not supported.
- ExcelJS can drop features it does not know, such as charts. Use the installed Excel setting for those files.
- Check `artifacts/e2e/voice/report.json` for the latest voice result.
- The Windows installer and executable are not digitally signed. macOS has not been attempted.

## Taught methods in Excel

While you teach, edits are read from the workbook itself (`src/agent/native/sheets.cs`), through the exact Excel window on screen: the cell, its real formula, sheet and file. Clicks and keys are used only to know when an edit ended. On reuse (`src/agent/sheet.js`), cells are reached by address in the taught workbook and sheet, written, and read back; there are no screen positions and no model.

- The taught workbook is used even when another one is in front. If it is closed, it is opened again. If two open files share its name, nothing is written.
- "في الصف 6" / "row 6" repeats a one-row method on another row: relative references move, `$` references stay.
- "في ورقة X" / "في ملف X" picks another sheet or open workbook. The word is needed, because "January" alone may be a value.
- Values written this way cannot be undone with Ctrl+Z in Excel.
- Skills saved earlier keep working unchanged.

| Test | Needs |
|---|---|
| `npm run test:e2e:excel-skill` | Installed Excel; takes the mouse for about a minute |
| `npm run test:e2e:live-skill` | The same, plus a real Gemini key (may be billed) |
