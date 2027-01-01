r"""Reproducible offline smoke test for DFlow (no internet, no mic required).

Run:
    $env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"
    $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
    .\.venv\Scripts\python.exe tests\smoke_test.py
"""

from __future__ import annotations

import ctypes
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import enforce_offline_env

enforce_offline_env()

from pynput import keyboard

from app.audio import SAMPLE_RATE, AudioRecorder, resolve_effective_mic
from app.engines import TinyASREngine, _join_tinyasr_words, get_engine_availability
from app.hotkeys import GlobalHotkeyManager
from app.paste import GWL_EXSTYLE, WS_EX_NOACTIVATE, get_clipboard_text, get_window_hwnd, set_clipboard_text
from app.punctuate import OfflinePunctuator, is_punct_model_ready
from app.ui import PREFERENCE_INFO, DFlowApp


def test_hotkeys() -> None:
    events: list[str] = []
    state = {"long": False, "rec": False}
    hk = GlobalHotkeyManager(
        on_short_start=lambda: (events.append("short_start"), state.update(rec=True)),
        on_short_stop=lambda: (events.append("short_stop"), state.update(rec=False)),
        on_long_start=lambda: (events.append("long_start"), state.update(long=True, rec=True)),
        on_long_toggle=lambda: (
            events.append("long_toggle"),
            state.update(long=not state["long"], rec=not state["long"]),
        ),
        on_cancel=lambda: (events.append("cancel"), state.update(long=False, rec=False)),
        is_long_active=lambda: state["long"],
        is_recording=lambda: state["rec"],
    )
    hk._spawn = lambda fn: fn()
    hk.configure("lctrl+lshift", "hybrid")

    # 1. Ctrl+Shift+X / V / Z / Space within 140ms debounce -> ZERO events (strikethrough-safe!)
    for third in (
        keyboard.KeyCode.from_vk(0x58),  # X
        keyboard.KeyCode.from_vk(0x56),  # V
        keyboard.KeyCode.from_vk(0x5A),  # Z
        keyboard.Key.space,
    ):
        events.clear()
        hk._handle_press(keyboard.Key.ctrl_l)
        hk._handle_press(keyboard.Key.shift_l)
        time.sleep(0.03)
        hk._handle_press(third)
        time.sleep(0.16)
        hk._handle_release(third)
        hk._handle_release(keyboard.Key.shift_l)
        hk._handle_release(keyboard.Key.ctrl_l)
        assert events == [], f"Debounce failed for {third}: {events}"

    # 2. Short hold (>0.36s) -> release
    events.clear()
    hk._handle_press(keyboard.Key.ctrl_l)
    hk._handle_press(keyboard.Key.shift_l)
    time.sleep(0.42)
    hk._handle_release(keyboard.Key.shift_l)
    hk._handle_release(keyboard.Key.ctrl_l)
    assert events == ["short_start", "short_stop"], f"Short hold failed: {events}"

    # 3. Double-tap locks long session with zero short flicker
    events.clear()
    time.sleep(0.38)
    hk._handle_press(keyboard.Key.ctrl_l)
    hk._handle_press(keyboard.Key.shift_l)
    time.sleep(0.05)
    hk._handle_release(keyboard.Key.shift_l)
    hk._handle_release(keyboard.Key.ctrl_l)
    time.sleep(0.12)
    hk._handle_press(keyboard.Key.ctrl_l)
    hk._handle_press(keyboard.Key.shift_l)
    time.sleep(0.05)
    hk._handle_release(keyboard.Key.shift_l)
    hk._handle_release(keyboard.Key.ctrl_l)
    assert events == ["long_start"] and state["long"], f"Double-tap failed: {events}"

    # 4. Single tap finishes active long session
    events.clear()
    time.sleep(0.38)
    hk._handle_press(keyboard.Key.ctrl_l)
    hk._handle_press(keyboard.Key.shift_l)
    time.sleep(0.05)
    hk._handle_release(keyboard.Key.shift_l)
    hk._handle_release(keyboard.Key.ctrl_l)
    assert events == ["long_toggle"] and not state["long"], f"Long finish failed: {events}"

    # 5. Esc cancels active long session
    state.update(long=True, rec=True)
    events.clear()
    hk._handle_press(keyboard.Key.esc)
    hk._handle_release(keyboard.Key.esc)
    assert events == ["cancel"] and not state["long"], f"Esc cancel failed: {events}"
    print("[PASS] Hotkey hybrid state machine (+X removed, 140ms debounce)")


def test_audio_and_autodetect() -> None:
    _, label, is_auto = resolve_effective_mic(None, None)
    assert is_auto and label.startswith("Auto-detect"), f"Bad auto-detect label: {label!r}"

    # Unplugged saved mic gracefully falls back to Auto-detect
    _, fb_label, fb_auto = resolve_effective_mic(9999, "NonExistent Bluetooth Earbuds")
    assert fb_auto and fb_label.startswith("Auto-detect"), f"Fallback failed: {fb_label!r}"

    rec = AudioRecorder()
    rec._recording = True
    rec._buffer = np.zeros(9 * SAMPLE_RATE, dtype=np.float32)
    assert rec.pop_ready_chunk(soft_sec=8.0, pause_sec=0.65) is None, "Silence should be dropped"

    speech = (np.random.randn(8 * SAMPLE_RATE) * 0.08).astype(np.float32)
    pause = np.zeros(SAMPLE_RATE, dtype=np.float32)
    rec._buffer = np.concatenate((speech, pause))
    chunk = rec.pop_ready_chunk(soft_sec=8.0, pause_sec=0.65)
    assert chunk is not None and chunk.size >= 8 * SAMPLE_RATE
    assert rec._buffer.size < SAMPLE_RATE

    rec._buffer = (np.random.randn(19 * SAMPLE_RATE) * 0.08).astype(np.float32)
    chunk2 = rec.pop_ready_chunk(soft_sec=8.0, hard_sec=18.0)
    assert chunk2 is not None and chunk2.size > 9 * SAMPLE_RATE
    print(f"[PASS] Audio chunker + mic auto-detect ({label})")


def test_clipboard_unicode() -> None:
    prev = get_clipboard_text()
    sample = "Hello, તમે શું કરો છો? 10:30 વાગ્યે meeting માટે laptop લઈને આવજો."
    try:
        assert set_clipboard_text(sample), "Clipboard write failed"
        assert get_clipboard_text() == sample, "Unicode clipboard mismatch"
    finally:
        if prev is not None:
            set_clipboard_text(prev)
    print("[PASS] Unicode Gujarati + English clipboard roundtrip")


def test_punctuation_and_long_chunks() -> None:
    assert is_punct_model_ready(), "Punctuation model missing in models/punct-multilang-int8"
    p = OfflinePunctuator(num_threads=4)
    p.load()
    try:
        out = p.punctuate("તો તમે શું કરો છો હું મજા કરું છું hello what are you doing i am fine")
        assert "?" in out and "." in out and "Hello" in out and "I am" in out, f"Bad punct output: {out!r}"

        num_out = p.punctuate("કાલે 10:30 વાગ્યે meeting છે અને કિંમત 1,000 રૂપિયા છે")
        assert "10:30" in num_out and "1,000" in num_out, f"Number corrupted: {num_out!r}"

        long_in = ("આજે હું મારી નવી વાર્તાનો પહેલો અધ્યાય લખી રહ્યો છું શું તમે એ વાંચવા માંગો છો હા ચોક્કસ " * 25).strip()
        long_out = p.punctuate(long_in)
        assert long_out.count("?") >= 24 and long_out.count(".") >= 45, f"Tail truncated: {long_out[-120:]!r}"
    finally:
        p.close()
    print("[PASS] Offline punctuation, casing, numbers & >512-token chapters")


def test_tinyasr_engine() -> None:
    avail = get_engine_availability()
    assert avail["tinyasr"][0], f"TinyASR missing: {avail['tinyasr']}"

    joined = _join_tinyasr_words(
        [
            {"text": "Hello,", "start": 0.0, "end": 0.4},
            {"text": "તમે", "start": 0.4, "end": 0.7},
            {"text": "કેમ", "start": 0.7, "end": 1.0},
            {"text": "છો?", "start": 1.0, "end": 1.3},
            {"text": "\n\n", "start": 1.3, "end": 1.3, "join": True},
            {"text": "હું", "start": 1.4, "end": 1.6},
            {"text": "મજામાં", "start": 1.6, "end": 2.0},
            {"text": "છું.", "start": 2.0, "end": 2.2},
        ]
    )
    assert joined == "Hello, તમે કેમ છો?\n\nહું મજામાં છું.", f"Bad word join: {joined!r}"

    eng = TinyASREngine(num_threads=2, hotwords=["Dinesh", "Ahmedabad"])
    eng.load()
    try:
        assert eng.version >= 10, f"Unexpected TinyASR version: {eng.version}"
        assert any(l.lower() == "gu" for l in eng.languages), f"'gu' missing from {eng.languages}"
        out = eng.transcribe(np.zeros(16000 * 2, dtype=np.float32))
        assert out == "", f"Expected empty string for silence, got {out!r}"
        print(f"[PASS] TinyASR engine (API v{eng.version}, langs={eng.languages}, silence OK)")
    finally:
        eng.close()


def test_ui_pill_and_snap_zones() -> None:
    avail = get_engine_availability()
    assert avail["sravaani"][0] and avail["shruti"][0] and avail["tinyasr"][0], f"Missing models: {avail}"
    assert len(PREFERENCE_INFO) == 5, f"Expected 5 Settings toggles, got {len(PREFERENCE_INFO)}"

    app = DFlowApp()
    app.root.update()

    # Check pill + snap overlays are WS_EX_NOACTIVATE
    u32 = ctypes.WinDLL("user32")
    pill_hwnd = get_window_hwnd(app.pill.win)
    assert bool(u32.GetWindowLongPtrW(pill_hwnd, GWL_EXSTYLE) & WS_EX_NOACTIVATE), "Pill missing WS_EX_NOACTIVATE"

    # Exercise all 3 dock positions (left, right, bottom)
    for dock in ("left", "bottom", "right"):
        app.pill.snap_to_dock(dock, notify=False)
        app.root.update()

    # Exercise snap overlay show + hide
    app.pill.snap_overlay.show_and_highlight(20, app.root.winfo_screenheight() // 2)
    app.root.update()
    for zwin in app.pill.snap_overlay._zones.values():
        zhwnd = get_window_hwnd(zwin)
        assert bool(u32.GetWindowLongPtrW(zhwnd, GWL_EXSTYLE) & WS_EX_NOACTIVATE), "Snap zone missing WS_EX_NOACTIVATE"
    app.pill.snap_overlay.hide()

    # Exercise recording/busy/inserted pill states & white popup menu with footer
    app.pill.set_recording("0:05", 0.65, is_long=False)
    app.root.update()
    app.pill.set_recording("1:12", 0.80, is_long=True)
    app.root.update()
    app.pill.set_busy("Writing…")
    app.root.update()
    app.pill.set_inserted("Inserted ✓")
    app.root.update()
    app.pill.set_idle()
    app.root.update()

    items = app._build_pill_menu_items()
    app.pill.menu.show(400, 400, "left", items)
    app.root.update()
    app.pill.menu.close()

    # Exercise all 3 sidebar pages + history entry render
    app._append_history("Hello, મારું નામ દિગંત છે. કેમ છો?")
    for page in ("home", "settings", "guide", "home"):
        app._show_page(page)
        app.root.update()

    # Soft hide vs hard quit
    app.minimize_to_pill()
    app.root.update()
    assert app.root.state() == "withdrawn"
    app.quit_app()
    print("[PASS] Warm-white DFlow UI, 3 snap zones, WS_EX_NOACTIVATE, popup menu & clean shutdown")


def main() -> int:
    test_hotkeys()
    test_audio_and_autodetect()
    test_clipboard_unicode()
    test_punctuation_and_long_chunks()
    test_tinyasr_engine()
    test_ui_pill_and_snap_zones()
    print("\nAll DFlow offline smoke tests passed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
