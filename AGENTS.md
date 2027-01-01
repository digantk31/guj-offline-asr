# AGENTS.md — guj-offline-asr (`DFlow`)

Complete onboarding guide, architectural invariants, and extension playbooks for contributors and AI coding agents.

## Project Purpose

**DFlow** (`guj-offline-asr`) is a **100% offline Windows desktop dictation utility** for writing **Gujarati, English, and mixed Gujarati–English ("Gujlish")** directly into **Microsoft Word** and other desktop apps. Zero cloud APIs, zero telemetry, zero audio saved to disk.

- **Latest Release:** [`v1.1.0`](https://github.com/digantk31/guj-offline-asr/releases/tag/v1.1.0) (`DFlow-Setup-1.1.0-Offline.exe`, ~727 MB, unsigned per-user Inno Setup installer).
- **Local paths:** Source config lives at `<repo>/config.json`; frozen installer saves user config at `%LOCALAPPDATA%\DFlow\config.json` and installs binaries to `%LOCALAPPDATA%\Programs\DFlow`.

## Key Commands

Run from the repository root using the project `.venv` (never pollute global Python):

```powershell
# Launch app (GUI, no console)
.\Start DFlow.bat

# Launch app with console logs (debugging)
.\Start DFlow (Debug).bat

# Run reproducible offline smoke test (no internet, no mic required)
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe tests\smoke_test.py

# Build standalone offline Windows installer (PyInstaller + Inno Setup 6)
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version 1.1.0

# Re-download / verify all models (requires internet once)
.\.venv\Scripts\python.exe setup_models.py
```

## Architecture Map

| File | Responsibility |
| :--- | :--- |
| `main.py` | Calls `enforce_offline_env()` **before** any model/hub import, enables DPI awareness, enforces single-instance mutex (`Local\DFlowOfflineMutex`), supports `--self-test`, starts `DFlowApp`. |
| `app/config.py` | `AppConfig` dataclass, frozen-safe `BASE_DIR` / `DATA_DIR` (`%LOCALAPPDATA%\DFlow`), atomic JSON save, `enforce_offline_env()` (sets `CACTUS_LIB_PATH` & `TINYASR_LIB_PATH` when bundled). |
| `app/audio.py` | Deduplicated mic listing, `resolve_auto_mic()` (prefers Bluetooth/USB/wired headsets over built-in mic), `resolve_effective_mic()`, in-memory 16 kHz mono `AudioRecorder`, and `pop_ready_chunk()`. |
| `app/engines.py` | `ShrutiEngine` (`cactus-compute` `Whistle`), `SraVaaniEngine` (`sherpa-onnx` INT8 NeMo TDT, `feature_dim=128`, optional `bpe.vocab` hotwords via `config.json`), and `TinyASREngine` (`tinyasr.dll` C API v10, INT4 Zapformer, Silero VAD, `tinypar`, context biasing). |
| `app/punctuate.py` | `OfflinePunctuator` (`onnxruntime` + `tokenizers` running `Horizon-Labs/punctuation-restoration-small` INT8 ONNX). Adds `. , ? : -` + English casing while leaving Gujarati untouched. |
| `app/hotkeys.py` | `GlobalHotkeyManager` (`pynput`). Hybrid mode (`lctrl+lshift` hold = short, **2× tap** = long, `esc` = cancel, **140 ms hold debounce**, NO `+ X`). |
| `app/paste.py` | Win32 `CF_UNICODETEXT` clipboard save/set/restore, `SendInput` with `MapVirtualKeyW` scan codes, modifier release guard, `restore_focus()`, and `make_window_noactivate()`. |
| `app/pill.py` | Single sleek mic capsule (vertical left/right, horizontal bottom), `SnapZonesOverlay` (3 magnetic dock zones), `FloatingTooltip`, and `WhitePopupMenu` with `Mic in use:` footer. |
| `app/ui.py` | Warm-white `DFlowApp` Tkinter UI (3 sidebar views: **Home** / **Settings** / **Guide & Privacy**), 5 custom toggle switches with English+Gujarati `?` popups, default-ON RAM history, **parallel ASR + punctuator pre-warm**, and 600 s idle auto-unload. |
| `installer/make_icon.py` | Renders Option A **D-Wave Monogram** at 1024 px → `assets/icon.ico` (`16`–`256 px`). |
| `installer/DFlow.spec` | PyInstaller `--onedir` spec (collects `sherpa_onnx`, `onnxruntime`, `tokenizers`, `cactus`, PortAudio, `assets/icon.ico`, `runtime/cactus/libcactus.dll`, `runtime/tinyasr/tinyasr.dll`). |
| `installer/DFlow.iss` | Inno Setup 6 per-user wizard script (`-Offline` with `models/` or `-Slim` without). |
| `installer/build_installer.ps1` | End-to-end build: icon → stage `libcactus.dll` & verify `tinyasr.dll` → PyInstaller → offline `DFlow.exe --self-test` → Inno Setup. |

## Non-Negotiable Invariants (Do Not Break!)

1. **Offline & zero-telemetry first:** `enforce_offline_env()` must run in `main.py` before importing `huggingface_hub`, `cactus`, `sherpa_onnx`, or `onnxruntime`. Keep `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `HF_HUB_DISABLE_TELEMETRY=1`, `CACTUS_TELEMETRY=0`, `NEEDLE_TELEMETRY=0`, `DO_NOT_TRACK=1`.
2. **Never write user audio or transcripts to disk:** Audio lives strictly in RAM (`AudioRecorder._buffer`). Session history is RAM-only (`self._history`) and cleared on exit.
3. **Never touch Tkinter widgets from worker threads:** Always push events into `self._events` (`queue.Queue`), consumed on the main thread by `_poll_events()`.
4. **Never simulate character-by-character typing for Gujarati:** Always paste via `CF_UNICODETEXT` clipboard (`Ctrl+V`).
5. **Never steal focus from Word on pill/menu/snap clicks:** Every `Toplevel` in `app/pill.py` (`win`, `tooltip`, `menu`, `sub_win`, and all 3 `snap_overlay` zones) must call `make_window_noactivate()`.
6. **Avoid `Alt`, `Ctrl+Space`, and `Ctrl+Shift+X`:** `Alt` activates menu bars/KeyTips; `Ctrl+Space`/`Ctrl+Shift+Z` reset Word formatting; `Ctrl+Alt+Space` opens Claude Desktop; `Ctrl+Shift+X` triggers Strikethrough in rich-text editors. Keep `lctrl+lshift` with **2× tap** for Long Session and **140 ms hold debounce**.
7. **Core paste invariants stay always ON:** `auto_paste=True`, `append_space=True`, `restore_clipboard=True` (enforced inside `load_config()`, no user toggles cluttering Settings).
8. **Pin `tokenizers>=0.20.0,<1.0.0`:** `tokenizers 1.0.1` removed `Encoding.offsets` and `Tokenizer.token_to_id`.
9. **Keep `tok.no_truncation()` and `tok.no_padding()` in `app/punctuate.py`:** `tokenizer.json` ships with a 512-token truncation limit.
10. **Use `cls_id=1, sep_id=1` for Horizon punctuation ONNX.**
11. **Session-ID guard on async workers:** Check `session_id == self._session_id` before pasting or updating UI.
12. **Keep parallel pre-warm (`_ensure_engine_loading_async` + `_ensure_punct_loading_async`)** when recording starts so first cold wake finishes while the user speaks (`_engine_needs_punct()` skips external punctuator for `tinyasr`, which has built-in punctuation).
13. **Keep `ctypes.WinDLL` (not `ctypes.Win32DLL`).**

## Extension Playbooks (How to Add Features Cleanly)

### Adding a New Offline ASR Engine
1. Add its folder constant in `app/config.py` and download step in `setup_models.py` (with pinned SHA-256 verification; all 14 existing model files are verified).
2. Implement a class in `app/engines.py` with `.load()`, `.transcribe(audio: np.ndarray) -> str` (16 kHz mono float32, no disk WAVs), and `.close()`.
3. Register metadata in `ENGINE_META` (`label`, `short`, `badge`, `detail`) and update `get_engine_availability()`, `build_engine()`, and `load_config()`'s allowed-engine tuple.
4. Add a selectable card in `app/ui.py` (`_build_settings_page` loop) and pill menu entry (`_build_pill_menu_items`).
5. Add any new native runtime packages to `installer/DFlow.spec` (`collect_all`) and verify in `main.py:_run_self_test()` + `tests/smoke_test.py`.

### Adding a New Settings Toggle
1. Add the boolean field (and clear default) to `AppConfig` in `app/config.py` and `config.example.json`.
2. Append an entry to `PREFERENCE_INFO` in `app/ui.py` with **all 5 keys**: `key`, `title`, `short`, `en`, and **`gu`** (plain Gujarati keeping English Word/Windows button names recognizable!).
3. Handle any immediate side effect inside `_toggle_preference()` in `app/ui.py`.
4. Update the assertion in `tests/smoke_test.py` (`len(PREFERENCE_INFO)`) and document in `docs/ARCHITECTURE.md` + `docs/USER_GUIDE.md`.

### Adding or Changing a Hotkey Preset
1. Add to `HOTKEY_PRESETS` and `HOTKEY_SHORT` in `app/config.py`.
2. Update `_matches_group()` / `_allowed_tokens()` in `app/hotkeys.py` if introducing a new modifier or key.
3. Verify it does **not** clash with Word (`Ctrl+Space`, `Ctrl+Shift+Z`, `Ctrl+Shift+Space`), Notepad (`Alt`), Claude Desktop (`Ctrl+Alt+Space`), or Strikethrough (`Ctrl+Shift+X`).
4. Add a state-machine test case in `tests/smoke_test.py:test_hotkeys()`.

### Cutting a New Release (`vX.Y.Z`)
1. Bump `APP_VERSION` in `app/config.py`.
2. Run `tests\smoke_test.py` strictly offline (must exit 0 with zero warnings).
3. Run `powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version X.Y.Z` (verifies frozen `--self-test` automatically).
4. Update release links in `README.md`, `docs/INSTALLATION.md`, and `docs/USER_GUIDE.md`.
5. Commit, push `main`, and upload `installer\output\DFlow-Setup-X.Y.Z-Offline.exe` to a new GitHub Release tagged `vX.Y.Z`.

## Design System Quick Reference
- Palette: `#FAF9F6` canvas, `#F3F1EC` sidebar, `#FFFFFF` cards, `#E6E3DC` border, `#18181B` primary text, `#71717A` muted, `#10B981` emerald accent (`#ECFDF5` soft, `#059669` dark), `#EF4444` recording, `#F59E0B` busy, `#94A3B8` standby dot.
- Logo: **Option A — D-Wave Monogram** (keep `installer/make_icon.py`, `make_brand_badge()`, and `make_tray_image()` visually in sync).
- Keep the **Home** page free of checkboxes, scratchpads, and technical jargon.

## Known Gotchas

- **`cactus-needle` vs `cactus-compute`:** Use `cactus-compute>=4.4.0`. Older `cactus-needle` fails to fetch its native DLL (404).
- **Cactus native DLL memory:** Unloading `ShrutiEngine` frees Python references, though the native C DLL retains its allocation in-process (`94.3 MB` loaded / `113.3 MB` after `close()` in our isolated `v1.1.0` benchmark). `OfflinePunctuator` (~340 MB), `SraVaaniEngine`, and `TinyASREngine` (`47.7 MB` after `close()`) unload cleanly back to OS memory (`gc.collect()`).
- **Windows `WM_DELETE_WINDOW`:** Clicking `X` calls `minimize_to_pill()`. Full exit is via pill `⋯` menu → `Quit DFlow`, tray → `Quit DFlow`, or sidebar → `Quit DFlow`.
- **Windows Explorer icon cache:** Overwriting an installer `.exe` at the exact same filename can briefly show the old icon until `F5` or `ie4uinit.exe -show`.
- **Do not rename a live `.venv` directory:** Windows venv wrapper executables hardcode their absolute Python path.
- **Stop stray processes when testing changes:** Check `Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'DFlow.exe' -or $_.CommandLine -like '*main.py*' }`.

## Before Finishing Any Change

1. Run `tests\smoke_test.py` with offline env vars set.
2. Confirm no leftover test processes remain.
3. Confirm `.gitignore` excludes `.venv/`, `models/`, `config.json`, `build/`, `dist/`, `installer/output/`, `runtime/`, `*.wav`, and `*.log`.
4. Update `README.md`, `docs/ARCHITECTURE.md`, or `docs/USER_GUIDE.md` if shortcuts, models, UI toggles, or config fields change.
5. Update `THIRD_PARTY_NOTICES.md` (and `LICENSES/` if a new license text applies) whenever adding or upgrading models, native binaries, or Python dependencies.
