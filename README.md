# guj-offline-asr (BookWrite Voice)

**100% offline Gujarati, English, and mixed Gujarati–English ("Gujlish") voice dictation for Windows — built for writing directly in Microsoft Word with zero cloud, zero telemetry, and zero subscriptions.**

> Speak naturally with one hand → get punctuated Gujarati & English pasted straight at your cursor (Word, Notepad, browsers, editors).

![Platform: Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11%20(64--bit)-0078D6?style=flat-square)
![Python: 3.11–3.14](https://img.shields.io/badge/Python-3.11%E2%80%933.14-3776AB?style=flat-square)
![Mode: 100% Offline](https://img.shields.io/badge/Privacy-100%25%20Offline-22C55E?style=flat-square)
![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B?style=flat-square)

---

## Features

- **Gujarati + English + Mixed Gujlish** in a single dictation pass (no manual language switching).
- **Automatic offline punctuation & English casing** (`.`, `,`, `?`, `:`, `-`, capital `I`, sentence starts, `I'm`).
- **Two open-source offline speech engines** — switch anytime from the floating pill menu or Settings:
  - **Shruti Gujarati** (~28 MB, ultra-fast, keeps English words in Latin script inside Gujarati sentences).
  - **SraVaani 1.5** (~479 MB INT8, best for formal/literary Gujarati & custom book **hotwords**).
- **Zero-conflict one-handed shortcuts** (no `Alt` menu-bar hijack, no `Ctrl+Space` Word reset, no Claude `Ctrl+Alt+Space` clash).
- **Wispr-Flow-style floating pill & white popup menu** (`WS_EX_NOACTIVATE` — never steals focus from Word).
- **Long Session hands-free mode** (up to 60 min) with background pause-aware chunk transcription.
- **Low-RAM Standby** — closes `X` to the floating pill, keeps the mic closed, and unloads models after 2 min idle.
- **Strict privacy** — telemetry hard-disabled before imports, audio lives in RAM only, session history is RAM-only (wiped on exit), and Unicode clipboard paste restores your previous clipboard text.

---

## How It Works (High Level)

```mermaid
flowchart LR
    A["Microphone\n(16 kHz Mono, RAM only)"] --> B["Hybrid Hotkey\nor Floating Pill"]
    B --> C{"Speech Engine\n(Local CPU)"}
    C -->|"Fast / Gujlish"| D["Shruti Gujarati\n(28 MB, Cactus)"]
    C -->|"Literary / Hotwords"| E["SraVaani 1.5\n(479 MB, sherpa-onnx)"]
    D --> F["Auto Punctuation\n(mmBERT INT8 ONNX)"]
    E --> F
    F --> G["UTF-16 Clipboard\nSave -> Ctrl+V -> Restore"]
    G --> H["Microsoft Word\nor Active App"]
```

For full technical diagrams (hotkey state machine, Low-RAM standby lifecycle, long-session chunking, and threading model), see **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

---

## Quick Start

### Option 1 — One-Click Windows Installer (Easiest, Like Wispr Flow)
Run **`installer\output\BookWriteVoice-Setup-1.0.0-Offline.exe`** (or download it from **GitHub Releases** once uploaded).
- **No Python, no pip, no admin prompt, and no internet required.**
- Installs per-user into `%LOCALAPPDATA%\Programs\BookWrite Voice` with Desktop, Start Menu, and optional Windows Startup shortcuts, plus clean uninstall via Windows *Settings → Apps*.
- Includes all 3 offline models + bundled `libcactus.dll` (**~688 MB** setup file).

### Option 2 — Already Set Up (`D:\Project\BookWrite`)
1. Double-click **`Start BookWrite Voice.bat`** (no console window; use `Start BookWrite Voice (Debug).bat` for logs).
2. The floating capsule appears on the right edge of your screen (slate dot = **Low-RAM Standby**, ~0% CPU).
3. Click inside **Microsoft Word** (or any text field) and dictate!

### Option 3 — Fresh Developer / Source Setup
1. Install **Python 3.11–3.14 (64-bit)** with **"Add python.exe to PATH"** checked.
2. Double-click **`Setup BookWrite Voice.bat`** (creates `.venv`, installs dependencies, downloads ~797 MB of local models, caches Shruti's native runtime, and runs the offline smoke test).
3. To rebuild the standalone `.exe` installer yourself: run `powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1`.

See **[docs/INSTALLATION.md](docs/INSTALLATION.md)** for manual commands, building slim vs offline installers, and Windows Firewall hardening.

---

## Shortcuts & Controls

| Action | Shortcut / Button | Behavior |
| :--- | :--- | :--- |
| **Short dictation** | **Hold `Left Ctrl + Left Shift`** → speak → **release** | Records immediately (after 140 ms chord debounce), transcribes, punctuates, and pastes at your cursor. |
| **Long session (hands-free)** | **`Left Ctrl + Left Shift + X`** *(or **double-tap `Left Ctrl + Left Shift`**, or click the **mic pill**)* | Locks recording with background pause chunking until you tap **`Left Ctrl + Left Shift`** or click **`Done`**. |
| **Cancel without pasting** | **`Esc`** or **`✕`** on the pill | Discards audio and cancels any in-flight chunks silently. |
| **Hide to floating pill** | Click **`X`** on Settings | Keeps the floating pill & tray icon running in Low-RAM standby. |
| **Exit completely** | Pill circle button → **`Quit`** *(or red **`Quit App`** button)* | Stops hotkey hook, mic, pill, tray, and unloads all models. |

> **Zero clashes:** A 140 ms hold debounce ensures `Ctrl+Shift+V/T/N/S/Z/Space/Arrows` work normally without flashing the pill or starting the mic. No `Alt` key is used, so Notepad/Word menu bars never steal focus.

---

## System Requirements

| Tier | OS | CPU | RAM | Storage | GPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Minimum** | Windows 10/11 (64-bit) | 4-core x64 CPU | 4 GB (8 GB if running Word + browser) | 1.5 GB free | None (CPU-only) |
| **Recommended** | Windows 11 (64-bit) | 6–8 core CPU (e.g., Ryzen 5/7, Core i5/i7) | 8–16 GB | 2 GB free | None needed |

**Measured Footprint (this repo on Ryzen 7 5700U, 15.4 GB RAM, CPU-only):**
- Disk: **~1.05 GB total** (`models/` **796.7 MB** + `.venv/` **250.6 MB**).
- RAM: **~68–101 MB** in Standby → **~119 MB** with Shruti loaded → **~442 MB** with Auto Punctuation active → drops back to **~104 MB** after 2-minute idle unload.
- Speed: Shruti transcribes 4.5 s of speech in **~0.11 s** (~41× real time); SraVaani 1.5 in **~0.58 s** (~8× real time); Auto Punctuation runs in **~40 ms** per paragraph.

---

## Included Open-Source Models

All models are downloaded locally by `setup_models.py` (not committed to Git):

| Component | Upstream Model | License | Disk Size | Notes |
| :--- | :--- | :--- | ---: | :--- |
| **Gujarati + Gujlish ASR** | [`udgamlabs/shruti-gujarati`](https://huggingface.co/udgamlabs/shruti-gujarati) | Apache-2.0 | 28.4 MB | Ultra-fast; writes English words in Latin script inside Gujarati sentences |
| **Literary / Hotword ASR** | [`ARTPARK-IISc/SraVaani-1.5`](https://huggingface.co/ARTPARK-IISc/SraVaani-1.5) via [`SumanthBolle/SraVaani-1.5-sherpa-onnx-int8`](https://huggingface.co/SumanthBolle/SraVaani-1.5-sherpa-onnx-int8) | MIT | 479.4 MB | SHA-256 verified; supports `bpe.vocab` custom hotwords |
| **Auto Punctuation & Casing** | [`Horizon-Labs/punctuation-restoration-small`](https://huggingface.co/Horizon-Labs/punctuation-restoration-small) (INT8 ONNX) | Apache-2.0 | 288.9 MB | 88 languages including Gujarati & English (`. , ? : -`) |

---

## Microsoft Word & Privacy Checklist

1. **Font:** Use a Unicode Gujarati font in Word — **`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**. (Legacy non-Unicode fonts won't display dictated Unicode text.)
2. **Avoid Word's built-in Dictate button** — it sends voice audio to Microsoft's servers.
3. **Word saving & privacy:** Turn off **AutoSave / OneDrive**, save `.docx` files locally, and disable **Connected experiences** (`File → Options → Trust Center → Privacy Options`).
4. **Windows Clipboard:** Turn off **Sync across devices** (`Settings → System → Clipboard`).
5. **Extra lock:** Block `.venv\Scripts\pythonw.exe` in Windows Firewall (**Outbound Rules**) to enforce zero network traffic at the OS level.

---

## Documentation Index

- **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** — friendly guide for writers (daily workflow, engine choice, hotwords, troubleshooting).
- **[docs/INSTALLATION.md](docs/INSTALLATION.md)** — fresh install, offline PC transfer, Firewall lock, updates & uninstall.
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — technical design, Mermaid diagrams, threading, memory & privacy invariants.
- **[AGENTS.md](AGENTS.md)** — repository guide and guardrails for contributors and AI coding agents.
- **[CONTRIBUTING.md](CONTRIBUTING.md)** — how to test, edit, and submit pull requests.

## Project Structure

```text
BookWrite/
├── main.py                              # Entry point (offline env, DPI, single-instance mutex)
├── setup_models.py                      # One-time downloader + SHA-256 checks + Shruti DLL warmup
├── requirements.txt                     # Python dependencies (tokenizers pinned <1.0.0)
├── config.example.json                  # Safe default settings template (committed)
├── Setup BookWrite Voice.bat            # One-click Windows installer
├── Start BookWrite Voice.bat            # Normal launcher (pythonw, no console)
├── Start BookWrite Voice (Debug).bat    # Console launcher for troubleshooting
├── app/
│   ├── config.py                        # Offline env enforcement + AppConfig load/save
│   ├── audio.py                         # In-memory 16 kHz recorder + pause-aware chunker
│   ├── engines.py                       # SraVaani 1.5 & Shruti Gujarati wrappers
│   ├── punctuate.py                     # Offline ONNX multilingual punctuator + English casing
│   ├── hotkeys.py                       # Hybrid global hotkey hook + 140 ms debounce
│   ├── paste.py                         # Win32 UTF-16 clipboard paste + WS_EX_NOACTIVATE
│   ├── pill.py                          # Vertical capsule, waveform bar, tooltip, white menu
│   └── ui.py                            # Settings window, tray icon, RAM standby & chunk worker
├── installer/
│   ├── make_icon.py                     # Generates multi-size assets/icon.ico
│   ├── BookWriteVoice.spec              # PyInstaller spec (--onedir, bundled DLLs)
│   ├── BookWriteVoice.iss               # Inno Setup 6 wizard script
│   └── build_installer.ps1              # One-command build + frozen offline self-test
├── assets/
│   └── icon.ico                         # Multi-resolution app/installer icon
├── tests/
│   └── smoke_test.py                    # Reproducible offline verification suite
├── docs/
│   ├── ARCHITECTURE.md                  # Mermaid diagrams & technical design
│   ├── INSTALLATION.md                  # Setup, transfer, firewall & uninstall guide
│   └── USER_GUIDE.md                    # Writer-focused handbook
├── AGENTS.md                            # Agent/contributor invariants & commands
├── CONTRIBUTING.md                      # Contribution workflow
└── LICENSE                              # MIT License (+ model license summary)
```

## License

Application code is released under the **[MIT License](LICENSE)**. Third-party models retain their respective licenses (MIT / Apache-2.0) listed above.
