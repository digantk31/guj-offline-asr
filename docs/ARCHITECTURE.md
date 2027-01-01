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
    ASR -->|"tinyasr"| Tiny["TinyASR (Telegram)\n(43.7 MB tinyasr.dll + VAD + tinypar)"]

    Shruti --> Join["Join Chunks (Long Session)"]
    SraVaani --> Join
    Tiny --> Paste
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

### Measured Memory & Speed (Isolated Processes, 10.55 s English TTS Clip, 4 CPU Threads)

| Engine / Component | Disk Size | Load Time | Working Set (Loaded) | After `close()` | Warm Transcribe (10.55 s) | Notes |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| **Shruti Gujarati** | 28.4 MB | 615 ms | 94.3 MB (`+64.0 MB`) | 113.3 MB | 424 ms (25× RT) | Cactus C DLL retains allocation in-process; uses external punctuator |
| **SraVaani 1.5** | 479.4 MB | 3,929 ms | 571.7 MB (`+541.4 MB`) | 73.9 MB | 3,366 ms (3.1× RT) | Supports `bpe.vocab` hotwords; uses external punctuator |
| **TinyASR (`lang="gu"`)** | 43.7 MB | 457 ms | 96.7 MB (`+66.6 MB`) | **47.7 MB** | 978 ms (10.8× RT) | Built-in punctuation, Silero VAD, `tinypar` paragraphs & context biasing; skips external punctuator |
| **Auto Punctuation (INT8 ONNX)** | 288.8 MB | — | +~340 MB | Unloads cleanly | ~40–60 ms/para | Used for `Shruti` & `SraVaani 1.5` only |

---

## 4. Threading & Synchronization Model

Never touch Tkinter widgets from a background thread. All worker threads communicate back to the Tk main thread strictly via `self._events` (`queue.Queue`), drained every 40 ms by `_poll_events()`.

| Thread / Timer | Responsibility | Synchronization |
| :--- | :--- | :--- |
| **Tk Main Thread** | UI rendering, pill, snap zones, tray events, foreground HWND tracking (`150 ms`), chunk polling (`250 ms`), level meter (`70 ms`), idle unload (`5 s`). | Drains `self._events` every 40 ms. |
| **`pynput` Hook Thread** | Passive low-level keyboard listener + 140 ms `threading.Timer` debounce. | Internal `self._lock`; posts `hk_*` tuples to `_events`. |
| **`sounddevice` Audio Callback** | Copies 16 kHz mono `float32` frames into `AudioRecorder._buffer`, computes RMS level. | `AudioRecorder._lock` protects `_buffer` & `_recording`. |
| **ASR Pre-warm Thread** | Loads `ShrutiEngine` or `SraVaaniEngine` in parallel while user speaks. | `_engine_lock`, `_engine_version`, `_engine_loaded_event`. |
| **Punctuator Pre-warm Thread** | Loads `OfflinePunctuator` (`onnxruntime` + `tokenizers`) in parallel while user speaks. | `_punct_lock`, `_punct_version`, `_punct_loaded_event`. |
| **Short / Long Worker Thread** | Transcribes, punctuates, restores focus if needed, pastes via `CF_UNICODETEXT`. | Checks `session_id == self._session_id` before every paste/UI event. |
| **`pystray` Tray Thread** | System tray icon & menu. | Posts actions to `_events`. |

---

## 5. Complete `AppConfig` Schema (`app/config.py`)

In source runs, saved to `<repo>/config.json`. In frozen `.exe` builds, saved to `%LOCALAPPDATA%\DFlow\config.json` (preserved across upgrades). Writes are atomic (`*.json.tmp` → `replace()`).

| Field | Type | Default | UI Control | Description |
| :--- | :--- | :--- | :--- | :--- |
| `engine` | `str` | `"shruti"` | Settings + Pill menu | `"shruti"`, `"sravaani"`, or `"tinyasr"`. |
| `hotkey` | `str` | `"lctrl+lshift"` | Settings | `"lctrl+lshift"`, `"right_ctrl"`, or `"right_alt"`. |
| `mode` | `str` | `"hybrid"` | Auto-set | `"hybrid"` for `lctrl+lshift`; `"push_to_talk"` for single keys. |
| `mic_device` | `int \| None` | `None` | Settings + Pill menu | `None` = Auto-detect (prefers Bluetooth/USB/wired headsets). |
| `mic_device_name` | `str \| None` | `None` | Auto-set | Saved friendly mic name for surviving USB/BT index shifts. |
| `auto_paste` | `bool` | `True` | Always ON (invariant) | Enforced `True` in `load_config()`. |
| `append_space` | `bool` | `True` | Always ON (invariant) | Enforced `True` in `load_config()`. |
| `restore_clipboard` | `bool` | `True` | Always ON (invariant) | Enforced `True` in `load_config()`. |
| `auto_punctuate` | `bool` | `True` | Settings toggle #1 | Offline `. , ? : -` + English casing (`I`, `I'm`, sentence starts). |
| `show_pill` | `bool` | `True` | Settings toggle #2 | Shows/hides the floating mic pill. |
| `keep_session_history` | `bool` | `True` | Settings toggle #3 | RAM-only *Today's Dictations* feed on Home (wiped on exit). |
| `low_ram_standby` | `bool` | `True` | Settings toggle #4 | Unloads models after `idle_unload_seconds`. |
| `idle_unload_seconds` | `int` | `600` | Config JSON | Idle unload timeout (10 minutes). |
| `live_paste_long_session` | `bool` | `False` | Settings toggle #5 | `False` = paste full paragraph on `Done`; `True` = paste every pause. |
| `pill_dock` | `str` | `"right"` | Drag pill | `"left"`, `"right"`, or `"bottom"` (horizontal orientation). |
| `pill_x` / `pill_y` | `int \| None` | `None` | Legacy | Kept for backwards compatibility with older configs. |
| `num_threads` | `int` | `4` | Config JSON | CPU threads passed to `sherpa-onnx` and `onnxruntime`. |
| `hotwords` | `list[str]` | `[]` | Config JSON (advanced) | Optional SraVaani 1.5 `bpe.vocab` hotwords (hidden from UI). |
| `hotwords_score` | `float` | `1.5` | Config JSON (advanced) | Hotword boosting weight for `modified_beam_search`. |
| `max_record_seconds` | `int` | `3600` | Config JSON | Max Long Session length (auto-finishes at 60 min). |

---

## 6. UI Design System & Packaging Pipeline

### Warm-White Palette (`app/ui.py`)
- Canvas `#FAF9F6` · Sidebar `#F3F1EC` · Cards `#FFFFFF` · Hairline border `#E6E3DC`
- Primary text `#18181B` · Muted `#71717A` · Subtle `#A1A1AA`
- Accent / Offline / Toggle ON `#10B981` (soft bg `#ECFDF5`, dark text `#059669`)
- Recording `#EF4444` · Waking/Writing `#F59E0B` · Standby dot `#94A3B8`
- **Brand mark:** Option A **D-Wave Monogram** (`#18181B` squircle, 5 rounded white + emerald bars forming a `D` sound wave), rendered at 1024 px in `installer/make_icon.py` → `assets/icon.ico` (`16`–`256 px`).
- **Floating pill (`app/pill.py`):** 4× supersampled PIL graphics composited onto colorkey `#010203`; vertical `48×88` on left/right docks, horizontal `88×48` on bottom dock, `166×46` short waveform, `248×48` long session (`✕` + waveform + timer + `Done`), `136×42` busy/inserted.

### Build & Release Flow (`installer/build_installer.ps1`)

```mermaid
flowchart LR
    A["make_icon.py\nassets/icon.ico"] --> B["Stage runtime/cactus/libcactus.dll\n+ runtime/tinyasr/tinyasr.dll"]
    B --> C["PyInstaller (DFlow.spec)\ndist/DFlow/DFlow.exe"]
    C --> D["DFlow.exe --self-test\n(strict offline verification)"]
    D --> E["Inno Setup 6 (DFlow.iss)\nDFlow-Setup-X.Y.Z-Offline.exe"]
    E --> F["GitHub Releases\nTag vX.Y.Z"]
```

---

## 7. Module Breakdown

| Module | Responsibility |
| :--- | :--- |
| `main.py` | Offline env enforcement, DPI awareness, single-instance mutex (`Local\DFlowOfflineMutex`), `--self-test`. |
| `app/config.py` | `AppConfig`, frozen-safe paths (`%LOCALAPPDATA%\DFlow\config.json`), bundled `libcactus.dll` & `tinyasr.dll` detection, atomic save. |
| `app/audio.py` | Deduplicated mic listing, `resolve_auto_mic()` (prefers Bluetooth/USB/wired headsets), 16 kHz mono RAM capture, pause chunking. |
| `app/engines.py` | `ShrutiEngine` (`cactus-compute`), `SraVaaniEngine` (`sherpa-onnx` INT8 NeMo TDT), and `TinyASREngine` (`tinyasr.dll` C API v10 + Silero VAD + `tinypar`). |
| `app/punctuate.py` | `OfflinePunctuator` (`onnxruntime` + `tokenizers<1.0.0`, `no_truncation()`, `cls_id=1, sep_id=1`). |
| `app/hotkeys.py` | Passive `pynput` hybrid listener (Hold = short, 2× tap = long, `Esc` = cancel, 140 ms debounce). |
| `app/paste.py` | Win32 `CF_UNICODETEXT` clipboard save/restore + `MapVirtualKeyW` scan codes + `AttachThreadInput` focus restore + `make_window_noactivate()`. |
| `app/pill.py` | Single rounded mic capsule (vertical left/right, horizontal bottom), `SnapZonesOverlay` (3 magnetic dock zones), `FloatingTooltip`, `WhitePopupMenu` with `Mic in use:` footer. |
| `app/ui.py` | Warm-white `DFlowApp` with 3 sidebar pages (`Home`, `Settings`, `Guide & Privacy`), 5 custom toggles with bilingual `?` popups, default-ON RAM history. |

---

## 8. Privacy & Security Model

- **Zero network calls at runtime:** `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1` set before any ML import.
- **No disk persistence of user content:** Audio stays strictly in RAM; *Today's Dictations* history lives in RAM only and clears on exit. Only app settings (`config.json`) persist on disk.
- **OS-level lock (optional):** Block `DFlow.exe` (or `.venv\Scripts\pythonw.exe`) in Windows Firewall Outbound Rules.
- **Supply-chain integrity & attribution:** `setup_models.py` pins and verifies SHA-256 hashes for all 14 offline model files across `Shruti`, `SraVaani 1.5`, `TinyASR`, and `Horizon Punctuation`. Third-party licenses, modification notices, and trademark disclaimers are tracked in [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) and [`LICENSES/`](../LICENSES/).
- **Session cancellation guarantee:** Incrementing `self._session_id` invalidates any in-flight chunk or final transcription before it can touch the clipboard or UI.
