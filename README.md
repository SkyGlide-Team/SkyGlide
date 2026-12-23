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

SkyGlide carries the [Apache-2.0 Localdive source at `cc99a8b`](https://github.com/EschatiaLabs/localdive/tree/cc99a8bb12fb1592421b7d0d9be670f18c0f488a) in `vendor/localdive`. Edit that copy when Track A needs an upstream change. Commit and push the changes on `track-a/localdive-integration` so the team can review them in this repository.

From the SkyGlide root on Windows, use Python 3.11 or later:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\vendor\localdive
.\.venv\Scripts\localdive.exe --version
```

The version check verifies the installed checkout. The next integration milestone is to connect the Track C v0.3 action and result contract to an approved-window Localdive adapter, starting with synthetic tests for stale targets, denied actions and cancellation.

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

## Proposed Technology Stack

| Component | Technology |
|---|---|
| Browser Execution | Playwright |
| Desktop Execution | Microsoft Hybrid Computer Use |
| Visual Understanding | Qwen3-VL-4B-Instruct |
| Speech Recognition | Qwen3-ASR-0.6B |
| Streaming Vision | StreamingVLM |
| Skill Memory | Custom Implementation |
| Adaptive Execution | Custom Implementation |
| Privacy Guard | Custom Implementation |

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
