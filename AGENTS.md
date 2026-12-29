# AGENTS.md — guj-offline-asr (DFlow)

Repository instructions and architectural invariants for contributors and AI coding agents.

## Project Purpose

**DFlow** (`guj-offline-asr`) is a **100% offline Windows desktop dictation utility** for writing **Gujarati, English, and mixed Gujarati–English ("Gujlish")** directly into **Microsoft Word** and other desktop apps. Zero cloud APIs, zero telemetry, zero audio saved to disk.

## Key Commands

All commands run from `D:\Project\BookWrite` using the project `.venv`:

```powershell
# Launch app (GUI, no console)
.\Start DFlow.bat

# Launch app with console logs (debugging)
.\Start DFlow (Debug).bat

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
| `main.py` | Calls `enforce_offline_env()` **before** any model/hub import, enables DPI awareness, enforces single-instance mutex (`Local\DFlowOfflineMutex`), supports `--self-test`, starts `DFlowApp`. |
| `app/config.py` | `AppConfig` dataclass, frozen-safe `BASE_DIR` / `DATA_DIR` (`%LOCALAPPDATA%\DFlow`), atomic JSON save, `enforce_offline_env()` (sets `CACTUS_LIB_PATH` when bundled). |
| `app/audio.py` | Deduplicated mic listing, `resolve_auto_mic()` (prefers Bluetooth/USB/wired headsets over built-in mic), in-memory 16 kHz mono `AudioRecorder`, and `pop_ready_chunk()`. |
| `app/engines.py` | `ShrutiEngine` (`cactus-compute` `Whistle`) and `SraVaaniEngine` (`sherpa-onnx` INT8 NeMo TDT, `feature_dim=128`, optional `bpe.vocab` hotwords via `config.json`). |
| `app/punctuate.py` | `OfflinePunctuator` (`onnxruntime` + `tokenizers` running `Horizon-Labs/punctuation-restoration-small` INT8 ONNX). Adds `. , ? : -` + English casing while leaving Gujarati untouched. |
| `app/hotkeys.py` | `GlobalHotkeyManager` (`pynput`). Hybrid mode (`lctrl+lshift` hold = short, **2× tap** = long, `esc` = cancel, **140 ms hold debounce**, NO `+ X`). |
| `app/paste.py` | Win32 `CF_UNICODETEXT` clipboard save/set/restore, `SendInput` with `MapVirtualKeyW` scan codes, modifier release guard, `restore_focus()`, and `make_window_noactivate()`. |
| `app/pill.py` | Single sleek mic capsule (vertical left/right, horizontal bottom), `SnapZonesOverlay` (3 magnetic dock zones), `FloatingTooltip`, and `WhitePopupMenu` with `Mic in use:` footer. |
| `app/ui.py` | Warm-white `DFlowApp` Tkinter UI (3 sidebar views: **Home** / **Settings** / **Guide & Privacy**), 5 toggle switches with English+Gujarati `?` popups, default-ON RAM history, **parallel ASR + punctuator pre-warm**, and 600 s idle auto-unload. |

## Non-Negotiable Invariants (Do Not Break!)

1. **Offline & zero-telemetry first:** `enforce_offline_env()` must run in `main.py` before importing `huggingface_hub`, `cactus`, `sherpa_onnx`, or `onnxruntime`. Keep `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1`.
2. **Never write user audio or transcripts to disk:** Audio lives strictly in RAM (`AudioRecorder._buffer`). Session history is RAM-only (`self._history`) and cleared on exit.
3. **Never simulate character-by-character typing for Gujarati:** Always paste via `CF_UNICODETEXT` clipboard (`Ctrl+V`).
4. **Never steal focus from Word on pill/menu/snap clicks:** Every `Toplevel` in `app/pill.py` (`win`, `tooltip`, `menu`, `sub_win`, and all 3 `snap_overlay` zones) must call `make_window_noactivate()`.
5. **Avoid `Alt`, `Ctrl+Space`, and `Ctrl+Shift+X`:** `Alt` activates menu bars/KeyTips; `Ctrl+Space`/`Ctrl+Shift+Z` reset Word formatting; `Ctrl+Alt+Space` opens Claude Desktop; `Ctrl+Shift+X` triggers Strikethrough in rich-text editors. Keep `lctrl+lshift` with **2× tap** for Long Session and **140 ms hold debounce**.
6. **Core paste invariants stay always ON:** `auto_paste=True`, `append_space=True`, `restore_clipboard=True` (no user toggles cluttering Settings).
7. **Pin `tokenizers>=0.20.0,<1.0.0`:** `tokenizers 1.0.1` removed `Encoding.offsets` and `Tokenizer.token_to_id`.
8. **Keep `tok.no_truncation()` and `tok.no_padding()` in `app/punctuate.py`:** `tokenizer.json` ships with a 512-token truncation limit.
9. **Use `cls_id=1, sep_id=1` for Horizon punctuation ONNX.**
10. **Session-ID guard on async workers:** Check `session_id == self._session_id` before pasting or updating UI.
11. **Keep parallel pre-warm (`_ensure_engine_loading_async` + `_ensure_punct_loading_async`)** when recording starts so first cold wake finishes while the user speaks.
12. **Keep `ctypes.WinDLL` (not `ctypes.Win32DLL`).**

## Known Gotchas

- **`cactus-needle` vs `cactus-compute`:** Use `cactus-compute>=4.4.0`. Older `cactus-needle` fails to fetch its native DLL (404).
- **Cactus native DLL memory:** Unloading `ShrutiEngine` frees the Python reference, though the native C DLL retains its ~51 MB allocation in-process. `OfflinePunctuator` (~337 MB) and `SraVaaniEngine` unload cleanly back to OS memory (`gc.collect()`).
- **Windows `WM_DELETE_WINDOW`:** Clicking `X` calls `minimize_to_pill()`. Full exit is via pill `⋯` menu → `Quit DFlow`, tray → `Quit DFlow`, or sidebar → `Quit DFlow`.
- **Stop stray processes when testing:** Check `Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'DFlow.exe' -or $_.CommandLine -like '*BookWrite*main.py*' }`.

## Before Finishing Any Change

1. Run `tests\smoke_test.py` with offline env vars set.
2. Confirm no leftover test processes remain.
3. Confirm `.gitignore` excludes `.venv/`, `models/`, `config.json`, `build/`, `dist/`, `installer/output/`, `runtime/`, `*.wav`, and `*.log`.
4. Update `README.md`, `docs/ARCHITECTURE.md`, or `docs/USER_GUIDE.md` if shortcuts, models, or config fields change.
