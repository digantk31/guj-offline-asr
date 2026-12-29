from __future__ import annotations

import threading
import time
from typing import Callable

from pynput import keyboard


def _normalize_key(key: keyboard.Key | keyboard.KeyCode) -> str | None:
    if isinstance(key, keyboard.Key):
        if key in (keyboard.Key.ctrl, keyboard.Key.ctrl_l):
            return "ctrl_l"
        if key == keyboard.Key.ctrl_r:
            return "ctrl_r"
        if key in (keyboard.Key.alt, keyboard.Key.alt_l):
            return "alt_l"
        if key in (keyboard.Key.alt_r, keyboard.Key.alt_gr):
            return "alt_r"
        if key in (keyboard.Key.shift, keyboard.Key.shift_l):
            return "shift_l"
        if key == keyboard.Key.shift_r:
            return "shift_r"
        if key == keyboard.Key.space:
            return "space"
        if key == keyboard.Key.esc:
            return "esc"
        if key == keyboard.Key.scroll_lock:
            return "scroll_lock"
        if key == keyboard.Key.pause:
            return "pause"
        return key.name
    if isinstance(key, keyboard.KeyCode):
        if key.vk is not None:
            if key.vk == 0xA2:
                return "ctrl_l"
            if key.vk == 0xA3:
                return "ctrl_r"
            if key.vk == 0xA4:
                return "alt_l"
            if key.vk == 0xA5:
                return "alt_r"
            if key.vk == 0xA0:
                return "shift_l"
            if key.vk == 0xA1:
                return "shift_r"
            if 0x41 <= key.vk <= 0x5A:
                return chr(key.vk).lower()
            if key.vk == 0x20:
                return "space"
            if key.vk == 0x1B:
                return "esc"
            if key.vk == 0x91:
                return "scroll_lock"
            if key.vk == 0x13:
                return "pause"
        if key.char:
            return key.char.lower()
    return None


def _matches_group(pressed: set[str], token: str) -> bool:
    if token == "ctrl":
        return "ctrl_l" in pressed or "ctrl_r" in pressed
    if token == "alt":
        return "alt_l" in pressed or "alt_r" in pressed
    if token == "shift":
        return "shift_l" in pressed or "shift_r" in pressed
    if token == "lctrl":
        return "ctrl_l" in pressed
    if token == "lalt":
        return "alt_l" in pressed
    if token == "lshift":
        return "shift_l" in pressed
    if token == "right_ctrl":
        return "ctrl_r" in pressed
    if token == "right_alt":
        return "alt_r" in pressed
    return token in pressed


def _allowed_tokens(spec: str) -> set[str]:
    mapping = {
        "lctrl": "ctrl_l",
        "lalt": "alt_l",
        "lshift": "shift_l",
        "right_ctrl": "ctrl_r",
        "right_alt": "alt_r",
    }
    return {mapping.get(t.strip(), t.strip()) for t in spec.split("+") if t.strip()}


class GlobalHotkeyManager:
    """Menu-bar-safe, clash-free Windows global hotkey manager.

    Hybrid mode (default with `lctrl+lshift`):
      • Hold Left Ctrl + Left Shift           -> short dictation (release to transcribe & paste)
      • Left Ctrl + Left Shift + X            -> starts / toggles Long Session (hands-free lock)
      • Double-tap Left Ctrl + Left Shift     -> also starts Long Session
      • Esc (while recording)                 -> cancels without pasting
      • Left Ctrl + Left Shift + <other key>  -> ignored cleanly (140ms hold debounce keeps
                                                 Ctrl+Shift+V/T/N/S/Z/Space/Arrows untouched!)
    """

    HOLD_DEBOUNCE_SEC = 0.14
    DOUBLE_TAP_MAX_HOLD = 0.36
    DOUBLE_TAP_WINDOW = 0.50
    LONG_EXTRA_KEY = "x"

    def __init__(
        self,
        on_short_start: Callable[[], None],
        on_short_stop: Callable[[], None],
        on_long_start: Callable[[], None],
        on_long_toggle: Callable[[], None],
        on_cancel: Callable[[], None],
        is_long_active: Callable[[], bool],
        is_recording: Callable[[], bool],
    ) -> None:
        self._on_short_start = on_short_start
        self._on_short_stop = on_short_stop
        self._on_long_start = on_long_start
        self._on_long_toggle = on_long_toggle
        self._on_cancel = on_cancel
        self._is_long_active = is_long_active
        self._is_recording = is_recording

        self._lock = threading.Lock()
        self._pressed: set[str] = set()
        self._hotkey_spec = "lctrl+lshift"
        self._mode = "hybrid"
        self._pending_short = False
        self._short_active = False
        self._chord_consumed = False
        self._press_started_at = 0.0
        self._last_quick_tap_at = 0.0
        self._last_toggle = 0.0
        self._debounce_timer: threading.Timer | None = None
        self._debounce_gen = 0
        self._listener: keyboard.Listener | None = None

    def configure(self, hotkey: str, mode: str) -> None:
        with self._lock:
            self._cancel_debounce_locked()
            self._hotkey_spec = hotkey
            self._mode = mode
            self._pending_short = False
            self._short_active = False
            self._chord_consumed = False
            self._press_started_at = 0.0
            self._last_quick_tap_at = 0.0
            self._pressed.clear()

    def start(self) -> None:
        if self._listener is not None:
            return
        self._listener = keyboard.Listener(
            on_press=self._handle_press,
            on_release=self._handle_release,
        )
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        with self._lock:
            self._cancel_debounce_locked()
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

    def _cancel_debounce_locked(self) -> None:
        self._debounce_gen += 1
        timer = self._debounce_timer
        self._debounce_timer = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass

    def _start_debounce_locked(self) -> None:
        self._cancel_debounce_locked()
        gen = self._debounce_gen
        self._pending_short = True

        def _fire() -> None:
            do_start = False
            with self._lock:
                if gen != self._debounce_gen or not self._pending_short:
                    return
                if not self._spec_satisfied(self._pressed, self._hotkey_spec) or self._chord_consumed:
                    self._pending_short = False
                    return
                self._pending_short = False
                self._short_active = True
                do_start = True
            if do_start:
                self._spawn(self._on_short_start)

        timer = threading.Timer(self.HOLD_DEBOUNCE_SEC, _fire)
        timer.daemon = True
        self._debounce_timer = timer
        timer.start()

    def _spec_satisfied(self, pressed: set[str], spec: str) -> bool:
        parts = [p.strip() for p in spec.split("+") if p.strip()]
        return all(_matches_group(pressed, p) for p in parts)

    def _spawn(self, fn: Callable[[], None]) -> None:
        threading.Thread(target=fn, daemon=True).start()

    def _now(self) -> float:
        return time.monotonic()

    def _handle_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        norm = _normalize_key(key)
        if not norm:
            return

        action: Callable[[], None] | None = None
        with self._lock:
            is_repeat = norm in self._pressed
            self._pressed.add(norm)
            if is_repeat:
                return

            long_now = self._is_long_active()
            rec_now = self._is_recording()
            now = self._now()

            # Esc cancels any active or pending recording without pasting
            if norm == "esc" and (rec_now or self._short_active or self._pending_short):
                self._cancel_debounce_locked()
                self._pending_short = False
                self._short_active = False
                self._chord_consumed = True
                self._last_quick_tap_at = 0.0
                self._spawn(self._on_cancel)
                return

            if self._mode == "hybrid":
                base_held = self._spec_satisfied(self._pressed, self._hotkey_spec)
                allowed_norm = _allowed_tokens(self._hotkey_spec)

                # Explicit Long Session chord: L-Ctrl + L-Shift + X (unused in Word, Notepad & Claude!)
                if base_held and norm == self.LONG_EXTRA_KEY and self._pressed.issubset(allowed_norm | {self.LONG_EXTRA_KEY}):
                    if (now - self._last_toggle) > 0.35:
                        self._cancel_debounce_locked()
                        self._pending_short = False
                        self._last_toggle = now
                        self._chord_consumed = True
                        self._last_quick_tap_at = 0.0
                        if self._short_active or long_now:
                            self._short_active = False
                            action = self._on_long_start if not long_now else self._on_long_toggle
                        else:
                            action = self._on_long_toggle
                # Any other 3rd key (V, T, N, S, Z, Space, Arrows, etc.) cancels silently!
                elif (self._short_active or self._pending_short) and norm not in allowed_norm:
                    was_active = self._short_active
                    self._cancel_debounce_locked()
                    self._pending_short = False
                    self._short_active = False
                    self._chord_consumed = True
                    self._last_quick_tap_at = 0.0
                    if was_active:
                        action = self._on_cancel
                elif base_held and not self._chord_consumed and self._pressed.issubset(allowed_norm):
                    if long_now:
                        if (now - self._last_toggle) > 0.35:
                            self._last_toggle = now
                            self._chord_consumed = True
                            self._last_quick_tap_at = 0.0
                            action = self._on_long_toggle
                    elif not self._short_active and not self._pending_short:
                        # Quick double-tap also locks into Long Session
                        if self._last_quick_tap_at and (now - self._last_quick_tap_at) <= self.DOUBLE_TAP_WINDOW:
                            self._last_quick_tap_at = 0.0
                            self._chord_consumed = True
                            self._last_toggle = now
                            action = self._on_long_start
                        else:
                            # Wait 140ms before starting mic so Ctrl+Shift+V/T/Arrow never flash the pill!
                            self._press_started_at = now
                            self._start_debounce_locked()
            elif self._mode == "push_to_talk":
                if self._spec_satisfied(self._pressed, self._hotkey_spec) and not self._short_active:
                    self._short_active = True
                    action = self._on_short_start
            else:  # toggle
                if self._spec_satisfied(self._pressed, self._hotkey_spec) and not self._short_active:
                    if (now - self._last_toggle) > 0.35:
                        self._short_active = True
                        self._last_toggle = now
                        action = self._on_long_toggle

        if action is not None:
            self._spawn(action)

    def _handle_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        norm = _normalize_key(key)
        if not norm:
            return

        action: Callable[[], None] | None = None
        with self._lock:
            self._pressed.discard(norm)
            if norm in ("ctrl_l", "ctrl_r") and key == keyboard.Key.ctrl:
                self._pressed.discard("ctrl_l")
                self._pressed.discard("ctrl_r")
            if norm in ("alt_l", "alt_r") and key == keyboard.Key.alt:
                self._pressed.discard("alt_l")
                self._pressed.discard("alt_r")
            if norm in ("shift_l", "shift_r") and key == keyboard.Key.shift:
                self._pressed.discard("shift_l")
                self._pressed.discard("shift_r")

            base_held = self._spec_satisfied(self._pressed, self._hotkey_spec)
            if not base_held:
                now = self._now()
                if self._mode == "hybrid":
                    if self._pending_short:
                        # Released before 140ms -> quick tap for double-tap detection; mic never even opened!
                        self._cancel_debounce_locked()
                        self._pending_short = False
                        self._last_quick_tap_at = now
                    elif self._short_active:
                        held_for = now - self._press_started_at
                        self._short_active = False
                        if held_for <= self.DOUBLE_TAP_MAX_HOLD:
                            self._last_quick_tap_at = now
                            action = self._on_cancel
                        else:
                            self._last_quick_tap_at = 0.0
                            action = self._on_short_stop
                elif self._mode == "push_to_talk" and self._short_active:
                    self._short_active = False
                    action = self._on_short_stop
                elif self._mode == "toggle":
                    self._short_active = False

                allowed_norm = _allowed_tokens(self._hotkey_spec)
                if not self._pressed or self._pressed.isdisjoint(allowed_norm):
                    self._chord_consumed = False

        if action is not None:
            self._spawn(action)
