# SkyGlide

> Beyond automation — an intelligent agent that observes, learns, adapts, and acts.

## Overview

SkyGlide is an Arabic-first adaptive computer-use agent designed to learn from human demonstrations, reuse skills, and adapt to changing instructions while prioritizing user privacy.

## Core Features

- Learning from human demonstrations
- Visual understanding and computer interaction
- Reusable skill memory
- Adaptive execution and dynamic replanning
- Arabic and Saudi dialect understanding
- Voice-based interaction
- Privacy-aware execution

## Track A · Localdive

SkyGlide carries the [Apache-2.0 Localdive source at `cc99a8b`](https://github.com/EschatiaLabs/localdive/tree/cc99a8bb12fb1592421b7d0d9be670f18c0f488a) in `vendor/localdive`. SkyGlide's execution contract and task state live in `skyglide/`. The vendored patch adds an opt-in UI Automation method that acts on a control's identity within the approved window.

From the SkyGlide root on Windows, use Python 3.11 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\vendor\localdive
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe -X utf8 -m pytest -q tests
```

Track A includes a UI Automation profile for the English Chrome bookmark manager on Windows. Open Bookmark Manager with Ctrl+Shift+O, select **Bookmarks bar**, and pass the HWND selected by the user to `WindowsBookmarks(hwnd, CHROME_BOOKMARKS)`. The selected Chrome window must be in the foreground. Use a disposable Chrome profile for integration checks.

Chrome exposes the name field and bookmark list separately. Track A verifies the entered text in the Add Folder dialog and confirms that a new row with the exact name appears after the locally approved Save. If the outcome cannot be verified after Save commits, Track A reports `unverified` and does not retry.

## Architecture

```mermaid
flowchart LR
    user["User on Windows"] <-->|"Live audio and barge-in"| voice["D · Gemini Live Duplex"]
    user -->|"Approved screen video"| learning["B · Demonstration analysis"]
    learning -->|"Reviewed skill"| memory["Versioned skill memory"]
    memory --> planner["C · Adaptive planner"]
    voice <-->|"IntentUpdate and TaskState"| planner
    planner -->|"Action proposal"| runtime["A · SkyGlide runtime"]
    user -->|"Window selection and Save approval"| runtime
    runtime -->|"Observation and ActionResult"| planner
    runtime <-->|"Scoped UI Automation"| desktop["Localdive · Windows desktop"]
```

- **D · Conversation.** The proposed Gemini Live Duplex session streams the microphone and approved screen view. It sends typed intent updates to C. The local host invalidates a pending A action on interruption and accepts a replacement intent only after C settles the new revision.
- **B · Learning.** Qwen3-VL-4B is the initial candidate for analyzing locally recorded demonstration video. B produces a reviewed skill with semantic steps, inputs and verification criteria.
- **C · Planning.** C retrieves the reviewed skill from versioned SQLite memory and proposes one action for the current observation. The phase-one runtime supports the four `bookmarks.create_folder` operations in contract v0.3.
- **A · Execution.** The trusted local host creates a `FolderRuntime` for an approved window and current task. It binds the intent revision and local slot, calls `observe()`, and calls `release(action, approval)` after independently authorizing that exact proposal. On Save, `approval` comes from the local confirmation UI. `execute(action)` returns the fresh observation and result. `cancel()` revokes work before it reaches UI Automation. The Windows backend uses UIA Invoke/Value patterns and fails closed when a control or postcondition cannot be verified.

Track A exposes the same runtime port on Windows and macOS. The Windows backend uses UI Automation and Windows Graphics Capture. The macOS backend uses Localdive Accessibility and ScreenCaptureKit. See [the Track A handoff](docs/TRACK_A_HANDOFF.md) for setup and the status of native validation on each platform.

## Development Roadmap

- [x] Text-Based Agent — Initial Prototype
- [ ] Privacy Guard
- [ ] Visual Understanding
- [ ] Learning from Visual Demonstrations
- [ ] Skill Memory & Generalization
- [ ] Adaptive Execution
- [ ] Voice Recognition
- [ ] Real-Time Interaction
- [ ] System Integration
- [ ] Final Benchmark

## Technology Stack

| Component | Technology |
|---|---|
| Browser and desktop execution on Windows | Localdive UI Automation and SkyGlide's scoped runtime |
| Live conversation and screen context | Gemini Live Duplex, proposed |
| Demonstration video analysis | Qwen3-VL-4B-Instruct, proposed |
| Reviewed skill memory | Versioned SQLite with JSON skill records |
| Adaptive planning | SkyGlide Action/Observation contract v0.3 |

## Research Contribution

Our main contribution focuses on learning reusable skills from human demonstrations, skill generalization, and state-aware adaptive execution.

## Privacy by Design

- Restricted application access
- User approval for sensitive actions
- No unauthorized screen or audio recording
- No storage of personal credentials
- Local processing whenever feasible

## Team

- Lujain
- Wiam
- Atheer
- Leen

## Project Status

Under active development.

Private repository for team collaboration.
