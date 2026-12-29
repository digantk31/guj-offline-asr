# Architecture & Technical Design — guj-offline-asr (`DFlow`)

**DFlow** (`guj-offline-asr`) is a **local-only Windows dictation desktop app** written in Python with Tkinter, Pillow, Win32 `ctypes`, `pynput`, `sounddevice`, `sherpa-onnx`, `cactus-compute`, and `onnxruntime`. Nothing leaves the PC at runtime.

---

## 1. End-to-End Dictation Pipeline

```mermaid
flowchart TD
    User["User speaks (Gujarati / English / Gujlish)"] --> Trigger{"Trigger Source"}
    Trigger -->|"Hold L-Ctrl + L-Shift (140 ms debounce)"| Short["Short Dictation"]
    Trigger -->|"2x tap L-Ctrl + L-Shift / Pill mic"| Long["Long Session (up to 60 min)"]

    Short --> Capture["AudioRecorder\nAuto-detect BT/USB/Wired mic\n16 kHz Mono float32 in RAM"]
    Long --> Capture
    Capture --> Prewarm["Parallel Pre-warm\n(ASR + Punctuator load while speaking)"]
    Capture -->|"Short: on release"| ASR
    Capture -->|"Long: pop_ready_chunk() on pauses (8-18s)"| Queue["FIFO Background Worker\n(session_id guarded)"]
    Queue --> ASR{"Selected ASR Engine"}

    ASR -->|"shruti"| Shruti["Shruti Gujarati\n(28.4 MB Cactus Whistle)"]
    ASR -->|"sravaani"| SraVaani["SraVaani 1.5\n(479.4 MB sherpa-onnx INT8)"]

    Shruti --> Join["Join Chunks (Long Session)"]
    SraVaani --> Join
    Join --> Punct{"Auto Punctuation ON?"}
    Punct -->|"Yes"| MM["OfflinePunctuator\nmmBERT-small INT8 ONNX\n(. , ? : - + English casing)"]
    Punct -->|"No"| Paste
    MM --> Paste["Win32 UTF-16 Clipboard Paste\nSave -> Set -> restore_focus -> Ctrl+V -> Restore"]
    Paste --> Word["Microsoft Word / Active Window"]
```

---

## 2. Hybrid Hotkey State Machine (`app/hotkeys.py`)

Why `Left Ctrl + Left Shift` with **2× tap** (no `Alt`, no `Space`, no `X`)?
- **`Alt`** activates menu bars / KeyTips in Notepad, Word, and File Explorer.
- **`Ctrl + Space`** and **`Ctrl + Shift + Z`** reset character formatting in Microsoft Word.
- **`Ctrl + Shift + Space`** inserts a non-breaking space in Microsoft Word.
- **`Ctrl + Shift + X`** triggers Strikethrough in rich-text editors (Slack, docs, chat).
- **`Ctrl + Alt + Space`** opens Claude Desktop Quick Entry.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Debouncing140ms : L-Ctrl + L-Shift pressed
    Debouncing140ms --> Idle : Released < 140 ms\n(record quick tap)
    Debouncing140ms --> IgnoredChord : Any 3rd key pressed\n(X / V / T / N / S / Z / Space / Arrows)
    IgnoredChord --> Idle : Chord released
    Debouncing140ms --> ShortRecording : Held >= 140 ms

    Idle --> LongRecording : 2nd quick tap <= 500 ms\nor Pill mic clicked

    ShortRecording --> Cancelled : Esc or any 3rd key
    ShortRecording --> Idle : Released <= 360 ms\n(cancelled silently)
    ShortRecording --> Transcribing : Released > 360 ms

    LongRecording --> Transcribing : Tap L-Ctrl + L-Shift\nor click Done
    LongRecording --> Cancelled : Esc or click X

    Cancelled --> Idle
    Transcribing --> Idle : Pasted at cursor
```

---

## 3. Low-RAM Standby & Parallel Pre-Warm (`app/ui.py`)

DFlow launches directly into **Standby** (mic closed, models unloaded, ~0% CPU). The instant a hotkey is pressed, the mic opens in 0 ms while **both** the ASR engine and `OfflinePunctuator` load in parallel *while the user speaks* — cutting cold post-release wait from **~4.7–6.2 s** down to **~1.16 s** (and **~60 ms** warm for the next 10 minutes).

```mermaid
stateDiagram-v2
    [*] --> Standby : App launch\n(mic closed, models unloaded, ~68-101 MB RAM)
    Standby --> Recording : Hotkey or Pill mic click\n(mic opens in 0 ms; ASR + Punctuator wake in parallel)
    Recording --> Transcribing : Release (short) or Done (long)
    Transcribing --> Ready : Paste complete\n(models stay warm in RAM)
    Ready --> Recording : Next dictation (~60 ms warm)
    Ready --> Standby : 600s (10 min) idle auto-unload\n(or Hide 1 hour / Engine switch)
    Standby --> Quit : Pill/Tray/Sidebar -> Quit DFlow
    Ready --> Quit
```

### Measured Memory & Speed (Ryzen 7 5700U, 15.4 GB RAM, CPU-only)

| State | Working Set (RAM) | Latency |
| :--- | ---: | :--- |
| Standby (app + pill + tray + hotkey hook) | ~68–101 MB | 0 ms mic open on wake |
| Shruti Gujarati loaded | ~119 MB | ~10 ms per 3 s audio |
| SraVaani 1.5 loaded | ~650–800 MB | ~0.58 s per 4.5 s audio |
| Auto Punctuation (INT8 ONNX) loaded | +~340 MB | ~40–60 ms per paragraph |
| First cold wake after 3 s speech (parallel) | ~442 MB | **~1.16 s** post-release |
| After 10-min idle unload | ~104 MB | Punctuator & SraVaani freed back to OS |

---

## 4. Module Breakdown

| Module | Responsibility |
| :--- | :--- |
| `main.py` | Offline env enforcement, DPI awareness, single-instance mutex (`Local\DFlowOfflineMutex`), `--self-test`. |
| `app/config.py` | `AppConfig`, frozen-safe paths (`%LOCALAPPDATA%\DFlow\config.json`), bundled `libcactus.dll` detection, atomic save. |
| `app/audio.py` | Deduplicated mic listing, `resolve_auto_mic()` (prefers Bluetooth/USB/wired headsets), 16 kHz mono RAM capture, pause chunking. |
| `app/engines.py` | `ShrutiEngine` (`cactus-compute`) and `SraVaaniEngine` (`sherpa-onnx` INT8 NeMo TDT). |
| `app/punctuate.py` | `OfflinePunctuator` (`onnxruntime` + `tokenizers<1.0.0`, `no_truncation()`, `cls_id=1, sep_id=1`). |
| `app/hotkeys.py` | Passive `pynput` hybrid listener (Hold = short, 2× tap = long, `Esc` = cancel, 140 ms debounce). |
| `app/paste.py` | Win32 `CF_UNICODETEXT` clipboard save/restore + `MapVirtualKeyW` scan codes + `AttachThreadInput` focus restore + `make_window_noactivate()`. |
| `app/pill.py` | Single rounded mic capsule (vertical left/right, horizontal bottom), `SnapZonesOverlay` (3 magnetic dock zones), `FloatingTooltip`, `WhitePopupMenu` with `Mic in use:` footer. |
| `app/ui.py` | Warm-white `DFlowApp` with 3 sidebar pages (`Home`, `Settings`, `Guide & Privacy`), 5 custom toggles with bilingual `?` popups, default-ON RAM history. |

---

## 5. Privacy & Security Model

- **Zero network calls at runtime:** `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1` set before any ML import.
- **No disk persistence of user content:** Audio stays strictly in RAM; Today's Dictations history lives in RAM only and clears on exit. Only app settings (`config.json`) persist on disk.
- **OS-level lock (optional):** Block `DFlow.exe` (or `.venv\Scripts\pythonw.exe`) in Windows Firewall Outbound Rules.
- **Session cancellation guarantee:** Incrementing `self._session_id` invalidates any in-flight chunk or final transcription before it can touch the clipboard or UI.
