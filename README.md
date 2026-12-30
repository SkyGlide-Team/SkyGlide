<p align="center"><img src="desktop/docs/images/logo.png" width="130" alt="SkyGlide paper plane logo"></p>
<h1 align="center">SkyGlide</h1>
<p align="center"><b>Don't program it. Teach it.</b><br>An Arabic-first Windows assistant that learns a task by watching you do it once, then repeats it with new values.</p>

<p align="center">
<a href="https://github.com/SkyGlide-Team/SkyGlide/releases/latest"><b>⬇ Download the latest release</b></a><br>
<a href="https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Windows-Setup.exe">Windows installer</a> ·
<a href="https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Windows-Portable.zip">Portable ZIP</a> ·
<a href="https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Desktop-Source.zip">Source code</a>
</p>

> SkyGlide is open source under the [MIT License](LICENSE). Downloading and cloning need no GitHub account.

![SkyGlide Workspace](desktop/docs/images/workspace-home.png)

**Contents:** [Quick Start](#quick-start) · [Overview](#overview) · [Install](#install) · [Add your API key](#add-your-api-key) · [Use SkyGlide](#use-skyglide) · [Excel demonstration](#excel-demonstration) · [How it works](#how-it-works) · [Contributions](#what-the-team-built) · [Privacy](#privacy-and-security) · [Tests](#test-results) · [Limitations](#known-limitations) · [Troubleshooting](#troubleshooting) · [Build from source](#build-from-source) · [License](#license) · [Research handbook](#research-and-engineering-handbook)

## Quick Start

**Use the app (64-bit Windows 10 or 11)**

1. Download [`SkyGlide-Windows-Setup.exe`](https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Windows-Setup.exe) and open it.
2. Start **SkyGlide** from the desktop shortcut. The Workspace and the Island open together.
3. Teach a first skill with the [Excel demonstration](#excel-demonstration). No API key is needed for it. For voice and Live Execution, [add your own key](#add-your-api-key).

**Get the code**

```bash
git clone https://github.com/SkyGlide-Team/SkyGlide.git
```

The clone includes the full history and every research branch. List them with `git branch -r`, and see [Build from source](#build-from-source) to run the app from code.

**Check a download (optional).** In PowerShell, compare the result with [`SHA256SUMS.txt`](https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SHA256SUMS.txt):

```powershell
Get-FileHash .\SkyGlide-Windows-Setup.exe -Algorithm SHA256
```

## Overview

Repeating the same desktop task usually means doing it by hand or writing a script. SkyGlide offers a third way: show it once. It records what you did, turns it into steps you can review, and runs those steps again with different values, by text or by voice, in Arabic or English.

| Feature | What it does |
|---|---|
| **Learning by Watching** | Records one demonstration in any program and turns it into editable steps |
| **Persistent skill library** | Saves reviewed skills on your computer, with versions |
| **Reuse with new inputs** | Fills in new names, amounts, rows or sheets from your request |
| **Excel automation** | Writes taught values and formulas by cell address, then reads them back |
| **Live Execution** | Carries out new, untaught requests by looking at the current window |
| **Live voice** | A continuous spoken conversation you can interrupt at any time |
| **Workspace and Island** | A full window plus a small bar that stays on top; both open at startup |

![The Island](desktop/docs/images/island.png)

## Install

**You need** 64-bit Windows 10 or 11, and about 500 MB of free space. Testing was done on Windows 11 only. Node.js, Python and other development tools are not needed.

| Optional | Needed for |
|---|---|
| Desktop Microsoft Excel | Teaching and running Excel skills |
| Google Chrome | Bookmark skills and the web search command |
| Your own Gemini API key and internet | Voice and Live Execution |
| A microphone | Voice |

### Option A: installer (recommended)

1. Download [`SkyGlide-Windows-Setup.exe`](https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Windows-Setup.exe).
2. Open it. The build is not digitally signed, so Windows may show "Windows protected your PC". If you downloaded it from this repository, choose **More info**, then **Run anyway**.
3. Choose **Next**, wait for it to finish, then **Finish**.

It installs for your Windows account only and needs no administrator rights. It adds a desktop shortcut and a Start menu folder with **SkyGlide**, **Set API Key** and **Uninstall SkyGlide**.

### Option B: portable

1. Download [`SkyGlide-Windows-Portable.zip`](https://github.com/SkyGlide-Team/SkyGlide/releases/latest/download/SkyGlide-Windows-Portable.zip).
2. Right-click it and choose **Extract All**. Do not run it from inside the ZIP.
3. Open `SkyGlide.exe` in the extracted folder.

The Workspace and the Island open together. Both options keep your data in `%APPDATA%\skyglide`, so every Windows account has its own skills, history and settings.

**To update,** quit SkyGlide from its tray icon and run the new installer. **To uninstall,** use the Start menu entry. Your skills and key file stay in `%APPDATA%\skyglide` until you delete that folder.

## Add your API key

Teaching skills and running taught Excel skills work without a key. Voice and Live Execution need one. **Use your own key, and never commit or share it.**

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Google may charge for its use.
2. Open **Start menu > SkyGlide > Set API Key**. In the portable version, open `Set API Key.cmd`.
3. Notepad opens your private file, `%APPDATA%\skyglide\.env`. Paste the key after the equals sign and save:
   ```
   GEMINI_API_KEY=your-key-here
   ```
4. Right-click the SkyGlide tray icon, choose **Quit**, and start SkyGlide again.
5. Open **Settings**. The **Provider** line should show `gemini`.

| Before | After |
|---|---|
| ![No key](desktop/docs/images/settings-no-key.png) | ![Key ready](desktop/docs/images/settings-key-ready.png) |

A key alone sends nothing. Press the shield on the Island to choose three separate permissions: sending your voice, acting on your computer, and what is sent from the screen.

## Use SkyGlide

**Start it** from the desktop shortcut. Closing the Workspace leaves the Island and tray icon running. Starting SkyGlide again brings the same Workspace back.

**The interface starts in Arabic.** To change it, open the last item in the Workspace menu (الإعدادات, Settings) and choose **English**.

| Action | How |
|---|---|
| Type a command | Write in the Island or Workspace and press Enter |
| Talk | Press the wave button or `Ctrl+Alt+Space`; press it again to finish |
| Dictate a command | Press the microphone, speak, press again, check the text, press Enter |
| Interrupt | Speak, type, or say «وقفي» |
| Stop the task | `Ctrl+Shift+Backspace` |
| Focus the Island | `Ctrl+Shift+Space` |
| Quit completely | Right-click the tray icon, then **Quit** |

### Teach a skill

1. Open **Learning by Watching** and choose **Any program**.
2. Press **Start recording** and do the task once, at a normal pace.
3. Press **Stop recording**.
4. Review the steps. Mark what **changes each time**, remove anything you do not need, and give the skill a clear name.
5. Press **Save skill**.

![Reviewing recorded steps](desktop/docs/images/review-steps.png)

### Reuse it with different values

Name the skill and give the new values:

- `Run the skill Monthly sales with the values January and 950`
- `نفذي مهارة كشف مبيعات الشهر بالقيم يناير و 950`

SkyGlide shows the plan with your values and waits for approval. If a value is missing, it asks.

![Skill library](desktop/docs/images/skill-library.png)

## Excel demonstration

This takes about three minutes and needs desktop Excel, but no API key.

1. Create a workbook. Put `Month`, `Amount` and `Total` in `A1:C1`, and the number `2` in `E1`. Save it and leave it open.
2. In SkyGlide, choose **Learning by Watching > Any program > Start recording**.
3. In Excel, type `December` in `A2`, `700` in `B2` and `=B2*$E$1` in `C2`. Press Enter after each, then `Ctrl+S`.
4. Press **Stop recording**. The two typed values should be marked as changing. The formula stays part of the method.
5. Name the skill `Monthly sales` and save it.
6. Type `Run the skill Monthly sales with the values January and 950` and approve.
7. Excel should show `January`, `950` and `1900`. SkyGlide reports the values it read back from the workbook.
8. Add `in row 6` to the same request. The formula becomes `=B6*$E$1`: the relative reference moves and the fixed one stays.

![Verified result in the Island](desktop/docs/images/excel-result.png)

## How it works

### Architecture

This diagram shows the application in `desktop/`, not the wider research plan.

```mermaid
flowchart TB
  subgraph PC["Your computer"]
    UI["Workspace, Island and audio"]
    subgraph MAIN["Electron main process"]
      LIVE["Live conversation"]
      TM["Task manager<br/>one task at a time"]
      AG["Live agent<br/>look, decide, act, check"]
      RP["Skill replay"]
      REC["Recorder and learner"]
      POL["Safety rules"]
      PRO["Provider client"]
    end
    NH["Native host<br/>PowerShell and C#"]
    ST[("Skills, runs, recordings<br/>JSON and JPEG")]
    APPS["Windows programs and Excel"]
    CH["Chrome in a separate profile"]
  end
  G["Google Gemini"]
  UI --> LIVE
  UI --> TM
  UI --> REC
  LIVE --> TM
  LIVE <--> G
  TM --> AG
  TM --> RP
  TM --> CH
  AG --> POL
  RP --> POL
  POL --> NH
  REC --> NH
  NH --> APPS
  AG --> PRO
  REC --> PRO
  PRO --> G
  TM --> ST
  REC --> ST
```

### Technology

| Area | Used |
|---|---|
| Desktop | Electron 45, plain HTML, CSS and JavaScript |
| Windows control | UI Automation, `SendInput`, input hooks, screen capture |
| Excel | Excel's object model through COM; ExcelJS for the file-based rule skill |
| Browser | Playwright Core and the Chrome DevTools Protocol |
| Voice | Gemini Live over WebSocket, Web Audio |
| Storage | Local JSON and JPEG files; no database and no SkyGlide server |

### Gemini's role

| Default model | Job | When |
|---|---|---|
| `gemini-live-1` | Hears you, speaks, and passes on requests | During a live conversation |
| `gemini-3.5-flash` | Chooses the next action, checks the final screen, labels a recorded lesson | Live Execution, and after teaching if allowed |
| `gemini-3.5-flash-lite` | Transcribes commands and writes short text | Voice, dictation and some direct commands |

Gemini proposes; the app decides. Gemini Live has one tool, which passes a request to the task manager. It cannot click or open files itself. An OpenAI-compatible provider can be set up for text tasks, but it has not been tested with a real service and has no live voice.

### Local and cloud

| Stays on your computer | Sent to Gemini, only with your permission |
|---|---|
| Recording and building steps | Microphone audio during a live conversation |
| Skill library, history and settings | Your request, recent conversation, saved skill names and example values |
| Matching a request to a skill | Text and controls of the current window |
| Replaying and checking Excel cells | A picture of that window, if you choose pictures |
| Safety rules, stop and approval | After teaching: the steps, typed text and up to 8 pictures |

### Learning by Watching

```mermaid
flowchart LR
  A["You do the task once"] --> B["Clicks, keys, controls<br/>and Excel cell changes"]
  B --> C["Steps built locally"]
  C --> D["Optional: Gemini adds<br/>names and notes"]
  D --> E["You review and edit"]
  E --> F["Saved as a version"]
```

Steps are stored as controls and cells, not screen positions. It is not video learning: pictures are kept for your review. Gemini may label or group recorded steps, but the app rejects any step that was not recorded. Password fields are never recorded.

### Dynamic Skill JSON

A shortened example with fictional values:

```json
{
  "name": "Monthly sales",
  "goal": "workflow",
  "versions": [{
    "n": 1,
    "params": [
      { "name": "value1", "label": "Month", "type": "string", "required": true, "example": "December" }
    ],
    "steps": [
      { "id": "s2", "action": "fill", "param": "value1", "required": true, "provenance": "observed",
        "target": { "role": "DataItem", "name": "A2", "app": "EXCEL" },
        "cell": { "sheet": "January", "kind": "text", "header": "Month" } },
      { "id": "s4", "action": "fill", "required": true, "provenance": "observed",
        "target": { "role": "DataItem", "name": "C2", "app": "EXCEL" },
        "cell": { "sheet": "January", "kind": "formula", "formula": "=B2*$E$1", "refs": ["B2", "$E$1"] } }
    ],
    "digest": "<SHA-256 of this version>"
  }]
}
```

Each edit creates a new version. The digest detects a damaged or changed version; it is not a security signature. The shape is defined by `desktop/src/core/store.js` and `desktop/src/agent/workflow.js`.

### Persistent Memory

| Kept after a restart | Not kept |
|---|---|
| Skills and versions, task history, recordings, settings | The conversation: up to 6 recent items for 30 minutes, in memory only |

### Finding, filling, running and checking a skill

1. **Find.** The request is matched to skill names and aliases with Arabic-aware text matching. A tie asks you to choose.
2. **Fill.** Named, quoted or listed values are read locally. Gemini helps only if something is missing and you allowed it.
3. **Approve.** You see the plan. A correction cancels the earlier approval.
4. **Run.** Excel cells are written by address. Other controls are found again by role and name. An unclear target is never guessed.
5. **Check.** Written cells are read back from Excel. Bookmarks and files are also read back. For open-ended tasks, Gemini looks at the final screen, which is weaker evidence.

## What the team built

- **Reviewed method transfer.** One demonstration becomes an editable, versioned skill in which fixed steps and changing values are kept apart.
- **Excel learning from the workbook itself,** including formulas, relative and fixed references, and reuse on other rows or sheets.
- **Interruptible Arabic voice control.** Local speech detection pauses the work before the cloud replies, and a correction cancels an old approval.
- **Results before claims.** The spoken answer comes from the task result, and a filter holds back success claims that contradict it.
- **Research tracks** on computer use, skill learning, shared reasoning and Arabic interaction, with their own evidence in the [handbook below](#research-and-engineering-handbook).

Gemini, Electron, Playwright and ExcelJS are third-party components. Learning from demonstrations is an established field; see the [prior work review](docs/RESEARCH_CONTRIBUTIONS.md).

## Privacy and security

- Every permission is off on a new profile, and withdrawing one takes effect at once.
- Your key stays in your own file and is sent only to the provider. It is never included in a release.
- Deleting, sending, buying and publishing wait for your approval. Terminals, password fields and system tools are refused. The filter works on control names, so an unusually named button can get past it.
- **Skills, history and recordings are stored unencrypted** and do not expire. Recordings can be deleted in the Privacy center. Avoid teaching with confidential data.
- Never commit `.env`, recordings or `skyglide-data`.

## Test results

Version 0.1.0, tested on 30 December 2026 on one Windows 11 computer, using the unpacked release files.

| Area | Result | Evidence type |
|---|---|---|
| Unit tests | ✅ 122 of 122 | Automated |
| Installer: install, shortcuts, single running copy, blocked while running, uninstall | ✅ Passed | Real installer; app started with an empty test profile |
| First start: both windows open, empty library, every permission off | ✅ Passed | Empty test profile |
| Own key file read; key not exposed to the interface | ✅ Passed | Fake key, not sent to Google |
| Excel teaching and reuse | ✅ 6 of 6 checks | Real Excel, no model |
| Excel file rule, both engines | ✅ 3 of 3 checks each | ExcelJS and real Excel |
| Live Execution, correction, stop | ✅ 6 of 6 checks | Real Excel, **scripted model** |
| Saved skill by Arabic voice | ✅ 3 of 3 checks | **Real Gemini**, synthesized speech, one run |
| Untaught Excel task by Arabic voice, with correction and interruption | ✅ 7 of 7 checks | **Real Gemini**, synthesized speech, one run |
| Permissions and lost connections | ✅ 9 of 9 checks | Local stand-in for Gemini |
| Chrome bookmarks and practice board | ✅ 5 of 5 and 9 of 9 checks | Real Chrome; local practice page |
| Island, branding, frosted glass, separate direct commands and skills | ✅ 14, 6, 4 and 3 checks | Real windows and screenshots |

**Not tested:** a second computer, a separate Windows account, Windows 10, a person speaking into a physical microphone, spoken English commands, and a real OpenAI-compatible service. One passing run with real Gemini shows that a path works; it is not a success rate.

## Known limitations

- The app is not digitally signed, has no automatic updates and runs on Windows only.
- Live Execution depends on the model. Its success rate across many tasks and programs has not been measured.
- A skill comes from one demonstration. It has no loops or conditions, and does not learn scrolling.
- Skills outside Excel may stop if a program hides its controls or changes their names.
- Values written by an Excel skill may not be undoable with `Ctrl+Z`.
- Programs running as administrator cannot be controlled.
- Older Windows versions show a solid panel instead of frosted glass (Windows 11 22H2 or later is needed).

## Troubleshooting

| Problem | Try this |
|---|---|
| "Windows protected your PC" | The build is unsigned. Choose **More info > Run anyway** if it came from this repository |
| Download shows "404" | Open the [latest release](https://github.com/SkyGlide-Team/SkyGlide/releases/latest) and choose the file under **Assets** |
| Provider says "Not configured" | Check that the file is `%APPDATA%\skyglide\.env`, then quit from the tray and restart |
| Voice does not start | Check the key, the voice permission, and Windows **Settings > Privacy > Microphone** |
| `Ctrl+Alt+Space` does nothing | Another program uses it. Press the wave button instead |
| Setup says SkyGlide is running | Quit it from the tray icon, then press **Retry** |
| Excel is reported as busy | Finish editing the cell or close the open dialog |
| Skill asks for a value | Use its label, quotation marks, or "with the values … and …" |

## Build from source

You need Windows, [Node.js](https://nodejs.org) 22.12 or later and [pnpm](https://pnpm.io).

```powershell
git clone https://github.com/SkyGlide-Team/SkyGlide.git
cd SkyGlide\desktop
pnpm install
pnpm start            # run from source
pnpm test             # unit tests
pnpm run package      # portable folder in desktop/release
```

To make the ZIP and the installer, unpack [NSIS](https://nsis.sourceforge.io/Download) 3 and run:

```powershell
node scripts/make-release.js --build release\<folder> --nsis <path>\makensis.exe
```

For development, copy `.env.example` to `.env`. More detail is in [`desktop/docs/DESKTOP_APP.md`](desktop/docs/DESKTOP_APP.md).

| Folder | Content |
|---|---|
| [`desktop/`](desktop) | The Windows application, tests and packaging |
| [`docs/`](docs) | Research, architecture and evaluation handbook |

## License

The team's original work is released under the [MIT License](LICENSE), Copyright (c) 2026 SkyGlide Team. You may use, change and share it, including commercially, if you keep the copyright notice. It comes with no warranty.

- **Third-party work keeps its own license.** `vendor/localdive`, found in the Track A and integration branches, is [LocalDive](https://github.com/EschatiaLabs/localdive) under Apache-2.0. The app's npm packages, Electron and Chromium keep theirs. Models and datasets named in the handbook have separate terms.
- **The SkyGlide name and logo** are not covered by the MIT License.

---

# Research and engineering handbook

*The team's original README follows, with only its final status line updated. It describes the research tracks and the proposed wider system. Some parts, such as Qwen, SQLite and macOS support, are not in the desktop application above.*

**An Arabic-first desktop agent that learns a user's method from video, adapts it to a new request and checks the result.**

[Handbook PDF](docs/exports/SkyGlide-Handbook.pdf) · [Offline HTML](docs/exports/SkyGlide-Handbook.html) · [رسالة الفريق بالعربي](docs/TEAM_AR.md) · [Run the first check](docs/START.md) · [Models and hardware](docs/MODELS.md) · [Evaluation and data](docs/EVALUATION.md)

> **Integration in progress · Windows and macOS targets.** The root README maps work across separate branches. The reproducible first run uses a mock desktop, a reviewed test skill and two Arabic folder names. It needs no API key. A full video-to-desktop run remains an acceptance goal.

**The demo we want.** Show SkyGlide how to make a folder through Chrome's Organize menu. Later ask “سوّي لي مجلد بالمفضلة باسم دراستي بنفس طريقتي”. Move the control, then say “لا، سمّه مصادري” before Save. A pass requires the demonstrated route, a new approval and exactly one new folder called **مصادري** in the intended parent. A separate STOP trial must leave no new folder when stopped before commit.

## Engineering handbook

[Executive brief](docs/PROJECT_OVERVIEW.md) · [الدليل التنفيذي بالعربي](docs/TEAM_GUIDE_AR.md) · [20 editable flowcharts](docs/diagrams/README.md) · [Sources](docs/REFERENCES.md)

**First research decision.** Use Chrome to establish real execution and a two-route practice board to measure learning. If the executor offers only one route, it can appear to follow the user even without a demonstration. Switch the demonstration while keeping both routes available.

| Start with | Then inspect |
|---|---|
| [Current evidence](docs/CURRENT_STATE_AUDIT.md) · [Six upstreams](docs/UPSTREAM_COMPARISON.md) | [System design](docs/SYSTEM_ARCHITECTURE.md) · [Technical tradeoffs](docs/TECHNOLOGY_DECISIONS.md) · [Decision records](docs/decisions/README.md) |
| [🟢 A](docs/tracks/TRACK_A_COMPUTER_USE.md) · [🔵 B](docs/tracks/TRACK_B_SKILL_LEARNING.md) · [🟠 C](docs/tracks/TRACK_C_SHARED_BRAIN.md) · [🟣 D](docs/tracks/TRACK_D_INTERACTION.md) | [Interfaces and JSON](docs/INTEGRATION_CONTRACTS.md) · [Voice](docs/LIVE_PROTOCOL.md) · [Prompt library](docs/SYSTEM_PROMPTS.md) |
| [Model register](docs/MODEL_SELECTION.md) · [Compute budget](docs/HARDWARE_AND_COMPUTE.md) | [Training decisions](docs/TRAINING_STRATEGY.md) · [Data cards](docs/DATASETS.md) |
| [Prior work](docs/RESEARCH_CONTRIBUTIONS.md) · [Paired evaluation](docs/EVALUATION_PLAN.md) | [4, 8 and 12 week schedules](docs/IMPLEMENTATION_ROADMAP.md) · [Issue queue](docs/TEAM_RESPONSIBILITIES.md) · [Risks](docs/RISK_REGISTER.md) · [Deployment](docs/DEPLOYMENT.md) |

## Who builds what

| Track | First task | Hand off when… |
|---|---|---|
| 🟢 **A** **Wiam · Computer Use** | [Run A/C in mock mode](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/README.md), then validate one real Windows window. Repeat on Mac. | B can decode a consented clip and C can receive fresh evidence before and after one authorized action. |
| 🔵 **B** **Lujain · Learning & Skills** | [Run the discovery tests](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RUN_RESEARCH.md). Review one clip with A and mark required versus variable steps. | C gets a reviewed version with typed inputs, allowed method, expected effects and evidence references. |
| 🟠 **C** **Leen · Shared Brain** | [Inspect the dynamic adapter](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/docs/track_c/DYNAMIC_SKILLS_RFC.md). Freeze the current planner baseline before comparing neural decisions. | D can interrupt, A receives at most one authorized action and C reconciles its actual effect. |
| 🟣 **D** **Atheer · Interaction & Privacy** | [Exercise new, modify and cancel](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/track_d/demo_contract.py). Wire local input onset and STOP before adding audio. | C gets a versioned intent with opaque references. A gets revocable window consent. Users see what changed and can interrupt. |

Names follow branch authorship. The deliverables above are proposed coordination points. Use [branch setup and check commands](docs/START.md) before running any track.

## How the parts fit

![SkyGlide target architecture. D grants consent, A captures video, B reviews the skill and C binds it. During execution C uses intent and UI evidence, authorizes one action and reconciles the result.](docs/figures/architecture.svg)

### Teach mode

1. 🟣 **D** + 🟢 **A** The user selects **one window** and approves recording. A records a silent MP4 and `frames.json` locally. Use the manifest to align evidence with elapsed time. Sampled frames alone cannot reliably reveal which control was clicked.
2. 🟢 **A** + 🔵 **B** Add a consented event timeline for role, action and observed state change. Use the same monotonic clock, exclude keystrokes and secret values, and label inferred steps. Keep the video as the primary demonstration. The timeline is proposed.
3. 🔵 **B** Segment the demonstration, identify the goal and ask the reviewer which steps must be preserved. Replace the demonstrated name with a typed slot. Save a versioned candidate, provenance and expected effects in local memory.
4. 🔵 **B** + 🟠 **C** Approve an exact version. C checks supported actions and observable effects against A's capabilities. Unsupported steps stay pending review. A new candidate cannot grant itself permission to run.

### Live mode

1. 🟣 **D** Accept text first. Optional Gemini Live adds speech and approved screen context. Bind literal values locally, then send `IntentUpdate` with opaque slot references to C.
2. 🟠 **C** + 🔵 **B** Retrieve by task and scope, bind the reviewed version and new arguments, then enforce required method steps. If two reviewed methods fit “بطريقتي”, ask the user to choose. Keep that version for the task.
3. 🟢 **A** + 🟠 **C** Read the approved window. Rank permitted choices using the proposed decision model. Use C's existing planner as the comparison baseline and for multi-step reasoning. A different state representation can sit behind the same interface.
4. 🟠 **C** + 🟣 **D** + 🟢 **A** Validate the exact action against the latest intent, observation and local approval. A rechecks the window and target immediately before acting. One dispatch at a time.
5. 🟢 **A** + 🟠 **C** + 🟣 **D** Return `ActionResult` and a new `Observation`. Compare them with the expected effect. Report uncertainty if proof is missing. A Save that may have committed must be reconciled before any further action.

## Where the design comes from

| Owner | Source and reusable mechanism | SkyGlide choice |
|---|---|---|
| 🟢 **A** | **LocalDive** [UIA](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/a11y/uia.py), [AX](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/a11y/ax.py), [architecture](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/docs/architecture.md) | Keep the vendored desktop foundation at `cc99a8b`. SkyGlide scopes actions to the approved window and records evidence. Existing vendor modules remain available. Vendoring alone does not activate voice, planning or vision. |
| 🟢 **A** | **Freefall** [ring buffer](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/capture/ring.py), [change filtering](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/capture/gate.py), [Windows capture](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/clients/windows/src/win/capture.rs) | Extend A's native window recording into a shared continuous stream. Keep a bounded recent buffer, retain timestamps, sample changes for inference and preserve the teaching timeline. Windows is [upstream preview](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/README.md). |
| 🟢 **A** | **Freefall** [resolver](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/resolve.py) and **LocalDive** [Deixis profile](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/src/localdive/models.toml) | Resolve by role, name, parent and window first. Test a visual model on the newest permitted region when accessibility is insufficient. Ambiguity blocks execution. |
| 🔵 **B** | **Team** [Excel pilot](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/TRACK_B_EXCEL_HANDOFF.md) and [video research](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RESEARCH_V06.md) | Extract reusable skills and verify method adherence on held-out demonstrations. Treat generated conditions as hypotheses for review. |
| 🟠 **C** | **Freefall** [typed decisions](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/decide/base.py) and **LocalDive** [option scoring](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/docs/architecture.md) | Benchmark a learned choice among bounded actions. Do not use the local heuristic fast path as the target decision engine. |
| 🟠 **C** | **Team** [planner](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/planner.py), [dynamic binding](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/dynamic_binding.py), [driver](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/intelligence/runtime_driver.py) | Keep bounded uniform-cost search as a measured baseline. Planner and world-model selection remain open. |
| 🟣 **D** | **Freefall** [live session](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/agent.py) and [Gemini adapter](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/src/freefall/live/gemini.py) | D owns conversation, privacy and interruption. A supplies approved video. C owns task decisions. Model tool calls never bypass the local gate. |

The original roadmap also named Playwright, Microsoft Hybrid Computer Use and StreamingVLM. Keep these as evaluation or research alternatives. The first desktop acceptance path uses native UIA/AX with a local video pipeline. Preserve [LocalDive's Apache-2.0 license](https://github.com/EschatiaLabs/localdive/blob/cc99a8bb12fb1592421b7d0d9be670f18c0f488a/LICENSE) and review applicable notices before reusing [Freefall MIT code](https://github.com/walidboulanouar/freefall/blob/5b2430cd1ff8417cf43e6cdbc0bb0ecd66b7436e/LICENSE). Freefall links describe design references.

## Neural fast decisions

![Fast decision flow. A and D provide evidence. C ranks permitted options or replans. The local revision gate checks every proposal before A resolves a target and executes.](docs/figures/decision-loop.svg)

**Proposed experiment.** C supplies a short list of capability-checked action IDs plus `REPLAN`, `ASK` and `VERIFY`. The model selects one ID. C validates membership, revisions, preconditions and evidence. Invalid, late or uncertain replies cause a hold or clarification. STOP, expiry and approval checks stay deterministic and local.

| Stage | First experiment | Comparison |
|---|---|---|
| 🟢 **A** Capture and grounding | Native video and UIA/AX, then local Deixis 0.8B | Qwen3-VL-2B or UI-TARS-1.5-7B on reviewed targets |
| 🔵 **B** Extraction and memory | Qwen3-VL-4B-Instruct NF4 on a lab GPU, SQLite for reviewed candidates | Qwen3-VL-2B and multilingual retrieval against exact aliases |
| 🟠 **C** Neural choice | Gemini Decision 2 API on approved synthetic facts, or Nemotron Decision 8B on compatible hardware | Small local Qwen constrained to the same choices. Measure whether inference saves total time. |
| 🟠 **C** Planning and state | Current symbolic search with evidence-backed facts | Compare constrained Qwen proposals under the same execution gate. The team has not selected a replacement. |
| 🟣 **D** Arabic interaction | Text and local STOP, then consented Gemini Live Duplex 1 | Gemini Live 1 for multilingual trials and local Qwen3-ASR plus an Arabic voice |
| 🟢 **A** + 🟠 **C** + 🟣 **D** Safety and verification | Host checks, exact targets and independent postconditions | Models can flag uncertainty. Only the trusted host can authorize a change. |

**No training is required for the first integration.** Use a 16 GB laptop for the host and tests. Start with one 4-bit Qwen3-VL-4B job at a time on a T4-class lab GPU using approved synthetic evidence. The Nemotron checkpoints need different hardware. See [model cards, privacy routes, RAM/VRAM estimates and alternatives](docs/MODELS.md).

## What the team has demonstrated

| Evidence | Result | Boundary |
|---|---|---|
| 🟢 **A** [Desktop handoff](https://github.com/SkyGlide-Team/SkyGlide/blob/d2e7196647a023008bc571db04c4c4c9e1fb2d16/docs/TRACK_A_HANDOFF.md) | Reported Windows Chrome folder creation with an Arabic name in an English UI. Windows UIA and macOS AX backends exist. | Real Mac execution and native recording acceptance on both systems remain open. |
| 🔵 **B** [NB04–06](https://github.com/SkyGlide-Team/SkyGlide/blob/c4bf1a251ef633199e213d7b0bd7ff193d97c220/research/RESEARCH_V06.md) | Enhanced interpreter passed 6/6 eligible synthetic variations. Strict target grounding passed 0/2 in the Sheets/Docs pilot. Operator-assisted transfer passed 1/2. | Generalization to real applications remains unproven. |
| 🟠 **C** [Qwen evaluation](https://github.com/SkyGlide-Team/SkyGlide/blob/6c54f2c4320e87862792821fa24d9ede55d41e8a/docs/track_c/QWEN_BRAIN_FULL_V2.md) | Qwen reactive 17/28 tasks, Qwen + symbolic planner 18/28. Wrong commits 2/28 and 0/28 respectively. | Authored software scenarios with text inference. No live desktop timing or proof of superiority. |
| 🟣 **D** [Arabic text evaluation](https://github.com/SkyGlide-Team/SkyGlide/blob/11ba24f22d400b38c694042a0b88cf49c6a3ef61/evaluation/track_d/reports/README.md) | 64/100 raw, 80/100 after the state guard, including 26/40 Saudi commands after guarding. | Development prompts. Speech and live interruption still need evaluation. |
| 🟢 **A** + 🟠 **C** [Acceptance report](https://github.com/SkyGlide-Team/SkyGlide/blob/048f4346c008103b9148ff9c4a74206194e40f54/integration/ac_handoff/mock_report.json) | Stale approval rejected, one Save, zero old-name and one corrected-name folder. | Mock backend, fixture skill and literal inputs. No D, video learning or model inference. |

## Milestones and release evidence

![Acceptance plan. Teach a route once, freeze it and request it with new words, a moved control and a corrected value. Score the outcome and the method separately.](docs/figures/acceptance.svg)

| Gate | Owners | Evidence required to close |
|---|---|---|
| 1 · Supervised desktop | 🟢 **A** 🟠 **C** 🟣 **D** | Repeat the mock correction on a disposable Windows profile with local approval and STOP. Record an independent count and the revision trace. |
| 2 · Video to skill | 🟢 **A** 🔵 **B** 🟠 **C** | Decode a real clip, review a candidate and bind its exact version to supported actions without manually substituting a fixture. |
| 3 · Arabic transfer | 🔵 **B** 🟠 **C** 🟣 **D** 🟢 **A** | Execute fresh Arabic commands on a changed layout, compare outcome and route to frozen baselines, reject wrong scope. |
| 4 · Neural routing and voice | 🟠 **C** 🟣 **D** 🟢 **A** | Compare decision accuracy, end-to-end latency and wrong effects. Run Saudi duplex and interruption trials including a disconnected provider. |
| 5 · Platform parity | 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** | Repeat the same cases on macOS and Windows, publish separate denominators and document failures. |

### Suggested sequence for four people

| Iteration | 🟢 A · Wiam | 🔵 B · Lujain | 🟠 C · Leen | 🟣 D · Atheer |
|---|---|---|---|---|
| 1 · Establish the baseline | Verify a disposable Windows window and request Mac access | Mark one clip with fixed and variable steps | Reproduce the mock and publish the capability checklist | Test local approve, correct and stop |
| 2 · Connect evidence | Deliver a native clip and a live observation | Freeze a reviewed skill with evidence | Bind the reviewed version and reject unsupported steps | Connect task-local slots to the host |
| 3 · Challenge the system | Move controls, vary DPI and test AX | Score method adherence independently | Compare neural choices in shadow mode | Test Saudi paraphrases, consent and overlapping speech |
| 4 · Repeat and report | Repeat on both systems | Hold out a second method or document the limitation | Compare paired results and failure traces | Verify interruption timing and user feedback |

Treat these as work packages. Re-estimate after the first native capture and the first Mac session. Run gates 1 and 2 in parallel. D can test input handling and C can benchmark neural choices offline while A validates the desktop. [Experiment design, datasets and training triggers](docs/EVALUATION.md) · [Team runbook and interfaces](docs/START.md)

## Privacy and collaboration

- 🟣 **D** + 🟢 **A** Keep capture off until consent. Restrict context to the selected window. Stop on revocation and discard staged media. Block password fields and unknown scopes.
- 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** Keep raw recordings, credentials, task literals, private traces, model weights and API keys out of Git. Use fictional data. Remote notebooks and team GPU servers cross a device boundary too.
- 🟢 **A** 🔵 **B** 🟠 **C** 🟣 **D** Open a track PR with the commit, platform, evidence type, test counts, remaining risk and next handoff. Update the table above only when a reproducible result changes.

**Team** · Wiam · Lujain · Leen · Atheer

Open-source research project under active development.
