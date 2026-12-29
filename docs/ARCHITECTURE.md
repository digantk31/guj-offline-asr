# Architecture & Technical Design — guj-offline-asr

**BookWrite Voice** (`guj-offline-asr`) is a **local-only Windows dictation desktop app** written in Python with Tkinter, Win32 `ctypes`, `pynput`, `sounddevice`, `sherpa-onnx`, `cactus-compute`, and `onnxruntime`. Nothing leaves the PC at runtime.

---

## 1. End-to-End Dictation Pipeline

```mermaid
flowchart TD
    User["User speaks (Gujarati / English / Gujlish)"] --> Trigger{"Trigger Source"}
    Trigger -->|"Hold L-Ctrl + L-Shift (140 ms debounce)"| Short["Short Dictation"]
    Trigger -->|"L-Ctrl + L-Shift + X / 2x tap / Pill mic"| Long["Long Session (up to 60 min)"]

    Short --> Capture["AudioRecorder\n16 kHz Mono float32 in RAM"]
    Long --> Capture
    Capture -->|"Short: on release"| ASR
    Capture -->|"Long: pop_ready_chunk() on pauses (8-18s)"| Queue["FIFO Background Worker\n(session_id guarded)"]
    Queue --> ASR{"Selected ASR Engine"}

    ASR -->|"shruti"| Shruti["Shruti Gujarati\n(28.4 MB Cactus Whistle)"]
    ASR -->|"sravaani"| SraVaani["SraVaani 1.5\n(479.4 MB sherpa-onnx INT8\n+ optional bpe.vocab hotwords)"]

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

Why `Left Ctrl + Left Shift` instead of `Alt` or `Ctrl + Space`?
- **`Alt`** triggers menu bars / KeyTips in Notepad, Word, and File Explorer, pulling the cursor out of the document.
- **`Ctrl + Space`** and **`Ctrl + Shift + Z`** reset character formatting in Microsoft Word.
- **`Ctrl + Shift + Space`** inserts a non-breaking space in Microsoft Word.
- **`Ctrl + Alt + Space`** is Claude Desktop's global Quick Entry shortcut.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Debouncing140ms : L-Ctrl + L-Shift pressed
    Debouncing140ms --> Idle : Released < 140 ms\n(record quick tap)
    Debouncing140ms --> IgnoredChord : Other 3rd key pressed\n(V / T / N / S / Z / Space / Arrows)
    IgnoredChord --> Idle : Chord released
    Debouncing140ms --> ShortRecording : Held >= 140 ms
    Debouncing140ms --> LongRecording : + X pressed

    Idle --> LongRecording : L-Ctrl + L-Shift + X\nor 2nd quick tap <= 500 ms\nor Pill mic clicked

    ShortRecording --> LongRecording : + X pressed mid-hold
    ShortRecording --> Cancelled : Esc or other 3rd key
    ShortRecording --> Idle : Released <= 360 ms\n(cancelled silently)
    ShortRecording --> Transcribing : Released > 360 ms

    LongRecording --> Transcribing : Tap L-Ctrl + L-Shift\nor click Done
    LongRecording --> Cancelled : Esc or click X

    Cancelled --> Idle
    Transcribing --> Idle : Pasted at cursor
```

---

## 3. Low-RAM Standby Lifecycle (`app/ui.py`)

BookWrite Voice launches directly into **Standby** so it can stay open all day with minimal memory and zero CPU/microphone usage — similar to Wispr Flow.

```mermaid
stateDiagram-v2
    [*] --> Standby : App launch\n(mic closed, models unloaded, ~68-101 MB RAM)
    Standby --> Recording : Hotkey or Pill mic click\n(mic opens in 0 ms; model wakes in parallel)
    Recording --> Transcribing : Release (short) or Done (long)\n(waits only if model still waking)
    Transcribing --> Ready : Paste complete\n(ASR + Punctuator stay warm in RAM)
    Ready --> Recording : Next dictation (instant)
    Ready --> Standby : 120s idle auto-unload\n(or Snooze 1 hour / Engine switch)
    Standby --> Quit : Pill menu -> Quit\nor Tray -> Quit\nor Settings -> Quit App
    Ready --> Quit
```

### Measured Memory & Speed (Ryzen 7 5700U, 15.4 GB RAM, CPU-only)

| State | Working Set (RAM) | Latency |
| :--- | ---: | :--- |
| Standby (app + pill + tray + hotkey hook) | ~68–101 MB | 0 ms mic open on wake |
| Shruti Gujarati loaded | ~119 MB | ~0.14–0.30 s wake / ~0.11 s per 4.5 s audio |
| SraVaani 1.5 loaded | ~650–800 MB | ~2.0 s wake / ~0.58 s per 4.5 s audio |
| Auto Punctuation (INT8 ONNX) loaded | +~340 MB | ~2.6 s wake / ~40 ms per paragraph |
| After 2-min idle unload | ~104 MB | Punctuator & SraVaani freed back to OS |

*(Shruti's native Cactus C DLL retains its ~51 MB slot once loaded in-process; Python frees all other buffers via `close()` + `gc.collect()`.)*

---

## 4. Long-Session Background Chunking

```mermaid
sequenceDiagram
    participant Mic as AudioRecorder (RAM)
    participant Poll as UI Timer (250 ms)
    participant W as FIFO Chunk Worker
    participant ASR as ASR + Punctuator
    participant Win as Word / Active App

    Note over Mic,W: User starts Long Session (L-Ctrl + L-Shift + X)
    loop Every 250 ms while speaking
        Poll->>Mic: pop_ready_chunk(soft=8s, hard=18s, pause=0.65s)
        alt Natural pause or 18s continuous speech
            Mic-->>Poll: Disjoint float32 slice (removed from buffer)
            Poll->>W: enqueue("chunk", slice)
            W->>ASR: transcribe(slice)
            ASR-->>W: chunk_text
            alt live_paste_long_session = True
                W->>ASR: punctuate(chunk_text)
                W->>Win: Paste chunk immediately
            else Default (live_paste = False)
                W->>W: Append to _session_parts (RAM)
            end
        end
    end
    Note over Mic,W: User clicks Done or taps L-Ctrl + L-Shift
    Mic-->>W: enqueue("final", remaining_audio)
    W->>ASR: transcribe(remaining_audio)
    W->>ASR: punctuate(" ".join(_session_parts))
    W->>Win: Paste full paragraph in one Ctrl+V
```

**Why default to pasting on `Done`?**
1. Punctuation sees the **entire paragraph** (better `.`, `,`, `?` across pauses).
2. If the writer glances at another app mid-thought, nothing accidentally pastes into the wrong window.
3. Writers who prefer sentence-by-sentence typing can enable **`Live paste on pause`** in Settings.

---

## 5. Module Breakdown

| Module | Key Classes / Functions | Notes |
| :--- | :--- | :--- |
| `main.py` | `main()`, `_acquire_single_instance_mutex()` | Calls `enforce_offline_env()` **before** importing ML libraries. |
| `app/config.py` | `AppConfig`, `load_config()`, `save_config()`, `enforce_offline_env()` | Atomic config writes (`*.tmp` → `replace()`) prevent corruption. |
| `app/audio.py` | `AudioRecorder`, `list_input_devices()`, `resample_linear()` | In-memory 16 kHz mono capture; resamples mics that don't support 16 kHz natively. |
| `app/engines.py` | `SraVaaniEngine`, `ShrutiEngine`, `build_engine()` | Zero temp audio files; SraVaani uses `modified_beam_search` + `bpe.vocab` when hotwords are set. |
| `app/punctuate.py` | `OfflinePunctuator`, `is_punct_model_ready()` | Disables baked-in 512-token truncation; processes long chapters in 380-token chunks with 48-token overlap; preserves numbers (`3.14`, `1,000`, `10:30`). |
| `app/hotkeys.py` | `GlobalHotkeyManager` | Passive low-level hook via `pynput` (never blocks OS shortcuts). |
| `app/paste.py` | `paste_text_into_active_window()`, `make_window_noactivate()` | `CF_UNICODETEXT` clipboard save/restore + `MapVirtualKeyW` scan codes + `AttachThreadInput` focus restore. |
| `app/pill.py` | `WisprPill`, `FloatingTooltip`, `WhitePopupMenu` | 4× supersampled PIL graphics composited onto near-black colorkey (`#010203`) for crisp rounded corners with no halo. |
| `app/ui.py` | `BookWriteApp` | Coordinates UI thread (`queue.Queue` events), tray icon (`pystray`), foreground HWND tracking, standby/unload timers. |

---

## 6. Privacy & Security Model

- **Zero network calls at runtime:** `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1` are set in both `.bat` launchers and `main.py` before any library import.
- **No disk persistence of content:** Audio buffers are never written to `.wav` files; session history is strictly in RAM (`self._history`) and wiped on exit. Only user preferences (`config.json`) are saved on disk.
- **OS-level lock (optional):** Blocking `.venv\Scripts\pythonw.exe` in Windows Firewall Outbound Rules guarantees zero packets even against future dependency bugs.
- **Gujarati rendering safety:** `CF_UNICODETEXT` preserves complex conjuncts and matras (`શ્રુતિ`, `ચણિયાચોળી`, `મળીએ`) that `SendInput(KEYEVENTF_UNICODE)` can split or drop in rich editors like Word.
- **Session cancellation guarantee:** Incrementing `self._session_id` invalidates any in-flight background chunk or final transcription before it can touch the clipboard or UI.
