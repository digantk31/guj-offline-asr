from __future__ import annotations

import gc
import os
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import numpy as np
from PIL import Image, ImageDraw

from .audio import SAMPLE_RATE, AudioRecorder, list_input_devices
from .config import (
    APP_ICON_PATH,
    BASE_DIR,
    CONFIG_PATH,
    HOTKEY_PRESETS,
    HOTKEY_SHORT,
    MODELS_DIR,
    AppConfig,
    load_config,
    save_config,
)
from .engines import ENGINE_META, build_engine, get_engine_availability
from .hotkeys import GlobalHotkeyManager
from .paste import (
    get_foreground_hwnd,
    is_valid_external_hwnd,
    paste_text_into_active_window,
    set_clipboard_text,
)
from .pill import WisprPill
from .punctuate import OfflinePunctuator, is_punct_model_ready

try:
    import pystray
except Exception:
    pystray = None

BG = "#14171D"
CARD = "#1D222B"
CARD_BORDER = "#2C3340"
TEXT = "#F1F3F7"
MUTED = "#98A2B3"
ACCENT = "#F59E0B"
ACCENT_HOVER = "#D97706"
GREEN = "#22C55E"
MINT = "#5EEAD4"
SLATE_DOT = "#94A3B8"
RED = "#EF4444"
INPUT_BG = "#11141A"


def pick_gujarati_font(root: tk.Tk) -> str:
    families = set(tkfont.families(root))
    for candidate in ("Noto Sans Gujarati", "Shruti", "Nirmala UI", "Segoe UI"):
        if candidate in families:
            return candidate
    return "Segoe UI"


def pick_ui_font(root: tk.Tk) -> str:
    families = set(tkfont.families(root))
    for candidate in ("Segoe UI Variable Text", "Segoe UI", "Nirmala UI"):
        if candidate in families:
            return candidate
    return "TkDefaultFont"


def make_tray_image(color_hex: str) -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((4, 4, size - 4, size - 4), fill="#1D222B", outline=color_hex, width=4)
    draw.rounded_rectangle((24, 15, 40, 38), radius=8, fill=color_hex)
    draw.arc((18, 22, 46, 46), start=0, end=180, fill=color_hex, width=3)
    draw.line((32, 46, 32, 52), fill=color_hex, width=3)
    draw.line((24, 52, 40, 52), fill=color_hex, width=3)
    return img


class BookWriteApp:
    def __init__(self) -> None:
        self.cfg: AppConfig = load_config()
        self.root = tk.Tk()
        self.root.title("BookWrite Voice — Offline Gujarati & English Dictation")
        self.root.configure(bg=BG)
        self.root.geometry("800x760")
        self.root.minsize(740, 660)
        if APP_ICON_PATH is not None:
            try:
                self.root.iconbitmap(str(APP_ICON_PATH))
            except Exception:
                pass
        # Wispr-Flow-style background standby: X hides to floating pill & tray; use menu -> Quit to exit!
        self.root.protocol("WM_DELETE_WINDOW", self.minimize_to_pill)

        self.ui_font = pick_ui_font(self.root)
        self.gu_font = pick_gujarati_font(self.root)

        self._events: queue.Queue[tuple] = queue.Queue()
        self._state = "standby"  # standby | loading | ready | recording | transcribing | error
        self._is_long_session = False
        self._session_id = 0
        self._session_queue: queue.Queue | None = None
        self._session_parts: list[str] = []
        self._session_live_text: str = ""
        self._session_target_hwnd = 0
        self._session_live_pasted = False

        self._engine = None
        self._engine_lock = threading.Lock()
        self._engine_loading = False
        self._engine_loaded_event = threading.Event()
        self._engine_version = 0
        self._punct: OfflinePunctuator | None = None
        self._punct_lock = threading.Lock()
        self._last_activity = time.monotonic()

        self._history: list[tuple[str, str, str]] = []
        self._last_transcript: str = ""
        self._level = 0.0
        self._tray = None
        self._quitting = False
        self._devices: list[tuple[int, str]] = []
        self._last_external_hwnd: int = 0
        self._snoozed_until: float = 0.0
        self._restore_job: str | None = None

        self._recorder = AudioRecorder(
            on_level=self._on_audio_level,
            on_max_duration=lambda: self._events.put(("finish_recording",)),
            max_seconds=self.cfg.max_record_seconds,
        )
        self._hotkeys = GlobalHotkeyManager(
            on_short_start=lambda: self._enqueue_hotkey("short_start"),
            on_short_stop=lambda: self._enqueue_hotkey("short_stop"),
            on_long_start=lambda: self._enqueue_hotkey("long_start"),
            on_long_toggle=lambda: self._enqueue_hotkey("long_toggle"),
            on_cancel=lambda: self._enqueue_hotkey("cancel"),
            is_long_active=lambda: self._state == "recording" and self._is_long_session,
            is_recording=lambda: self._state == "recording",
        )

        self._setup_styles()
        self._build_ui()

        self.pill = WisprPill(
            self.root,
            self.ui_font,
            on_start_long=self.start_long_session,
            on_done_recording=self.finish_recording,
            on_cancel_recording=self.cancel_recording,
            on_build_menu_items=self._build_pill_menu_items,
            on_moved=self._save_pill_position,
            get_tooltip_lines=self._get_tooltip_lines,
        )
        self.pill.place_initial(self.cfg.pill_x, self.cfg.pill_y)
        if not self.cfg.show_pill:
            self.pill.hide()

        self._setup_tray()
        self._hotkeys.configure(self.cfg.hotkey, self.cfg.mode)
        self._hotkeys.start()
        self._refresh_mics()
        self._update_hint()

        if self.cfg.low_ram_standby:
            short = ENGINE_META[self.cfg.engine]["short"]
            self._set_visual_state("standby", f"Standby (Low RAM) — press hotkey to wake {short}", SLATE_DOT)
        else:
            self._ensure_engine_loading_async()

        self.root.after(40, self._poll_events)
        self.root.after(70, self._tick_timer)
        self.root.after(150, self._track_foreground_window)
        self.root.after(250, self._poll_long_chunks)
        self.root.after(5000, self._check_idle_unload)

    def _enqueue_hotkey(self, kind: str) -> None:
        if kind != "cancel" and self._snoozed_until > time.monotonic():
            return
        self._events.put((f"hk_{kind}",))

    def _get_tooltip_lines(self) -> list[tuple[str, str]]:
        if self.cfg.mode == "hybrid" and self.cfg.hotkey == "lctrl+lshift":
            return [
                ("Hold", "L-Ctrl + L-Shift"),
                ("Long session:", "+ X  (or 2×)"),
            ]
        if self.cfg.mode == "hybrid" and self.cfg.hotkey == "lctrl+lalt":
            return [
                ("Hold", "L-Ctrl + L-Alt"),
                ("Long session:", "+ X  (or 2×)"),
            ]
        hk = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
        verb = "Hold" if self.cfg.mode == "push_to_talk" else "Dictate"
        return [(verb, hk)]

    def _setup_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background=CARD,
            foreground=MUTED,
            padding=(16, 8),
            font=(self.ui_font, 9, "bold"),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", CARD_BORDER)],
            foreground=[("selected", TEXT)],
        )
        style.configure(
            "TCombobox",
            fieldbackground=INPUT_BG,
            background=CARD,
            foreground=TEXT,
            arrowcolor=TEXT,
            bordercolor=CARD_BORDER,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", INPUT_BG)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", INPUT_BG)],
            selectforeground=[("readonly", TEXT)],
        )

    def _build_ui(self) -> None:
        hdr = tk.Frame(self.root, bg=BG, padx=20, pady=12)
        hdr.pack(fill="x")

        title_col = tk.Frame(hdr, bg=BG)
        title_col.pack(side="left")
        tk.Label(
            title_col,
            text="BookWrite Voice",
            bg=BG,
            fg=TEXT,
            font=(self.ui_font, 16, "bold"),
        ).pack(anchor="w")
        tk.Label(
            title_col,
            text="100% offline • Closing X hides to floating pill (use pill menu → Quit to exit)",
            bg=BG,
            fg=MUTED,
            font=(self.ui_font, 8),
        ).pack(anchor="w")

        right_hdr = tk.Frame(hdr, bg=BG)
        right_hdr.pack(side="right", anchor="center")

        tk.Button(
            right_hdr,
            text="Quit App",
            command=self.quit_app,
            bg="#3B1D22",
            fg="#FCA5A5",
            activebackground="#55252C",
            activeforeground="#FECACA",
            relief="flat",
            font=(self.ui_font, 8, "bold"),
            padx=10,
            pady=5,
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))

        tk.Label(
            right_hdr,
            text="●  OFFLINE ONLY",
            bg="#122B1E",
            fg=GREEN,
            font=(self.ui_font, 8, "bold"),
            padx=10,
            pady=5,
        ).pack(side="left")

        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        self.tab_dictate = tk.Frame(self.nb, bg=BG, padx=12, pady=10)
        self.tab_guide = tk.Frame(self.nb, bg=BG, padx=16, pady=14)
        self.tab_history = tk.Frame(self.nb, bg=BG, padx=16, pady=14)
        self.nb.add(self.tab_dictate, text="Dictate & Settings")
        self.nb.add(self.tab_guide, text="Word & Privacy Guide")
        self.nb.add(self.tab_history, text="Session History (RAM)")

        self._build_dictate_tab(self.tab_dictate)
        self._build_guide_tab(self.tab_guide)
        self._build_history_tab(self.tab_history)

    def _card(self, parent: tk.Widget, pady=(0, 8)) -> tk.Frame:
        outer = tk.Frame(parent, bg=CARD_BORDER)
        outer.pack(fill="x", pady=pady)
        inner = tk.Frame(outer, bg=CARD, padx=14, pady=10)
        inner.pack(fill="x", padx=1, pady=1)
        return inner

    def _build_dictate_tab(self, parent: tk.Frame) -> None:
        sc = self._card(parent)
        top_row = tk.Frame(sc, bg=CARD)
        top_row.pack(fill="x")

        self.status_dot = tk.Canvas(top_row, width=14, height=14, bg=CARD, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(0, 8))
        self._main_dot = self.status_dot.create_oval(2, 2, 12, 12, fill=SLATE_DOT, outline="")

        self.status_var = tk.StringVar(value="Standby (Low RAM)")
        tk.Label(
            top_row,
            textvariable=self.status_var,
            bg=CARD,
            fg=TEXT,
            font=(self.ui_font, 10, "bold"),
        ).pack(side="left")

        btn_grp = tk.Frame(top_row, bg=CARD)
        btn_grp.pack(side="right")

        self.cancel_btn = tk.Button(
            btn_grp,
            text="Cancel",
            command=self.cancel_recording,
            bg=CARD_BORDER,
            fg=TEXT,
            activebackground="#3A4354",
            activeforeground=TEXT,
            font=(self.ui_font, 9),
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        )

        self.record_btn = tk.Button(
            btn_grp,
            text="Start Long Session",
            command=self._on_main_record_btn,
            bg=ACCENT,
            fg="#11141A",
            activebackground=ACCENT_HOVER,
            activeforeground="#11141A",
            font=(self.ui_font, 9, "bold"),
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        )
        self.record_btn.pack(side="right")

        self.main_meter = tk.Canvas(sc, height=6, bg=INPUT_BG, highlightthickness=0)
        self.main_meter.pack(fill="x", pady=(8, 4))
        self._main_bar = self.main_meter.create_rectangle(0, 0, 0, 6, fill=RED, outline="")

        self.hint_var = tk.StringVar(value="")
        tk.Label(
            sc,
            textvariable=self.hint_var,
            bg=CARD,
            fg=MUTED,
            font=(self.ui_font, 8),
        ).pack(anchor="w")

        # Settings card
        cfg_card = self._card(parent)
        grid = tk.Frame(cfg_card, bg=CARD)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=3)
        grid.columnconfigure(2, weight=2)

        tk.Label(grid, text="Speech Engine", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).grid(
            row=0, column=0, sticky="w", pady=3, padx=(0, 12)
        )
        self.engine_labels = {k: v["label"] for k, v in ENGINE_META.items()}
        self._engine_by_label = {v: k for k, v in self.engine_labels.items()}
        self.engine_var = tk.StringVar(value=self.engine_labels[self.cfg.engine])
        eng_box = ttk.Combobox(
            grid,
            textvariable=self.engine_var,
            values=list(self.engine_labels.values()),
            state="readonly",
            font=(self.ui_font, 9),
        )
        eng_box.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
        eng_box.bind("<<ComboboxSelected>>", self._on_engine_change)

        self.engine_detail_var = tk.StringVar(value=ENGINE_META[self.cfg.engine]["detail"])
        tk.Label(
            grid,
            textvariable=self.engine_detail_var,
            bg=CARD,
            fg=MUTED,
            font=(self.ui_font, 8),
            anchor="w",
            justify="left",
            wraplength=560,
        ).grid(row=1, column=1, columnspan=2, sticky="w", pady=(0, 5))

        tk.Label(grid, text="Shortcut", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).grid(
            row=2, column=0, sticky="w", pady=3, padx=(0, 12)
        )
        self._hk_by_label = {v: k for k, v in HOTKEY_PRESETS.items()}
        self.hotkey_var = tk.StringVar(value=HOTKEY_PRESETS[self.cfg.hotkey])
        hk_box = ttk.Combobox(
            grid,
            textvariable=self.hotkey_var,
            values=list(HOTKEY_PRESETS.values()),
            state="readonly",
            font=(self.ui_font, 9),
        )
        hk_box.grid(row=2, column=1, sticky="ew", pady=3, padx=(0, 8))
        hk_box.bind("<<ComboboxSelected>>", self._on_hotkey_setting_change)

        self._mode_labels = {
            "hybrid": "Hybrid (Hold = short, +X / 2× = long)",
            "push_to_talk": "Push-to-Talk (hold to speak)",
            "toggle": "Toggle (press start / stop)",
        }
        self._mode_by_label = {v: k for k, v in self._mode_labels.items()}
        self.mode_var = tk.StringVar(value=self._mode_labels[self.cfg.mode])
        mode_box = ttk.Combobox(
            grid,
            textvariable=self.mode_var,
            values=list(self._mode_labels.values()),
            state="readonly",
            font=(self.ui_font, 9),
        )
        mode_box.grid(row=2, column=2, sticky="ew", pady=3)
        mode_box.bind("<<ComboboxSelected>>", self._on_hotkey_setting_change)

        tk.Label(grid, text="Microphone", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).grid(
            row=3, column=0, sticky="w", pady=3, padx=(0, 12)
        )
        self.mic_var = tk.StringVar(value="System Default")
        self.mic_box = ttk.Combobox(
            grid,
            textvariable=self.mic_var,
            state="readonly",
            font=(self.ui_font, 9),
        )
        self.mic_box.grid(row=3, column=1, sticky="ew", pady=3, padx=(0, 8))
        self.mic_box.bind("<<ComboboxSelected>>", self._on_mic_change)

        tk.Button(
            grid,
            text="Refresh Mics",
            command=self._refresh_mics,
            bg=CARD_BORDER,
            fg=TEXT,
            activebackground="#3A4354",
            activeforeground=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=10,
            pady=4,
            cursor="hand2",
        ).grid(row=3, column=2, sticky="ew", pady=3)

        tk.Label(grid, text="Custom Words", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).grid(
            row=4, column=0, sticky="w", pady=3, padx=(0, 12)
        )
        self.hotwords_var = tk.StringVar(value=", ".join(self.cfg.hotwords))
        hw_entry = tk.Entry(
            grid,
            textvariable=self.hotwords_var,
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=(self.gu_font, 9),
            highlightthickness=1,
            highlightbackground=CARD_BORDER,
            highlightcolor=ACCENT,
        )
        hw_entry.grid(row=4, column=1, sticky="ew", pady=3, padx=(0, 8), ipady=3)

        tk.Button(
            grid,
            text="Apply Words",
            command=self._on_apply_hotwords,
            bg=CARD_BORDER,
            fg=TEXT,
            activebackground="#3A4354",
            activeforeground=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=10,
            pady=4,
            cursor="hand2",
        ).grid(row=4, column=2, sticky="ew", pady=3)

        tk.Label(
            grid,
            text="Optional comma-separated character names / places (boosts SraVaani 1.5 accuracy)",
            bg=CARD,
            fg=MUTED,
            font=(self.ui_font, 8),
        ).grid(row=5, column=1, columnspan=2, sticky="w", pady=(0, 3))

        opts = tk.Frame(cfg_card, bg=CARD)
        opts.pack(fill="x", pady=(4, 0))

        self.auto_paste_var = tk.BooleanVar(value=self.cfg.auto_paste)
        self.append_space_var = tk.BooleanVar(value=self.cfg.append_space)
        self.restore_clip_var = tk.BooleanVar(value=self.cfg.restore_clipboard)
        self.auto_punct_var = tk.BooleanVar(value=self.cfg.auto_punctuate)
        self.live_paste_var = tk.BooleanVar(value=self.cfg.live_paste_long_session)
        self.low_ram_var = tk.BooleanVar(value=self.cfg.low_ram_standby)
        self.show_pill_var = tk.BooleanVar(value=self.cfg.show_pill)
        self.history_var = tk.BooleanVar(value=self.cfg.keep_session_history)

        def _chk(parent_w: tk.Widget, text: str, var: tk.BooleanVar, cmd) -> tk.Checkbutton:
            return tk.Checkbutton(
                parent_w,
                text=text,
                variable=var,
                command=cmd,
                bg=CARD,
                fg=TEXT,
                selectcolor=INPUT_BG,
                activebackground=CARD,
                activeforeground=TEXT,
                font=(self.ui_font, 8),
                highlightthickness=0,
            )

        row1 = tk.Frame(opts, bg=CARD)
        row1.pack(fill="x")
        _chk(row1, "Paste at cursor (Word / apps)", self.auto_paste_var, self._save_toggles).pack(side="left", padx=(0, 14))
        _chk(row1, "Add trailing space", self.append_space_var, self._save_toggles).pack(side="left", padx=(0, 14))
        _chk(row1, "Restore clipboard", self.restore_clip_var, self._save_toggles).pack(side="left")

        row2 = tk.Frame(opts, bg=CARD)
        row2.pack(fill="x", pady=(2, 0))
        _chk(row2, "Auto punctuation (. , ? : -) & English casing", self.auto_punct_var, self._on_punct_toggle).pack(side="left", padx=(0, 14))
        _chk(row2, "Show floating pill", self.show_pill_var, self._on_toggle_pill).pack(side="left")

        row3 = tk.Frame(opts, bg=CARD)
        row3.pack(fill="x", pady=(2, 0))
        _chk(row3, "Low-RAM standby (unload after 2m idle)", self.low_ram_var, self._on_low_ram_toggle).pack(side="left", padx=(0, 14))
        _chk(row3, "Live paste on pause", self.live_paste_var, self._save_toggles).pack(side="left", padx=(0, 14))
        _chk(row3, "History (RAM only)", self.history_var, self._save_toggles).pack(side="left")

        out_outer = tk.Frame(parent, bg=CARD_BORDER)
        out_outer.pack(fill="both", expand=True)
        out_card = tk.Frame(out_outer, bg=CARD, padx=14, pady=10)
        out_card.pack(fill="both", expand=True, padx=1, pady=1)

        out_hdr = tk.Frame(out_card, bg=CARD)
        out_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(
            out_hdr,
            text=f"Test Scratchpad / Last Output  (Font: {self.gu_font})",
            bg=CARD,
            fg=MUTED,
            font=(self.ui_font, 9, "bold"),
        ).pack(side="left")

        tk.Button(
            out_hdr,
            text="Clear",
            command=lambda: self.preview_box.delete("1.0", "end"),
            bg=CARD_BORDER,
            fg=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))
        tk.Button(
            out_hdr,
            text="Copy Text",
            command=self._copy_preview,
            bg=CARD_BORDER,
            fg=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="right", padx=(6, 0))
        tk.Button(
            out_hdr,
            text="Paste Last at Cursor",
            command=self.paste_last_transcript,
            bg=CARD_BORDER,
            fg=MINT,
            relief="flat",
            font=(self.ui_font, 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="right")

        self.preview_box = tk.Text(
            out_card,
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            wrap="word",
            font=(self.gu_font, 12),
            height=9,
            padx=10,
            pady=8,
            highlightthickness=1,
            highlightbackground=CARD_BORDER,
            highlightcolor=ACCENT,
        )
        self.preview_box.pack(fill="both", expand=True)
        self.preview_box.insert(
            "1.0",
            "Hold Left Ctrl + Left Shift = short dictation  |  Left Ctrl + Left Shift + X (or 2× tap) = long session\n",
        )

    def _build_guide_tab(self, parent: tk.Frame) -> None:
        guide = (
            "Your Menu-Bar-Safe Shortcuts (no Alt key — safe in Notepad, Word & Claude!):\n"
            "  • Hold Left Ctrl + Left Shift → Short dictation (release to transcribe & paste at your cursor).\n"
            "  • Left Ctrl + Left Shift + X (or double-tap Left Ctrl + Left Shift) → Long Session\n"
            "    (hands-free lock; keeps listening until you tap Left Ctrl + Left Shift or click Done).\n"
            "  • Esc (or ✕ on the pill) → Cancel without pasting.\n"
            "  • Ctrl+Shift+V / T / N / S / Z / Space / Arrows all work normally (140ms hold debounce\n"
            "    keeps normal shortcuts from flashing the pill or starting the mic!).\n\n"
            "Low-RAM Standby (just like Wispr Flow):\n"
            "  • Closing X hides this window to the tiny floating pill + system tray (0% CPU, mic closed).\n"
            "  • After 2 minutes idle, the speech model automatically unloads from RAM.\n"
            "  • The instant you press the hotkey or click the pill, the mic opens immediately while the\n"
            "    model wakes in the background (Shruti wakes in ~0.3s; SraVaani 1.5 in ~2s).\n"
            "  • To exit completely, click the circle button under the mic pill → Quit (or red 'Quit App' button).\n\n"
            "Microsoft Word Privacy Checklist:\n"
            "  1. Choose a Unicode Gujarati font in Word: Nirmala UI, Shruti, or Noto Sans Gujarati.\n"
            "  2. Do NOT use Word's built-in Dictate button (sends audio to Microsoft's cloud).\n"
            "  3. Turn OFF Word AutoSave / OneDrive and save .docx files to a local non-synced folder.\n"
            "  4. In Word → File → Options → Trust Center → Privacy Options, turn off Connected experiences.\n"
            "  5. In Windows Settings → System → Clipboard, turn OFF 'Sync across devices'.\n"
            "  6. Optional extra lock: block .venv\\Scripts\\pythonw.exe in Windows Firewall (Outbound Rules).\n"
        )
        box = tk.Text(
            parent,
            bg=CARD,
            fg=TEXT,
            relief="flat",
            wrap="word",
            font=(self.ui_font, 9),
            padx=14,
            pady=12,
            height=22,
            highlightthickness=1,
            highlightbackground=CARD_BORDER,
        )
        box.pack(fill="both", expand=True)
        box.insert("1.0", guide)
        box.configure(state="disabled")

        btn_row = tk.Frame(parent, bg=BG, pady=10)
        btn_row.pack(fill="x")
        for label, cmd in (
            ("Open Models Folder", lambda: os.startfile(str(MODELS_DIR)) if MODELS_DIR.exists() else None),
            ("Open BookWrite Folder", lambda: os.startfile(str(BASE_DIR))),
            ("Check Local Models", self._check_models_popup),
        ):
            tk.Button(
                btn_row,
                text=label,
                command=cmd,
                bg=CARD_BORDER,
                fg=TEXT,
                relief="flat",
                font=(self.ui_font, 9),
                padx=12,
                pady=6,
                cursor="hand2",
            ).pack(side="left", padx=(0, 8))

    def _build_history_tab(self, parent: tk.Frame) -> None:
        hdr = tk.Frame(parent, bg=BG)
        hdr.pack(fill="x", pady=(0, 8))
        tk.Label(
            hdr,
            text="Stored in memory (RAM) only — automatically wiped when you close the app.",
            bg=BG,
            fg=MUTED,
            font=(self.ui_font, 9),
        ).pack(side="left")
        tk.Button(
            hdr,
            text="Clear History",
            command=self._clear_history,
            bg=CARD_BORDER,
            fg=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

        self.history_box = tk.Text(
            parent,
            bg=CARD,
            fg=TEXT,
            relief="flat",
            wrap="word",
            font=(self.gu_font, 11),
            padx=12,
            pady=10,
            state="disabled",
            highlightthickness=1,
            highlightbackground=CARD_BORDER,
        )
        self.history_box.pack(fill="both", expand=True)

    # ---------------- Pill Menu ----------------

    def _build_pill_menu_items(self) -> list[dict]:
        self._refresh_mics()
        mic_opts: list[tuple[str, bool, object]] = [
            ("System Default", self.cfg.mic_device is None, lambda: self._select_mic_by_index(None))
        ]
        for idx, name in self._devices:
            mic_opts.append((name, self.cfg.mic_device == idx, lambda i=idx: self._select_mic_by_index(i)))

        eng_opts = [
            (
                ENGINE_META[k]["short"] + ("  (Gujarati + English)" if k == "sravaani" else "  (Fast, Gujlish)"),
                self.cfg.engine == k,
                lambda key=k: self._select_engine_by_key(key),
            )
            for k in ("sravaani", "shruti")
        ]

        return [
            {"type": "action", "icon": "clock", "label": "Hide for 1 hour", "callback": self.hide_for_one_hour},
            {"type": "action", "icon": "gear", "label": "Settings", "callback": self.show_window},
            {"type": "submenu", "icon": "mic", "label": "Microphone", "options": mic_opts},
            {"type": "submenu", "icon": "engine", "label": "Speech engine", "options": eng_opts},
            {"type": "action", "icon": "history", "label": "Transcript history", "callback": self.open_history_tab},
            {
                "type": "action",
                "icon": "paste",
                "label": "Paste last transcript",
                "enabled": bool(self._last_transcript),
                "callback": self.paste_last_transcript,
            },
            {"type": "sep"},
            {"type": "action", "icon": "quit", "label": "Quit", "callback": self.quit_app},
        ]

    # ---------------- Tray & Foreground Tracking ----------------

    def _setup_tray(self) -> None:
        if pystray is None:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("Start / Finish Long Session", lambda _i, _it: self._events.put(("hk_long_toggle",))),
                pystray.MenuItem("Paste Last Transcript", lambda _i, _it: self._events.put(("paste_last",))),
                pystray.MenuItem("Open Settings", lambda _i, _it: self._events.put(("show_main",))),
                pystray.MenuItem("Show Floating Pill", lambda _i, _it: self._events.put(("show_pill",))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit BookWrite Voice", lambda _i, _it: self._events.put(("quit",))),
            )
            self._tray = pystray.Icon("BookWriteVoice", make_tray_image(SLATE_DOT), "BookWrite Voice (Offline)", menu)
            threading.Thread(target=self._tray.run, daemon=True).start()
        except Exception:
            self._tray = None

    def _update_tray_color(self, color_hex: str) -> None:
        if self._tray is not None:
            try:
                self._tray.icon = make_tray_image(color_hex)
            except Exception:
                pass

    def _track_foreground_window(self) -> None:
        if self._quitting:
            return
        hwnd = get_foreground_hwnd()
        if is_valid_external_hwnd(hwnd):
            self._last_external_hwnd = hwnd
        self.root.after(150, self._track_foreground_window)

    # ---------------- Settings Handlers ----------------

    def _refresh_mics(self) -> None:
        self._devices = list_input_devices()
        labels = ["System Default"] + [name for _, name in self._devices]
        self.mic_box.configure(values=labels)
        chosen = "System Default"
        if self.cfg.mic_device is not None:
            for idx, name in self._devices:
                if idx == self.cfg.mic_device:
                    chosen = name
                    break
        self.mic_var.set(chosen)

    def _select_mic_by_index(self, dev_idx: int | None) -> None:
        self.cfg.mic_device = dev_idx
        save_config(self.cfg)
        self._refresh_mics()

    def _on_mic_change(self, _event=None) -> None:
        sel = self.mic_var.get()
        idx_val: int | None = None
        if sel != "System Default":
            for idx, name in self._devices:
                if name == sel:
                    idx_val = idx
                    break
        self.cfg.mic_device = idx_val
        save_config(self.cfg)

    def _select_engine_by_key(self, key: str) -> None:
        if key == self.cfg.engine:
            return
        self.cfg.engine = key
        self.engine_var.set(self.engine_labels[key])
        self.engine_detail_var.set(ENGINE_META[key]["detail"])
        save_config(self.cfg)
        # Drop old engine immediately; wake new one if not in low-RAM standby
        self._unload_engine()
        if self.cfg.low_ram_standby:
            short = ENGINE_META[key]["short"]
            self._set_visual_state("standby", f"Standby (Low RAM) — press hotkey to wake {short}", SLATE_DOT)
        else:
            self._ensure_engine_loading_async()

    def _on_engine_change(self, _event=None) -> None:
        key = self._engine_by_label.get(self.engine_var.get(), "shruti")
        self._select_engine_by_key(key)

    def _on_hotkey_setting_change(self, _event=None) -> None:
        hk = self._hk_by_label.get(self.hotkey_var.get(), "lctrl+lshift")
        mode = self._mode_by_label.get(self.mode_var.get(), "hybrid")
        if hk not in ("lctrl+lshift", "lctrl+lalt") and mode == "hybrid":
            mode = "push_to_talk"
            self.mode_var.set(self._mode_labels[mode])
        self.cfg.hotkey = hk
        self.cfg.mode = mode
        save_config(self.cfg)
        self._hotkeys.configure(self.cfg.hotkey, self.cfg.mode)
        self._update_hint()

    def _on_apply_hotwords(self) -> None:
        raw = self.hotwords_var.get()
        words = [w.strip() for w in raw.replace("\n", ",").split(",") if w.strip()]
        self.cfg.hotwords = words
        save_config(self.cfg)
        self._unload_engine()
        if not self.cfg.low_ram_standby:
            self._ensure_engine_loading_async()
        else:
            short = ENGINE_META[self.cfg.engine]["short"]
            self._set_visual_state("standby", f"Words saved • Standby ({short} wakes on hotkey)", SLATE_DOT)

    def _on_low_ram_toggle(self) -> None:
        self.cfg.low_ram_standby = bool(self.low_ram_var.get())
        save_config(self.cfg)
        if not self.cfg.low_ram_standby and self._engine is None:
            self._ensure_engine_loading_async()

    def _on_punct_toggle(self) -> None:
        self.cfg.auto_punctuate = bool(self.auto_punct_var.get())
        save_config(self.cfg)
        if not self.cfg.auto_punctuate:
            self._unload_punctuator()

    def _save_toggles(self) -> None:
        self.cfg.auto_paste = bool(self.auto_paste_var.get())
        self.cfg.append_space = bool(self.append_space_var.get())
        self.cfg.restore_clipboard = bool(self.restore_clip_var.get())
        self.cfg.auto_punctuate = bool(self.auto_punct_var.get())
        self.cfg.live_paste_long_session = bool(self.live_paste_var.get())
        self.cfg.keep_session_history = bool(self.history_var.get())
        save_config(self.cfg)

    def _on_toggle_pill(self) -> None:
        self.cfg.show_pill = bool(self.show_pill_var.get())
        save_config(self.cfg)
        if self.cfg.show_pill:
            self._snoozed_until = 0.0
            self.pill.show()
        else:
            self.pill.hide()

    def _save_pill_position(self, x: int, y: int) -> None:
        self.cfg.pill_x = x
        self.cfg.pill_y = y
        save_config(self.cfg)

    def _update_hint(self) -> None:
        if self.cfg.mode == "hybrid" and self.cfg.hotkey in ("lctrl+lshift", "lctrl+lalt"):
            pair = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
            self.hint_var.set(
                f"Hold {pair} = short dictation   •   {pair} + X (or 2× tap) = long session   •   Esc = cancel"
            )
        else:
            hk_label = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
            verb = "Hold" if self.cfg.mode == "push_to_talk" else "Press"
            self.hint_var.set(f"{verb} {hk_label} anywhere to dictate Gujarati or English offline.")

    def _check_models_popup(self) -> None:
        avail = get_engine_availability()
        lines = []
        for k, (ok, msg) in avail.items():
            mark = "✓" if ok else "✗"
            lines.append(f"{mark} {ENGINE_META[k]['short']}: {msg}")
        p_ok = is_punct_model_ready()
        lines.append(f"{'✓' if p_ok else '✗'} Auto Punctuation (. , ? : -): {'Ready offline' if p_ok else 'Missing'}")
        mem_state = "Loaded in RAM" if self._engine is not None else "Unloaded (Low-RAM standby)"
        p_mem = "Loaded" if (self._punct is not None and self._punct.is_loaded) else "Unloaded"
        lines.append(f"\nActive speech model: {mem_state} | Punctuator: {p_mem}")
        lines.append(f"Models folder: {MODELS_DIR}")
        lines.append(f"Settings file: {CONFIG_PATH}")
        lines.append("Runtime offline flags:")
        for env in ("HF_HUB_OFFLINE", "CACTUS_TELEMETRY", "NEEDLE_TELEMETRY", "DO_NOT_TRACK"):
            lines.append(f"  {env} = {os.environ.get(env, '(unset)')}")
        messagebox.showinfo("Offline Model & Privacy Check", "\n".join(lines), parent=self.root)

    def _copy_preview(self) -> None:
        txt = self.preview_box.get("1.0", "end-1c")
        if txt:
            set_clipboard_text(txt)

    def _clear_history(self) -> None:
        self._history.clear()
        self.history_box.configure(state="normal")
        self.history_box.delete("1.0", "end")
        self.history_box.configure(state="disabled")

    def _append_history(self, text: str) -> None:
        if not self.cfg.keep_session_history or not text:
            return
        ts = datetime.now().strftime("%H:%M:%S")
        short = ENGINE_META[self.cfg.engine]["short"]
        self._history.append((ts, short, text))
        self.history_box.configure(state="normal")
        self.history_box.insert("end", f"[{ts} · {short}]\n{text}\n\n")
        self.history_box.see("end")
        self.history_box.configure(state="disabled")

    def hide_for_one_hour(self) -> None:
        self._snoozed_until = time.monotonic() + 3600.0
        self.pill.hide()
        self.root.withdraw()
        self._unload_engine()
        short = ENGINE_META[self.cfg.engine]["short"]
        self._set_visual_state("standby", f"Snoozed 1h (Low RAM) • {short}", SLATE_DOT)
        if self._restore_job is not None:
            try:
                self.root.after_cancel(self._restore_job)
            except Exception:
                pass
        self._restore_job = self.root.after(3600 * 1000, self._end_snooze)

    def _end_snooze(self) -> None:
        self._restore_job = None
        self._snoozed_until = 0.0
        if self.cfg.show_pill and not self._quitting:
            self.pill.show()

    def minimize_to_pill(self) -> None:
        """Close Settings window softly into floating pill + tray (Wispr Flow style)."""
        self.root.withdraw()
        self.cfg.show_pill = True
        self.show_pill_var.set(True)
        save_config(self.cfg)
        self.pill.show()

    def open_history_tab(self) -> None:
        self.nb.select(self.tab_history)
        self.show_window()

    def paste_last_transcript(self) -> None:
        if not self._last_transcript:
            return
        text = self._last_transcript + (" " if self.cfg.append_space else "")
        target = self._last_external_hwnd
        restore = self.cfg.restore_clipboard

        def _do() -> None:
            paste_text_into_active_window(text, restore_clipboard=restore, target_hwnd=target)

        threading.Thread(target=_do, daemon=True).start()

    # ---------------- Lazy Load & Low-RAM Unload ----------------

    def _unload_punctuator(self) -> None:
        with self._punct_lock:
            old_p = self._punct
            self._punct = None
        if old_p is not None:
            try:
                old_p.close()
            except Exception:
                pass

    def _maybe_punctuate(self, text: str) -> str:
        if not text or not self.cfg.auto_punctuate or not is_punct_model_ready():
            return text
        try:
            with self._punct_lock:
                if self._punct is None:
                    p = OfflinePunctuator(num_threads=self.cfg.num_threads)
                    p.load()
                    self._punct = p
                p = self._punct
            return p.punctuate(text)
        except Exception:
            return text

    def _unload_engine(self) -> None:
        self._engine_version += 1
        with self._engine_lock:
            old = self._engine
            self._engine = None
            self._engine_loading = False
            self._engine_loaded_event.clear()
        if old is not None:
            try:
                old.close()
            except Exception:
                pass
        self._unload_punctuator()
        gc.collect()

    def _ensure_engine_loading_async(self, silent_if_recording: bool = False) -> None:
        with self._engine_lock:
            if self._engine is not None or self._engine_loading:
                return
            self._engine_loading = True
            self._engine_loaded_event.clear()
            self._engine_version += 1
            version = self._engine_version

        eng_name = self.cfg.engine
        short = ENGINE_META[eng_name]["short"]
        hotwords = list(self.cfg.hotwords)
        threads = self.cfg.num_threads
        hw_score = self.cfg.hotwords_score

        if not silent_if_recording:
            self._set_visual_state("loading", f"Loading {short} offline…", ACCENT)

        def _worker() -> None:
            t0 = time.monotonic()
            try:
                eng = build_engine(eng_name, num_threads=threads, hotwords=hotwords, hotwords_score=hw_score)
                eng.load()
                dt = time.monotonic() - t0
                with self._engine_lock:
                    if version != self._engine_version:
                        eng.close()
                        return
                    self._engine = eng
                    self._engine_loading = False
                    self._engine_loaded_event.set()
                self._events.put(("engine_loaded", version, short, dt))
            except Exception as exc:
                with self._engine_lock:
                    if version == self._engine_version:
                        self._engine_loading = False
                        self._engine_loaded_event.set()
                self._events.put(("engine_error", version, str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _wait_for_engine(self, timeout: float = 20.0):
        with self._engine_lock:
            if self._engine is not None:
                return self._engine
            need_start = not self._engine_loading
        if need_start:
            self._ensure_engine_loading_async(silent_if_recording=True)
        self._engine_loaded_event.wait(timeout=timeout)
        with self._engine_lock:
            return self._engine

    def _check_idle_unload(self) -> None:
        if self._quitting:
            return
        if (
            self.cfg.low_ram_standby
            and self._state == "ready"
            and self._engine is not None
            and (time.monotonic() - self._last_activity) >= self.cfg.idle_unload_seconds
        ):
            self._unload_engine()
            short = ENGINE_META[self.cfg.engine]["short"]
            self._set_visual_state("standby", f"Standby (Low RAM) — press hotkey to wake {short}", SLATE_DOT)
        self.root.after(5000, self._check_idle_unload)

    # ---------------- State & Recording ----------------

    def _set_visual_state(self, state: str, message: str, color: str) -> None:
        self._state = state
        self.status_var.set(message)
        self.status_dot.itemconfigure(self._main_dot, fill=color)
        self._update_tray_color(color)
        if state == "loading":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(ACCENT)
            self.record_btn.configure(text="Waking…", bg=CARD_BORDER, fg=MUTED, state="disabled")
        elif state == "standby":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(SLATE_DOT)
            self.record_btn.configure(text="Start Long Session", bg=ACCENT, fg="#11141A", state="normal")
        elif state == "recording":
            if self._is_long_session:
                self.cancel_btn.pack(side="left", padx=(0, 8))
                self.record_btn.configure(text="Done (Write)", bg="#10B981", fg="#0B1F17", state="normal")
            else:
                self.cancel_btn.pack_forget()
                self.record_btn.configure(text="Release to Write", bg=RED, fg=TEXT, state="normal")
        elif state == "transcribing":
            self.cancel_btn.pack_forget()
            self.pill.set_busy("Writing…")
            self.record_btn.configure(text="Working…", bg=CARD_BORDER, fg=MUTED, state="disabled")
        elif state == "error":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(RED)
            self.record_btn.configure(text="Start Long Session", bg=ACCENT, fg="#11141A", state="normal")
        else:
            self.cancel_btn.pack_forget()
            self.pill.set_idle(MINT)
            self.record_btn.configure(text="Start Long Session", bg=ACCENT, fg="#11141A", state="normal")

    def _ready_or_standby(self, prefix: str = "") -> None:
        short = ENGINE_META[self.cfg.engine]["short"]
        if self._engine is not None:
            msg = f"{prefix}Ready ({short})" if prefix else f"Ready offline ({short})"
            self._set_visual_state("ready", msg, MINT)
        else:
            msg = f"{prefix}Standby (Low RAM) • {short}" if prefix else f"Standby (Low RAM) — press hotkey to wake {short}"
            self._set_visual_state("standby", msg, SLATE_DOT)

    def _on_audio_level(self, level: float) -> None:
        self._level = level

    def _on_main_record_btn(self) -> None:
        if self._state in ("ready", "standby"):
            self.start_long_session()
        elif self._state == "recording":
            self.finish_recording()

    def _ensure_chunk_worker(self, session_id: int) -> None:
        if self._session_queue is not None:
            return
        q: queue.Queue = queue.Queue()
        self._session_queue = q
        self._session_parts = []
        self._session_live_text = ""
        self._session_live_pasted = False
        live_paste = self.cfg.live_paste_long_session
        auto_paste = self.cfg.auto_paste
        append_space = self.cfg.append_space
        restore_clip = self.cfg.restore_clipboard
        target_hwnd = self._session_target_hwnd

        def _worker() -> None:
            t_start_final = 0.0
            while True:
                item = q.get()
                if item is None:
                    break
                kind, payload = item
                if session_id != self._session_id:
                    if kind == "final":
                        break
                    continue

                if kind == "final":
                    t_start_final = time.monotonic()
                audio: np.ndarray = payload
                text = ""
                if audio.size >= int(0.25 * SAMPLE_RATE):
                    try:
                        eng = self._wait_for_engine()
                        if eng is not None:
                            with self._engine_lock:
                                if self._engine is eng:
                                    text = eng.transcribe(audio).strip()
                    except Exception as exc:
                        self._events.put(("transcribe_error", str(exc)))
                        if kind == "final":
                            return
                        continue

                if session_id != self._session_id:
                    if kind == "final":
                        break
                    continue

                if text:
                    if live_paste and auto_paste:
                        text = self._maybe_punctuate(text)
                        self._session_live_pasted = True
                        paste_text_into_active_window(
                            text + (" " if append_space else ""),
                            restore_clipboard=restore_clip,
                            target_hwnd=target_hwnd,
                        )
                        self._events.put(("live_chunk", session_id, text))
                    else:
                        self._session_parts.append(text)

                if kind == "final":
                    if live_paste and auto_paste:
                        dt = time.monotonic() - t_start_final
                        self._events.put(("long_finished_live", session_id, dt))
                    else:
                        full_text = " ".join(self._session_parts).strip()
                        if full_text:
                            full_text = self._maybe_punctuate(full_text)
                        dt = time.monotonic() - t_start_final
                        pasted = False
                        if full_text and auto_paste:
                            pasted = paste_text_into_active_window(
                                full_text + (" " if append_space else ""),
                                restore_clipboard=restore_clip,
                                target_hwnd=target_hwnd,
                            )
                        self._events.put(("transcribed", session_id, full_text, dt, pasted))
                    break

        threading.Thread(target=_worker, daemon=True).start()

    def _begin_recording(self, is_long: bool) -> None:
        if self._state not in ("ready", "standby"):
            return
        self._last_activity = time.monotonic()
        cur_hwnd = get_foreground_hwnd()
        if is_valid_external_hwnd(cur_hwnd):
            self._last_external_hwnd = cur_hwnd
        self._session_id += 1
        self._is_long_session = is_long
        self._session_queue = None
        self._session_parts = []
        self._session_live_text = ""
        self._session_live_pasted = False
        self._session_target_hwnd = self._last_external_hwnd

        # Open mic immediately (0ms delay), then wake model in parallel!
        try:
            self._recorder.start(device=self.cfg.mic_device)
        except Exception as exc:
            self._is_long_session = False
            self._ready_or_standby(prefix=f"Mic error: {exc} • ")
            return

        self._ensure_engine_loading_async(silent_if_recording=True)

        short = ENGINE_META[self.cfg.engine]["short"]
        if is_long:
            self._ensure_chunk_worker(self._session_id)
            self._set_visual_state("recording", f"Long Session… click Done when finished ({short})", RED)
            self.pill.set_recording("0:00", 0.15, is_long=True)
        else:
            self._set_visual_state("recording", f"Listening… release to write ({short})", RED)
            self.pill.set_recording("0:00", 0.15, is_long=False)

    def start_short_session(self) -> None:
        self._begin_recording(is_long=False)

    def start_long_session(self) -> None:
        self._begin_recording(is_long=True)

    def cancel_recording(self) -> None:
        if self._state != "recording":
            return
        self._session_id += 1
        self._is_long_session = False
        q = self._session_queue
        self._session_queue = None
        self._session_parts = []
        if q is not None:
            q.put(None)
        self._recorder.stop()
        self._last_activity = time.monotonic()
        self._ready_or_standby(prefix="Cancelled • ")

    def finish_recording(self) -> None:
        if self._state != "recording":
            return
        self._last_activity = time.monotonic()
        session_id = self._session_id
        is_long = self._is_long_session
        audio = self._recorder.stop()

        if is_long and self._session_queue is not None:
            q = self._session_queue
            self._session_queue = None
            self._is_long_session = False
            self._set_visual_state("transcribing", "Finishing long session…", ACCENT)
            q.put(("final", audio))
            return

        self._is_long_session = False
        if audio.size < int(0.25 * SAMPLE_RATE):
            self._ready_or_standby()
            return

        self._set_visual_state("transcribing", "Transcribing offline…", ACCENT)
        auto_paste = self.cfg.auto_paste
        append_space = self.cfg.append_space
        restore_clip = self.cfg.restore_clipboard
        target_hwnd = self._session_target_hwnd

        def _worker() -> None:
            t0 = time.monotonic()
            try:
                eng = self._wait_for_engine()
                if eng is None:
                    raise RuntimeError("No speech engine available.")
                with self._engine_lock:
                    text = eng.transcribe(audio).strip() if self._engine is eng else ""
                if session_id != self._session_id:
                    return
                if text:
                    text = self._maybe_punctuate(text)
                dt = time.monotonic() - t0
                pasted = False
                if text and auto_paste:
                    to_paste = text + (" " if append_space else "")
                    pasted = paste_text_into_active_window(
                        to_paste,
                        restore_clipboard=restore_clip,
                        target_hwnd=target_hwnd,
                    )
                self._events.put(("transcribed", session_id, text, dt, pasted))
            except Exception as exc:
                self._events.put(("transcribe_error", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _poll_long_chunks(self) -> None:
        if self._quitting:
            return
        if self._state == "recording" and self._is_long_session and self._session_queue is not None:
            chunk = self._recorder.pop_ready_chunk(
                soft_sec=8.0,
                hard_sec=18.0,
                pause_sec=0.65,
                live_mode=self.cfg.live_paste_long_session,
            )
            if chunk is not None:
                self._session_queue.put(("chunk", chunk))
        self.root.after(250, self._poll_long_chunks)

    def _tick_timer(self) -> None:
        if self._quitting:
            return
        if self._state == "recording":
            sec = int(self._recorder.elapsed_seconds)
            mm, ss = divmod(sec, 60)
            self.pill.set_recording(f"{mm}:{ss:02d}", self._level, is_long=self._is_long_session)
            w = max(1, self.main_meter.winfo_width())
            self.main_meter.coords(self._main_bar, 0, 0, int(round(self._level * w)), 6)
        elif self._state == "transcribing":
            self.pill.set_busy("Writing…")
            self.main_meter.coords(self._main_bar, 0, 0, 0, 6)
        else:
            self.main_meter.coords(self._main_bar, 0, 0, 0, 6)
        self.root.after(70, self._tick_timer)

    def _poll_events(self) -> None:
        if self._quitting:
            return
        try:
            while True:
                ev = self._events.get_nowait()
                kind = ev[0]
                if kind == "engine_loaded":
                    _, version, short, dt = ev
                    if version != self._engine_version:
                        continue
                    # Do not interrupt recording/transcribing status visually
                    if self._state in ("loading", "standby"):
                        self._set_visual_state("ready", f"Ready offline ({short}, woke in {dt:.1f}s)", MINT)
                elif kind == "engine_error":
                    _, version, msg = ev
                    if version != self._engine_version:
                        continue
                    self._set_visual_state("error", f"Model error: {msg}", RED)
                    messagebox.showerror("BookWrite Voice — Engine Error", msg, parent=self.root)
                elif kind == "hk_short_start":
                    if self._state in ("ready", "standby"):
                        self.start_short_session()
                elif kind == "hk_short_stop":
                    if self._state == "recording" and not self._is_long_session:
                        self.finish_recording()
                elif kind == "hk_long_start":
                    if self._state in ("ready", "standby"):
                        self.start_long_session()
                    elif self._state == "recording" and not self._is_long_session:
                        self._is_long_session = True
                        self._ensure_chunk_worker(self._session_id)
                        short = ENGINE_META[self.cfg.engine]["short"]
                        sec = int(self._recorder.elapsed_seconds)
                        mm, ss = divmod(sec, 60)
                        self._set_visual_state("recording", f"Long Session… click Done when finished ({short})", RED)
                        self.pill.set_recording(f"{mm}:{ss:02d}", self._level, is_long=True)
                elif kind == "hk_long_toggle":
                    if self._state in ("ready", "standby"):
                        self.start_long_session()
                    elif self._state == "recording":
                        self.finish_recording()
                elif kind == "hk_cancel":
                    if self._state == "recording":
                        self.cancel_recording()
                elif kind == "finish_recording":
                    if self._state == "recording":
                        self.finish_recording()
                elif kind == "paste_last":
                    self.paste_last_transcript()
                elif kind == "live_chunk":
                    _, sid, chunk_text = ev
                    if sid == self._session_id and chunk_text:
                        self._session_live_text = (self._session_live_text + " " + chunk_text).strip()
                        self._last_transcript = self._session_live_text
                        self.preview_box.insert("end", chunk_text + " ")
                        self.preview_box.see("end")
                        self._append_history(chunk_text)
                elif kind == "long_finished_live":
                    _, sid, dt = ev
                    if sid != self._session_id:
                        continue
                    self._last_activity = time.monotonic()
                    self.preview_box.insert("end", "\n")
                    self._ready_or_standby(prefix=f"Long session done ({dt:.1f}s) • ")
                    self.pill.set_inserted("Done ✓")
                    self.root.after(1400, self._restore_idle_pill)
                elif kind == "transcribed":
                    _, sid, text, dt, pasted = ev
                    if sid != self._session_id:
                        continue
                    self._last_activity = time.monotonic()
                    if text:
                        self._last_transcript = text
                        self.preview_box.insert("end", text + "\n")
                        self.preview_box.see("end")
                        self._append_history(text)
                        badge = "Inserted ✓" if pasted else f"Done ({dt:.1f}s)"
                        self._ready_or_standby(prefix=f"{badge} ({dt:.1f}s) • ")
                        self.pill.set_inserted(badge)
                        self.root.after(1400, self._restore_idle_pill)
                    else:
                        self._ready_or_standby(prefix="No speech heard • ")
                elif kind == "transcribe_error":
                    _, msg = ev
                    self._ready_or_standby(prefix=f"Error: {msg} • ")
                elif kind == "show_main":
                    self.show_window()
                elif kind == "show_pill":
                    self._end_snooze()
                    self.cfg.show_pill = True
                    self.show_pill_var.set(True)
                    save_config(self.cfg)
                    self.pill.show()
                elif kind == "quit":
                    self.quit_app()
                    return
        except queue.Empty:
            pass
        self.root.after(40, self._poll_events)

    def _restore_idle_pill(self) -> None:
        if self._state == "ready":
            self.pill.set_idle(MINT)
        elif self._state == "standby":
            self.pill.set_idle(SLATE_DOT)

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        try:
            self.root.focus_force()
        except Exception:
            pass

    def quit_app(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self._session_id += 1
        q = self._session_queue
        self._session_queue = None
        if q is not None:
            q.put(None)
        if self._restore_job is not None:
            try:
                self.root.after_cancel(self._restore_job)
            except Exception:
                pass
        try:
            self._hotkeys.stop()
        except Exception:
            pass
        try:
            self._recorder.stop()
        except Exception:
            pass
        try:
            self.pill.close()
        except Exception:
            pass
        self._unload_engine()
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        self._history.clear()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self.root.mainloop()
