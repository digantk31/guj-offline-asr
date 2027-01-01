# guj-offline-asr (`DFlow`)

**100% offline Gujarati, English, and mixed Gujarati–English ("Gujlish") voice dictation for Windows — built for writing directly in Microsoft Word with zero cloud, zero telemetry, and zero subscriptions.**

> Speak naturally with one hand → get punctuated Gujarati & English pasted straight at your cursor (Word, Notepad, browsers, editors).

![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(64--bit)-0078D6?style=flat-square)
![Release: v1.1.0](https://img.shields.io/badge/Release-v1.1.0-18181B?style=flat-square)
![Python: 3.11–3.14](https://img.shields.io/badge/Python-3.11%E2%80%933.14-3776AB?style=flat-square)
![Mode: 100% Offline](https://img.shields.io/badge/Privacy-100%25%20Offline-10B981?style=flat-square)
![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)

**Download:** **[`DFlow-Setup-1.1.0-Offline.exe` (~727 MB)](https://github.com/digantk31/guj-offline-asr/releases/tag/v1.1.0)** — one-click Windows installer (no Python, no admin prompt, no internet needed after download).

---

## Features

- **Gujarati + English + Mixed Gujlish** in a single dictation pass (no manual language switching).
- **Automatic offline punctuation & English casing** (`.`, `,`, `?`, `:`, `-`, capital `I`, sentence starts, `I'm`).
- **Warm-white modern desktop UI** inspired by Wispr Flow with **3 clean sidebar views**:
  - **Home** — *Today's Dictations* timeline (**ON by default**, RAM-only, search, one-click Copy & Paste) + summary card.
  - **Settings** — visual Speech Engine cards (`Shruti` / `SraVaani 1.5` / `TinyASR`), **Auto-detect Microphone** (prefers Bluetooth / USB / wired headset), shortcut picker, and **5 clean ON/OFF switches** with **English + ગુજરાતી `?` help popups**.
  - **Guide & Privacy (`મદદ અને પ્રાઇવસી`)** — plain bilingual handbook & Microsoft Word privacy checklist.
- **Single sleek floating mic pill** (`WS_EX_NOACTIVATE` — never steals focus from Word) with **3 magnetic snap zones** (**Left**, **Right**, **Bottom** — flips horizontal at bottom!) and a clean white popup menu showing **`Mic in use:`**.
- **Zero-conflict one-handed shortcuts** — no `Alt` menu-bar hijack, no `Ctrl+Space` Word reset, no `Ctrl+Shift+X` Strikethrough clash, no Claude `Ctrl+Alt+Space` clash.
- **Long Session hands-free mode** (up to 60 min) with background pause-aware chunk transcription.
- **Fast Low-RAM Standby** — closes `X` to the floating pill, keeps the mic closed, unloads models after 10 min idle, and **wakes both ASR + auto-punctuator in parallel** the instant you press the hotkey.
- **Strict privacy** — telemetry hard-disabled before imports, audio lives in RAM only, history is RAM-only (wiped on exit), and Unicode clipboard paste preserves your previous clipboard text.

---

## How It Works (High Level)

```mermaid
flowchart LR
    A["Microphone\n(Auto-detect BT/USB/Wired\n16 kHz Mono, RAM only)"] --> B["Hybrid Hotkey\nor Floating Pill"]
    B --> C{"Speech Engine\n(Local CPU)"}
    C -->|"Fast / Gujlish"| D["Shruti Gujarati\n(28.4 MB, Cactus)"]
    C -->|"Pure Gujarati"| E["SraVaani 1.5\n(479.4 MB, sherpa-onnx)"]
    C -->|"Tiny / Built-in Punct"| T["TinyASR (Telegram)\n(43.7 MB, tinyasr.dll)"]
    D --> F["Auto Punctuation\n(mmBERT INT8 ONNX)"]
    E --> F
    T --> G["UTF-16 Clipboard\nSave -> Ctrl+V -> Restore"]
    F --> G
    G --> H["Microsoft Word\nor Active App"]
```

For full technical diagrams (hotkey state machine, Low-RAM standby lifecycle, parallel pre-warm, and long-session chunking), see **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

---

## Quick Start

### Option 1 — One-Click Windows Installer (Easiest, Like Wispr Flow)
Download **`DFlow-Setup-1.1.0-Offline.exe`** from **[Release `v1.1.0`](https://github.com/digantk31/guj-offline-asr/releases/tag/v1.1.0)** (or run your local build at `installer\output\DFlow-Setup-1.1.0-Offline.exe`).
- **No Python, no pip, no admin prompt, and no internet required.**
- Installs per-user into `%LOCALAPPDATA%\Programs\DFlow` with Desktop, Start Menu, and optional Windows Startup shortcuts, plus clean uninstall via Windows *Settings → Apps*.
- Includes all 4 offline models (`Shruti`, `SraVaani 1.5`, `TinyASR`, `Horizon Punctuation`) + bundled `libcactus.dll` & `tinyasr.dll`.
- *(Unsigned community build: if Windows SmartScreen prompts, click **More info → Run anyway**.)*

### Option 2 — Run from Source
1. Double-click **`Start DFlow.bat`** (no console window; use `Start DFlow (Debug).bat` for logs).
2. The floating mic pill appears on the right edge of your screen (slate dot = **Low-RAM Standby**, ~0% CPU).
3. Click inside **Microsoft Word** (or any text field) and dictate!

### Option 3 — Fresh Developer Setup
1. Install **Python 3.11–3.14 (64-bit)** with **"Add python.exe to PATH"** checked.
2. Stage `runtime\tinyasr\tinyasr.dll` once (see **[Building `tinyasr.dll` from Source](docs/INSTALLATION.md#building-tinyasrdll-from-source)** — already bundled in the `.exe` installer).
3. Double-click **`Setup DFlow.bat`** (creates `.venv`, installs dependencies, downloads ~840 MB of local models with SHA-256 checks, caches Shruti's native runtime, and runs the offline smoke test).
4. To rebuild the standalone `.exe` installer yourself: run `powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version 1.1.0`.

See **[docs/INSTALLATION.md](docs/INSTALLATION.md)** for manual commands, slim vs offline installers, and Windows Firewall hardening.

---

## Shortcuts & Controls

| Action | Shortcut / Button | Behavior |
| :--- | :--- | :--- |
| **Short dictation** | **Hold `Left Ctrl + Left Shift`** → speak → **release** | Records immediately (after 140 ms chord debounce), transcribes, punctuates, and pastes at your cursor. |
| **Long session (hands-free)** | **Double-tap `Left Ctrl + Left Shift`** *(or click the **mic pill**)* | Locks recording with background pause chunking until you tap **`Left Ctrl + Left Shift`** or click **`Done`**. |
| **Cancel without pasting** | **`Esc`** or **`✕`** on the pill | Discards audio and cancels any in-flight chunks silently. |
| **Dock floating pill** | **Drag the mic pill** | Snaps magnetically to **Left edge**, **Right edge**, or **Bottom center** (flips horizontal). |
| **Hide to floating pill** | Click **`X`** on the window | Keeps the floating pill & tray icon running in Low-RAM standby. |
| **Exit completely** | Pill `⋯` menu → **`Quit DFlow`** *(or sidebar / tray)* | Stops hotkey hook, mic, pill, tray, and unloads all models. |

> **Zero clashes:** A 140 ms hold debounce ensures `Ctrl+Shift+X/V/T/N/S/Z/Space/Arrows` work completely normally (no Strikethrough toggle, no Word formatting reset, no Claude `Ctrl+Alt+Space` clash, no pill flash). No `Alt` key is used, so Notepad/Word menu bars never steal focus.

---

## System Requirements

| Tier | OS | CPU | RAM | Storage | GPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Minimum** | Windows 10/11 (64-bit) | 4-core x64 CPU | 4 GB (8 GB recommended with Word) | 1.5 GB free | None (CPU-only) |
| **Recommended** | Windows 11 (64-bit) | 6–8 core CPU (Ryzen 5/7, Core i5/i7) | 8–16 GB | 2 GB free | None needed |

**Measured Local Engine Benchmark (10.55 s offline English TTS clip, 4 CPU threads, isolated processes):**
- **`Shruti`** (28.36 MB disk): load **615 ms** · RAM **+64.0 MB** (94.3 MB total; native DLL retains in-process) · warm transcribe **424 ms** *(25× RT)* · needs external punctuator (+288.75 MB disk / +~340 MB RAM).
- **`SraVaani 1.5`** (479.41 MB disk): load **3.93 s** · RAM **+541.4 MB** (571.7 MB total; unloads to 73.9 MB) · warm transcribe **3.37 s** *(3.1× RT)* · needs external punctuator.
- **`TinyASR` (`lang="gu"`)** (43.68 MB disk incl. Silero VAD + `tinypar`): load **457 ms** · RAM **+66.6 MB** (96.7 MB total; unloads cleanly to **47.7 MB**) · warm transcribe **978 ms** *(10.8× RT)* · **built-in punctuation & paragraph formatting** (no external punctuator loaded!).
- White-noise check (2 s): all 3 engines returned `""` (no hallucinations).

> **Honest caveat on TinyASR:** On the synthetic English test clip, `TinyASR` formatted punctuation/casing cleanly (`Hello, what are you doing today? ...`) but turned `10:30 AM` into `103 AM` and `rupees` into `rupies`. Community Indic reports also flag occasional word skipping on mixed-language clips and sensitivity to background chatter. Compare all 3 engines on your own Gujarati voice in Word before picking a permanent default.

## Included Open-Source Models

| Component | Upstream Model | License | Disk Size | Notes |
| :--- | :--- | :--- | ---: | :--- |
| **Gujarati + Gujlish ASR** | [`udgamlabs/shruti-gujarati`](https://huggingface.co/udgamlabs/shruti-gujarati) | Apache-2.0 | 28.4 MB | Ultra-fast; writes English words in Latin script inside Gujarati sentences |
| **Pure Gujarati ASR** | [`ARTPARK-IISc/SraVaani-1.5`](https://huggingface.co/ARTPARK-IISc/SraVaani-1.5) via [`SumanthBolle/SraVaani-1.5-sherpa-onnx-int8`](https://huggingface.co/SumanthBolle/SraVaani-1.5-sherpa-onnx-int8) | MIT | 479.4 MB | SHA-256 verified; supports optional `hotwords` via `config.json` |
| **Tiny Gujarati ASR + Punct** | [`TelegramMessenger/TinyASR`](https://huggingface.co/TelegramMessenger/TinyASR) (`gu-bn-pa-si-or-as` + Silero VAD + `tinypar`) | Apache-2.0 | 43.7 MB | Built-in punctuation, capitalization, timestamps, paragraphs & context biasing (`tinyasr.dll` C API v10) |
| **Auto Punctuation & Casing** | [`Horizon-Labs/punctuation-restoration-small`](https://huggingface.co/Horizon-Labs/punctuation-restoration-small) (INT8 ONNX) | Apache-2.0 | 288.8 MB | 88 languages including Gujarati & English (`. , ? : -`); skipped automatically when using `TinyASR` |

---

## Documentation Index

- **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** — friendly writer's guide (daily workflow, engine choice, bilingual tips, troubleshooting).
- **[docs/INSTALLATION.md](docs/INSTALLATION.md)** — installer, source setup, offline PC transfer, Firewall lock & uninstall.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — technical design, Mermaid diagrams, threading, memory & privacy invariants.
- **[AGENTS.md](AGENTS.md)** — repository guide and guardrails for contributors and AI coding agents.
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — how to test, edit, and submit pull requests.

## Project Structure

```text
guj-offline-asr/
├── main.py                        # Entry point (offline env, DPI, single-instance mutex, --self-test)
├── setup_models.py                # One-time downloader + SHA-256 checks + Shruti DLL warmup
├── requirements.txt               # Python dependencies (tokenizers pinned <1.0.0)
├── config.example.json            # Safe default settings template
├── Setup DFlow.bat                # One-click source setup (Windows)
├── Start DFlow.bat                # Normal launcher (pythonw, no console)
├── Start DFlow (Debug).bat        # Console launcher for troubleshooting
├── app/
│   ├── config.py                  # Offline env enforcement + AppConfig (DFlow paths)
│   ├── audio.py                   # Auto-detect mic + in-memory 16 kHz recorder & pause chunker
│   ├── engines.py                 # Shruti Gujarati, SraVaani 1.5 & TinyASR (tinyasr.dll) wrappers
│   ├── punctuate.py               # Offline ONNX multilingual punctuator + English casing
│   ├── hotkeys.py                 # Hybrid global hotkey hook (Hold + 2× tap, 140 ms debounce)
│   ├── paste.py                   # Win32 UTF-16 clipboard paste + WS_EX_NOACTIVATE
│   ├── pill.py                    # Single mic capsule, 3 magnetic snap zones, white popup menu
│   └── ui.py                      # Warm-white DFlow UI (Home / Settings / Guide & Privacy)
├── installer/
│   ├── make_icon.py               # Generates multi-size assets/icon.ico
│   ├── DFlow.spec                 # PyInstaller spec (--onedir, bundled DLLs)
│   ├── DFlow.iss                  # Inno Setup 6 wizard script
│   └── build_installer.ps1        # One-command build + frozen offline self-test
├── assets/icon.ico                # App & installer icon
├── tests/smoke_test.py            # Reproducible offline verification suite
├── docs/                          # ARCHITECTURE.md, INSTALLATION.md, USER_GUIDE.md
├── AGENTS.md                      # Agent/contributor invariants & commands
├── CONTRIBUTING.md                # Contribution workflow
├── THIRD_PARTY_NOTICES.md         # Model, runtime, dependency & trademark notices
├── LICENSES/                      # Verbatim Apache-2.0.txt & LGPL-3.0.txt texts
└── LICENSE                        # MIT License (application code)
```

## Known Limitations

- **Unsigned installer:** Windows SmartScreen may warn once on first run (*More info → Run anyway*).
- **Rare proper nouns & spoken fillers:** Small on-device models can occasionally mishear uncommon names or transcribe fillers (`"હમ્મ"`). Switch to **SraVaani 1.5** for formal Gujarati prose, or power users can optionally list `hotwords` in `config.json`.
- **Cactus native DLL memory:** Unloading `Shruti` frees Python references, while the native C DLL retains its ~51 MB allocation inside the process. `OfflinePunctuator` (~340 MB) and `SraVaani 1.5` unload back to OS memory cleanly.
- **Windows only (for now):** Relies on Win32 `CF_UNICODETEXT`, `SendInput`, and `WS_EX_NOACTIVATE`.

## License & Attributions

Application code is released under the **[MIT License](LICENSE)** (`Copyright (c) 2026 digantk31`). Third-party models, native libraries (`libcactus.dll`, `tinyasr.dll`), Python dependencies (including **Apache-2.0**, **MIT**, **BSD**, and unmodified **LGPL-3.0** packages), and trademark disclaimers are documented in **[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)** with full license texts in **[LICENSES/](LICENSES/)**.

*DFlow is an independent open-source project and is not affiliated with or endorsed by Microsoft, Telegram, Wispr Flow, ARTPARK-IISc, Udgam Labs, or Horizon Labs.*
