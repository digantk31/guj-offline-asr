# AGENTS.md — guj-offline-asr (BookWrite Voice)

Repository instructions and architectural invariants for contributors and AI coding agents.

## Project Purpose

**BookWrite Voice** (`guj-offline-asr`) is a **100% offline Windows desktop dictation utility** for writing **Gujarati, English, and mixed Gujarati–English ("Gujlish")** directly into **Microsoft Word** and other desktop apps. Zero cloud APIs, zero telemetry, zero audio saved to disk.

## Key Commands

All commands run from `D:\Project\BookWrite` using the project `.venv` (never pollute global Python):

```powershell
# Launch app (GUI, no console)
.\Start BookWrite Voice.bat

# Launch app with console logs (debugging)
.\Start BookWrite Voice (Debug).bat

# Run reproducible offline smoke test (no internet, no mic required)
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe tests\smoke_test.py

# Build standalone offline Windows installer (PyInstaller + Inno Setup 6)
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version 1.0.0

# Re-download / verify all models (requires internet once)
.\.venv\Scripts\python.exe setup_models.py
```

## Architecture Map

| File | Responsibility |
| :--- | :--- |
| `main.py` | Calls `enforce_offline_env()` **before** any model/hub import, enables DPI awareness, enforces single-instance mutex (`Local\BookWriteVoiceOfflineMutex`), starts `BookWriteApp`. |
| `app/config.py` | `AppConfig` dataclass, atomic JSON save (`*.tmp` → `replace()`), `HOTKEY_PRESETS`, and `enforce_offline_env()`. |
| `app/audio.py` | In-memory 16 kHz mono `float32` `AudioRecorder`. `pop_ready_chunk()` drains pause-delimited slices safely under lock for long sessions without overlap. |
| `app/engines.py` | `SraVaaniEngine` (`sherpa-onnx` INT8 NeMo TDT, `feature_dim=128`, optional `bpe.vocab` hotwords via `modified_beam_search`) and `ShrutiEngine` (`cactus-compute` `Whistle`). |
| `app/punctuate.py` | `OfflinePunctuator` (`onnxruntime` + `tokenizers` running `Horizon-Labs/punctuation-restoration-small` INT8 ONNX). Adds `. , ? : -` + English casing (`I`, sentence starts, `I'm`) while keeping Gujarati untouched. |
| `app/hotkeys.py` | `GlobalHotkeyManager` (`pynput`). Implements `hybrid` mode (`lctrl+lshift` hold = short, `+x` or `2×` tap = long, `esc` = cancel, 140 ms hold debounce), `push_to_talk`, and `toggle`. |
| `app/paste.py` | Win32 `CF_UNICODETEXT` clipboard save/set/restore, `SendInput` with `MapVirtualKeyW` scan codes, modifier release guard, `restore_focus()` via `AttachThreadInput`, and `make_window_noactivate()` (`WS_EX_NOACTIVATE \| WS_EX_TOOLWINDOW \| WS_EX_TOPMOST`). |
| `app/pill.py` | Supersampled 4× PIL-rendered `WisprPill` (idle vertical capsule, short/long waveform capsules, busy/inserted states), `FloatingTooltip`, and `WhitePopupMenu`. |
| `app/ui.py` | `BookWriteApp` Tkinter UI, system tray (`pystray`), foreground HWND tracker, Low-RAM standby & idle auto-unload (`120s`), and FIFO Long-Session background chunk worker. |

## Non-Negotiable Invariants (Do Not Break!)

1. **Offline & zero-telemetry first:** `enforce_offline_env()` must run in `main.py` before importing `huggingface_hub`, `cactus`, `sherpa_onnx`, or `onnxruntime`. Keep `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1`.
2. **Never write user audio or transcripts to disk:** Audio lives strictly in RAM (`AudioRecorder._buffer`). Session history is RAM-only and cleared on exit. Do not add file logging of dictated text.
3. **Never simulate character-by-character typing for Gujarati:** Always paste via `CF_UNICODETEXT` clipboard (`Ctrl+V`). Simulated Unicode keystrokes break Gujarati matras/ligatures in Word.
4. **Never steal focus from Word on pill/menu clicks:** Every `Toplevel` in `app/pill.py` must call `make_window_noactivate()` so `WS_EX_NOACTIVATE` stays set.
5. **Avoid `Alt`-based and `Ctrl+Space` default shortcuts:** `Alt` activates Notepad/Word menu bars (KeyTips); `Ctrl+Space` and `Ctrl+Shift+Z` reset character formatting in Word; `Ctrl+Alt+Space` opens Claude Desktop Quick Entry; `Ctrl+Shift+Space` inserts a non-breaking space in Word. Default must stay `lctrl+lshift` with `+x` / double-tap for long sessions and the **140 ms hold debounce**.
6. **Pin `tokenizers>=0.20.0,<1.0.0`:** `tokenizers 1.0.1` removed `Encoding.offsets` and `Tokenizer.token_to_id`, which breaks `app/punctuate.py`.
7. **Keep `tok.no_truncation()` and `tok.no_padding()` in `app/punctuate.py`:** `tokenizer.json` ships with a 512-token truncation limit that silently stops punctuating long chapters after ~880 Gujarati characters.
8. **Use `cls_id=1, sep_id=1` for Horizon punctuation ONNX:** Matches `config.json` and upstream `punctuate.py` (with `model_quantized.onnx`).
9. **Session-ID guard on async workers:** Every chunk/final result must check `session_id == self._session_id` before pasting or updating UI so cancelled sessions never leak stale text into Word.
10. **Keep `ctypes.WinDLL` (not `ctypes.Win32DLL`):** Standard Python on Windows uses `ctypes.WinDLL`.

## Known Gotchas

- **`cactus-needle` vs `cactus-compute`:** Use `cactus-compute>=4.4.0`. Older `cactus-needle` fails to fetch its native DLL (404 on Hugging Face).
- **Cactus native DLL memory:** Unloading `ShrutiEngine` frees the Python reference, though the native C DLL retains its ~51 MB allocation inside the process. `OfflinePunctuator` (~337 MB) and `SraVaaniEngine` unload cleanly back to OS memory (`gc.collect()`).
- **Windows `WM_DELETE_WINDOW`:** Clicking `X` on the main Settings window calls `minimize_to_pill()` (Wispr-Flow-style background standby). Full exit is via `pill menu → Quit`, tray `→ Quit`, or the red `Quit App` button.
- **Stop stray processes when testing changes:** Check `Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*BookWrite*main.py*' }` before launching a new build.

## Before Finishing Any Change

1. Run `tests\smoke_test.py` with offline env vars set.
2. Confirm no leftover `pythonw.exe` test processes remain.
3. Confirm `.gitignore` still excludes `.venv/`, `models/`, `config.json`, `*.wav`, and `*.log`.
4. Update `README.md`, `docs/ARCHITECTURE.md`, or `docs/USER_GUIDE.md` if shortcuts, models, or config fields change.
