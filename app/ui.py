from __future__ import annotations

import gc
import math
import os
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import numpy as np
from PIL import Image, ImageDraw, ImageTk

from .audio import (
    SAMPLE_RATE,
    AudioRecorder,
    list_input_devices,
    resolve_effective_mic,
)
from .config import (
    APP_ICON_PATH,
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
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

# Warm off-white Wispr-Flow-inspired palette
BG = "#FAF9F6"
SIDEBAR_BG = "#F3F1EC"
CARD = "#FFFFFF"
CARD_ALT = "#F8F7F4"
BORDER = "#E6E3DC"
BORDER_STRONG = "#D4D0C7"
TEXT = "#18181B"
MUTED = "#71717A"
SUBTLE = "#A1A1AA"
MINT = "#10B981"
MINT_SOFT = "#ECFDF5"
MINT_DARK = "#059669"
AMBER = "#F59E0B"
AMBER_SOFT = "#FFFBEB"
RED = "#EF4444"
RED_SOFT = "#FEF2F2"
SLATE_DOT = "#94A3B8"
KEYCAP_BG = "#F4F4F5"
KEYCAP_BORDER = "#D4D4D8"

# Plain English + Gujarati help text for the 5 Settings toggles (shown on '?' click)
PREFERENCE_INFO: list[dict[str, str]] = [
    {
        "key": "auto_punctuate",
        "title": "Auto punctuation & English casing",
        "short": "Adds . , ? : - and capitalizes English 'I' & sentences.",
        "en": (
            "Automatically adds full stops (.), commas (,), question marks (?), colons (:), "
            "and hyphens (-) after you speak with Shruti or SraVaani 1.5. It also capitalizes "
            "English 'I', \"I'm\", and sentence starts while leaving Gujarati script unchanged.\n\n"
            "TinyASR already includes built-in punctuation and paragraph breaks, so it skips "
            "loading this extra model to save ~340 MB RAM.\n\n"
            "Turn OFF only if you prefer raw text without automatic symbols."
        ),
        "gu": (
            "Shruti અથવા SraVaani 1.5 સાથે તમે બોલો તે પછી આપોઆપ પૂર્ણવિરામ (.), અલ્પવિરામ (,), "
            "પ્રશ્નાર્થચિહ્ન (?), કોલન (:) અને ડેશ (-) મૂકે છે. English માં 'I', \"I'm\" અને વાક્યની "
            "શરૂઆતનો અક્ષર Capital કરે છે; ગુજરાતી લખાણ બિલકુલ બદલાતું નથી.\n\n"
            "TinyASR માં પોતાનું built-in punctuation અને paragraph formatting આવે છે, એટલે તે "
            "~340 MB RAM બચાવવા આ અલગ model load કરતું નથી.\n\n"
            "જો તમારે વગર symbols વાળું સાદું લખાણ જોઈતું હોય તો જ OFF કરો."
        ),
    },
    {
        "key": "show_pill",
        "title": "Show floating mic pill",
        "short": "Keeps the small mic button docked on Left, Right, or Bottom edge.",
        "en": (
            "Shows the sleek floating mic capsule on the side or bottom of your screen. "
            "Drag it to snap cleanly to the Left edge, Right edge, or Bottom center. "
            "Clicking it starts a Long Session without stealing focus from Microsoft Word.\n\n"
            "Even if hidden, your keyboard shortcuts still work everywhere."
        ),
        "gu": (
            "Screen ની Left, Right અથવા Bottom બાજુએ નાનું mic બટન દેખાડે છે. "
            "તેને drag કરીને Left, Right અથવા Bottom માંથી કોઈપણ 1 જગ્યાએ set કરી શકાય છે. "
            "તેના પર click કરવાથી Microsoft Word માંથી cursor હટ્યા વગર Long Session શરૂ થાય છે.\n\n"
            "આ OFF હોય તો પણ keyboard shortcut બધી apps માં કામ કરશે."
        ),
    },
    {
        "key": "keep_session_history",
        "title": "Session history (RAM only)",
        "short": "Shows Today's Dictations on Home — wiped automatically on quit.",
        "en": (
            "Keeps today's dictated sentences visible on the Home screen so you can quickly "
            "Copy or Re-paste anything if you forgot where your cursor was.\n\n"
            "For privacy, history lives ONLY in memory (RAM) — it is NEVER saved to any file "
            "and is wiped completely when you quit DFlow."
        ),
        "gu": (
            "આજના બોલેલા બધા વાક્યો Home screen પર બતાવે છે, જેથી ભૂલથી ખોટી જગ્યાએ paste થાય "
            "તો તરત Copy અથવા Paste કરી શકો.\n\n"
            "સંપૂર્ણ Privacy માટે આ history ફક્ત RAM (memory) માં જ રહે છે — કોઈ file માં save "
            "થતી નથી અને DFlow Quit કરતા જ આપોઆપ ભૂંસાઈ જાય છે."
        ),
    },
    {
        "key": "low_ram_standby",
        "title": "Low-RAM standby",
        "short": "Frees memory after 10 min idle; wakes automatically when you speak.",
        "en": (
            "When you stop dictating for 10 minutes, DFlow unloads the AI models from RAM "
            "so your laptop stays cool and fast. The instant you press your shortcut, the mic "
            "starts recording immediately while the models wake in the background.\n\n"
            "Turn OFF if you have 16+ GB RAM and want zero wait on the first sentence."
        ),
        "gu": (
            "10 મિનિટ સુધી dictation ન કરો તો DFlow AI models ને RAM માંથી બંધ કરી દે છે, "
            "જેથી laptop ઝડપી અને ઠંડું રહે. Shortcut દબાવતાં જ mic તરત ચાલુ થાય છે અને "
            "બોલતા સમયે જ models પાછળથી wake થઈ જાય છે.\n\n"
            "જો laptop માં 16 GB કે વધુ RAM હોય અને પહેલું વાક્ય પણ તરત જ જોઈતું હોય તો OFF કરી શકો."
        ),
    },
    {
        "key": "live_paste_long_session",
        "title": "Live paste on pause (Long Session)",
        "short": "Off = paste full paragraph on Done. On = paste after each pause.",
        "en": (
            "Controls how Long Session writes into Word:\n"
            "• OFF (Recommended): Waits until you click Done, then punctuates the whole "
            "paragraph together and pastes cleanly in one step.\n"
            "• ON: Pastes each sentence as soon as you pause for ~1 second — stay inside Word "
            "while speaking so text doesn't go into another window."
        ),
        "gu": (
            "Long Session દરમિયાન Word માં text કેવી રીતે લખાય તે નક્કી કરે છે:\n"
            "• OFF (ભલામણ): તમે Done click કરો ત્યારે આખા paragraph માં યોગ્ય punctuation મૂકીને "
            "એકસાથે clean paste કરે છે.\n"
            "• ON: દરેક ~1 second ના pause પછી તરત paste કરે છે — બોલતા સમયે Word માં જ cursor રાખવું."
        ),
    },
]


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
    """D-Wave monogram tray icon where the right-hand wave bars reflect live status color."""
    s = 128
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4, 4, s - 4, s - 4), radius=30, fill="#3F3F46")
    d.rounded_rectangle((7, 7, s - 7, s - 7), radius=27, fill="#18181B")
    cy = s // 2
    bw = 11
    gap = 17
    start_x = 30
    specs = [
        (0, 70, "#FFFFFF"),
        (1, 64, "#FFFFFF"),
        (2, 56, color_hex),
        (3, 42, color_hex),
        (4, 24, color_hex),
    ]
    for i, h, col in specs:
        cx = start_x + i * gap
        d.rounded_rectangle((cx - bw // 2, cy - h // 2, cx + bw // 2, cy + h // 2), radius=bw // 2, fill=col)
    return img.resize((64, 64), Image.LANCZOS)


def make_brand_badge(size: int = 34, bg_hex: str = SIDEBAR_BG, scale: int = 6) -> ImageTk.PhotoImage:
    """D-Wave monogram sidebar logo matching assets/icon.ico."""
    s = size * scale
    img = Image.new("RGBA", (s, s), bg_hex)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.24), fill="#3F3F46")
    b = max(2, int(s * 0.02))
    d.rounded_rectangle((b, b, s - 1 - b, s - 1 - b), radius=int(s * 0.22), fill="#18181B")
    cy = s // 2
    bw = int(s * 0.095)
    gap = int(s * 0.145)
    start_x = int(s * 0.215)
    specs = [
        (0, int(s * 0.58), "#FFFFFF"),
        (1, int(s * 0.53), "#FFFFFF"),
        (2, int(s * 0.46), "#34D399"),
        (3, int(s * 0.34), "#10B981"),
        (4, int(s * 0.19), "#10B981"),
    ]
    for i, h, col in specs:
        cx = start_x + i * gap
        d.rounded_rectangle((cx - bw // 2, cy - h // 2, cx + bw // 2, cy + h // 2), radius=bw // 2, fill=col)
    return ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS).convert("RGB"))


def make_toggle_image(is_on: bool, bg_hex: str = CARD, scale: int = 4) -> ImageTk.PhotoImage:
    W, H = 44, 24
    img = Image.new("RGBA", (W * scale, H * scale), bg_hex)
    d = ImageDraw.Draw(img)
    track = MINT if is_on else "#D4D4D8"
    d.rounded_rectangle((0, 0, W * scale - 1, H * scale - 1), radius=12 * scale, fill=track)
    r = 9 * scale
    cx = (W - 12) * scale if is_on else 12 * scale
    cy = 12 * scale
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#FFFFFF")
    return ImageTk.PhotoImage(img.resize((W, H), Image.LANCZOS).convert("RGB"))


def make_help_circle_image(bg_hex: str = CARD, hovered: bool = False, scale: int = 4) -> ImageTk.PhotoImage:
    size = 20
    s = size * scale
    img = Image.new("RGBA", (s, s), bg_hex)
    d = ImageDraw.Draw(img)
    bd = TEXT if hovered else "#A1A1AA"
    fill = "#F4F4F5" if hovered else bg_hex
    d.ellipse((1 * scale, 1 * scale, (size - 1) * scale, (size - 1) * scale), fill=fill, outline=bd, width=int(1.4 * scale))
    small = img.resize((size, size), Image.LANCZOS).convert("RGB")
    return ImageTk.PhotoImage(small)


def make_ui_icon(kind: str, color: str, bg_hex: str, size: int = 16, scale: int = 4) -> ImageTk.PhotoImage:
    s = size * scale
    img = Image.new("RGBA", (s, s), bg_hex)
    d = ImageDraw.Draw(img)
    w = max(1, int(1.55 * scale))

    if kind == "home":
        d.polygon([(8 * scale, 2 * scale), (2 * scale, 7 * scale), (14 * scale, 7 * scale)], outline=color, width=w)
        d.rectangle((3.5 * scale, 7 * scale, 12.5 * scale, 14 * scale), outline=color, width=w)
        d.rectangle((6.8 * scale, 10 * scale, 9.2 * scale, 14 * scale), fill=color)
    elif kind == "gear":
        cx, cy = 8 * scale, 8 * scale
        for i in range(8):
            ang = i * math.pi / 4
            d.line(
                (cx + math.cos(ang) * 4.2 * scale, cy + math.sin(ang) * 4.2 * scale,
                 cx + math.cos(ang) * 6.5 * scale, cy + math.sin(ang) * 6.5 * scale),
                fill=color, width=int(2.1 * scale),
            )
        d.ellipse((3.8 * scale, 3.8 * scale, 12.2 * scale, 12.2 * scale), fill=bg_hex, outline=color, width=w)
        d.ellipse((6.2 * scale, 6.2 * scale, 9.8 * scale, 9.8 * scale), outline=color, width=w)
    elif kind == "shield":
        d.polygon(
            [(8 * scale, 2 * scale), (13.2 * scale, 4.2 * scale), (12.4 * scale, 9.8 * scale),
             (8 * scale, 14 * scale), (3.6 * scale, 9.8 * scale), (2.8 * scale, 4.2 * scale)],
            outline=color, width=w,
        )
        d.line((5.6 * scale, 8.2 * scale, 7.3 * scale, 10 * scale, 10.6 * scale, 6.4 * scale), fill=color, width=w)
    elif kind == "copy":
        d.rounded_rectangle((5.5 * scale, 5 * scale, 13.5 * scale, 14 * scale), radius=1.5 * scale, outline=color, width=w)
        d.line((10.5 * scale, 5 * scale, 10.5 * scale, 2.5 * scale, 2.5 * scale, 2.5 * scale, 2.5 * scale, 10.5 * scale, 5.5 * scale, 10.5 * scale), fill=color, width=w)
    elif kind == "paste":
        d.rounded_rectangle((2.5 * scale, 3 * scale, 11.5 * scale, 14 * scale), radius=1.5 * scale, outline=color, width=w)
        d.rounded_rectangle((5 * scale, 1.5 * scale, 9 * scale, 4 * scale), radius=1 * scale, fill=bg_hex, outline=color, width=w)
        d.line((7.5 * scale, 9 * scale, 14.5 * scale, 9 * scale), fill=color, width=w)
        d.line((12 * scale, 6.6 * scale, 14.5 * scale, 9 * scale, 12 * scale, 11.4 * scale), fill=color, width=w)
    elif kind == "pill":
        d.rounded_rectangle((5 * scale, 2 * scale, 11 * scale, 14 * scale), radius=3 * scale, outline=color, width=w)
        d.ellipse((6.8 * scale, 4.2 * scale, 9.2 * scale, 6.6 * scale), fill=color)
    elif kind == "quit":
        d.arc((3 * scale, 3.5 * scale, 13 * scale, 13.5 * scale), start=-50, end=230, fill=color, width=w)
        d.line((8 * scale, 1.8 * scale, 8 * scale, 7.6 * scale), fill=color, width=w)

    return ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS).convert("RGB"))


class DFlowApp:
    def __init__(self) -> None:
        self.cfg: AppConfig = load_config()
        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} — {APP_TAGLINE}")
        self.root.configure(bg=BG)
        self.root.geometry("980x680")
        self.root.minsize(880, 580)
        if APP_ICON_PATH is not None:
            try:
                self.root.iconbitmap(str(APP_ICON_PATH))
            except Exception:
                pass
        # Closing X softly hides to the floating mic pill (Wispr Flow style)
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
        self._punct_loading = False
        self._punct_loaded_event = threading.Event()
        self._punct_version = 0
        self._last_activity = time.monotonic()

        self._history: list[tuple[str, str, str]] = []  # (time, engine_short, text) RAM-only
        self._words_today = 0
        self._last_transcript = ""
        self._level = 0.0
        self._tray = None
        self._quitting = False
        self._devices: list[tuple[int, str]] = []
        self._active_mic_label = "Auto-detect"
        self._last_external_hwnd = 0
        self._snoozed_until = 0.0
        self._restore_job: str | None = None
        self._current_page = "home"

        # Cache PhotoImages so Tkinter never garbage-collects them
        self._icons: dict[str, ImageTk.PhotoImage] = {}
        self._toggle_imgs: dict[bool, ImageTk.PhotoImage] = {}
        self._help_imgs: dict[bool, ImageTk.PhotoImage] = {}
        self._brand_img = make_brand_badge(34, bg_hex=SIDEBAR_BG)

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
        self._build_shell()
        self._refresh_mics()
        self._show_page("home")

        self.pill = WisprPill(
            self.root,
            self.ui_font,
            on_start_long=self.start_long_session,
            on_done_recording=self.finish_recording,
            on_cancel_recording=self.cancel_recording,
            on_build_menu_items=self._build_pill_menu_items,
            on_dock_changed=self._on_pill_dock_changed,
            get_tooltip_lines=self._get_tooltip_lines,
            initial_dock=self.cfg.pill_dock,
        )
        if not self.cfg.show_pill:
            self.pill.hide()

        self._setup_tray()
        self._hotkeys.configure(self.cfg.hotkey, self.cfg.mode)
        self._hotkeys.start()

        if self.cfg.low_ram_standby:
            self._set_visual_state("standby", "Standby · Low RAM", SLATE_DOT)
        else:
            self._ensure_engine_loading_async()
            if self._engine_needs_punct():
                self._ensure_punct_loading_async()

        self.root.after(40, self._poll_events)
        self.root.after(70, self._tick_timer)
        self.root.after(150, self._track_foreground_window)
        self.root.after(250, self._poll_long_chunks)
        self.root.after(5000, self._check_idle_unload)

    # ---------------- Icon helpers ----------------

    def _icon(self, kind: str, color: str, bg: str) -> ImageTk.PhotoImage:
        key = f"{kind}:{color}:{bg}"
        if key not in self._icons:
            self._icons[key] = make_ui_icon(kind, color, bg)
        return self._icons[key]

    def _toggle_img(self, is_on: bool) -> ImageTk.PhotoImage:
        if is_on not in self._toggle_imgs:
            self._toggle_imgs[is_on] = make_toggle_image(is_on, bg_hex=CARD)
        return self._toggle_imgs[is_on]

    def _help_img(self, hovered: bool) -> ImageTk.PhotoImage:
        if hovered not in self._help_imgs:
            self._help_imgs[hovered] = make_help_circle_image(bg_hex=CARD, hovered=hovered)
        return self._help_imgs[hovered]

    # ---------------- Hotkey tooltip ----------------

    def _enqueue_hotkey(self, kind: str) -> None:
        if kind != "cancel" and self._snoozed_until > time.monotonic():
            return
        self._events.put((f"hk_{kind}",))

    def _get_tooltip_lines(self) -> list[tuple[str, str]]:
        if self.cfg.mode == "hybrid" and self.cfg.hotkey == "lctrl+lshift":
            return [
                ("Hold", "L-Ctrl + L-Shift"),
                ("Long session:", "2× tap"),
            ]
        hk = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
        return [("Hold", hk)]

    # ---------------- Styles & Layout Shell ----------------

    def _setup_styles(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "DFlow.TCombobox",
            fieldbackground=CARD_ALT,
            background=CARD,
            foreground=TEXT,
            arrowcolor=MUTED,
            bordercolor=BORDER_STRONG,
            lightcolor=BORDER_STRONG,
            darkcolor=BORDER_STRONG,
            padding=6,
        )
        style.map(
            "DFlow.TCombobox",
            fieldbackground=[("readonly", CARD_ALT)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", CARD_ALT)],
            selectforeground=[("readonly", TEXT)],
        )
        style.configure(
            "Vertical.TScrollbar",
            troughcolor=BG,
            background="#D4D0C7",
            borderwidth=0,
            arrowsize=12,
        )

    def _build_shell(self) -> None:
        wrapper = tk.Frame(self.root, bg=BG)
        wrapper.pack(fill="both", expand=True)

        # Left sidebar
        sb = tk.Frame(wrapper, bg=SIDEBAR_BG, width=204)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)
        tk.Frame(wrapper, bg=BORDER, width=1).pack(side="left", fill="y")

        # Brand header
        brand = tk.Frame(sb, bg=SIDEBAR_BG, padx=16, pady=18)
        brand.pack(fill="x")
        tk.Label(brand, image=self._brand_img, bg=SIDEBAR_BG).pack(side="left", padx=(0, 10))
        btext = tk.Frame(brand, bg=SIDEBAR_BG)
        btext.pack(side="left")
        tk.Label(btext, text=APP_NAME, bg=SIDEBAR_BG, fg=TEXT, font=(self.ui_font, 14, "bold")).pack(anchor="w")
        tk.Label(btext, text="● Offline only", bg=SIDEBAR_BG, fg=MINT_DARK, font=(self.ui_font, 8, "bold")).pack(anchor="w")

        # Primary navigation (3 clean items)
        nav_wrap = tk.Frame(sb, bg=SIDEBAR_BG, padx=10, pady=6)
        nav_wrap.pack(fill="x")

        self._nav_buttons: dict[str, tuple[tk.Frame, tk.Label, tk.Label, str]] = {}
        nav_defs = [
            ("home", "home", "Home"),
            ("settings", "gear", "Settings"),
            ("guide", "shield", "Guide & Privacy"),
        ]
        for key, icon_kind, label in nav_defs:
            row = tk.Frame(nav_wrap, bg=SIDEBAR_BG, padx=12, pady=10, cursor="hand2")
            row.pack(fill="x", pady=2)
            ic_lbl = tk.Label(row, bg=SIDEBAR_BG)
            ic_lbl.pack(side="left", padx=(0, 10))
            txt_lbl = tk.Label(row, text=label, bg=SIDEBAR_BG, fg=TEXT, font=(self.ui_font, 10))
            txt_lbl.pack(side="left")
            for w in (row, ic_lbl, txt_lbl):
                w.bind("<Button-1>", lambda _e, k=key: self._show_page(k))
            self._nav_buttons[key] = (row, ic_lbl, txt_lbl, icon_kind)

        # Bottom sidebar actions
        bottom = tk.Frame(sb, bg=SIDEBAR_BG, padx=10, pady=12)
        bottom.pack(side="bottom", fill="x")
        tk.Frame(bottom, bg=BORDER, height=1).pack(fill="x", padx=6, pady=(0, 8))

        def _sb_action(icon_kind: str, label: str, fg: str, cmd) -> None:
            r = tk.Frame(bottom, bg=SIDEBAR_BG, padx=10, pady=7, cursor="hand2")
            r.pack(fill="x", pady=1)
            il = tk.Label(r, image=self._icon(icon_kind, fg, SIDEBAR_BG), bg=SIDEBAR_BG)
            il.pack(side="left", padx=(0, 9))
            tl = tk.Label(r, text=label, bg=SIDEBAR_BG, fg=fg, font=(self.ui_font, 9))
            tl.pack(side="left")
            for w in (r, il, tl):
                w.bind("<Button-1>", lambda _e: cmd())

        _sb_action("pill", "Minimize to Pill", MUTED, self.minimize_to_pill)
        _sb_action("quit", f"Quit {APP_NAME}", "#DC2626", self.quit_app)
        tk.Label(
            bottom,
            text=f"v{APP_VERSION} · Zero cloud",
            bg=SIDEBAR_BG,
            fg=SUBTLE,
            font=(self.ui_font, 8),
            anchor="w",
            padx=10,
        ).pack(fill="x", pady=(6, 0))

        # Main content area
        self._content = tk.Frame(wrapper, bg=BG)
        self._content.pack(side="left", fill="both", expand=True)

        self._pages: dict[str, tk.Frame] = {
            "home": tk.Frame(self._content, bg=BG),
            "settings": tk.Frame(self._content, bg=BG),
            "guide": tk.Frame(self._content, bg=BG),
        }
        self._build_home_page(self._pages["home"])
        self._build_settings_page(self._pages["settings"])
        self._build_guide_page(self._pages["guide"])

    def _show_page(self, key: str) -> None:
        self._current_page = key
        for k, frame in self._pages.items():
            frame.pack_forget()
        self._pages[key].pack(fill="both", expand=True)

        for k, (row, ic_lbl, txt_lbl, icon_kind) in self._nav_buttons.items():
            active = k == key
            bg = CARD if active else SIDEBAR_BG
            fg = TEXT if active else MUTED
            bd = BORDER if active else SIDEBAR_BG
            row.configure(bg=bg, highlightthickness=1, highlightbackground=bd, highlightcolor=bd)
            ic_lbl.configure(image=self._icon(icon_kind, MINT_DARK if active else MUTED, bg), bg=bg)
            txt_lbl.configure(bg=bg, fg=fg, font=(self.ui_font, 10, "bold" if active else "normal"))

        if key == "home":
            self._render_history_list()
            self._update_summary_card()

    def _card(self, parent: tk.Widget, padx: int = 16, pady: int = 14, fill: str = "x", expand: bool = False, outer_pady=(0, 12)) -> tk.Frame:
        outer = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)
        outer.pack(fill=fill, expand=expand, pady=outer_pady)
        inner = tk.Frame(outer, bg=CARD, padx=padx, pady=pady)
        inner.pack(fill=fill, expand=expand)
        return inner

    def _keycap(self, parent: tk.Widget, text: str) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=KEYCAP_BG,
            fg=TEXT,
            font=(self.ui_font, 8, "bold"),
            padx=7,
            pady=2,
            highlightthickness=1,
            highlightbackground=KEYCAP_BORDER,
        )

    # ---------------- Page 1: Home (Wispr-Flow-style Clean Feed) ----------------

    def _build_home_page(self, parent: tk.Frame) -> None:
        pad = tk.Frame(parent, bg=BG, padx=26, pady=22)
        pad.pack(fill="both", expand=True)

        # Header
        hdr = tk.Frame(pad, bg=BG)
        hdr.pack(fill="x", pady=(0, 14))
        left_h = tk.Frame(hdr, bg=BG)
        left_h.pack(side="left")
        tk.Label(left_h, text=APP_NAME, bg=BG, fg=TEXT, font=(self.ui_font, 20, "bold")).pack(anchor="w")
        tk.Label(left_h, text=APP_TAGLINE, bg=BG, fg=MUTED, font=(self.ui_font, 9)).pack(anchor="w")

        right_h = tk.Frame(hdr, bg=BG)
        right_h.pack(side="right", anchor="center")

        self.status_pill = tk.Frame(right_h, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=10, pady=5)
        self.status_pill.pack(side="left", padx=(0, 10))
        self.status_dot = tk.Canvas(self.status_pill, width=10, height=10, bg=CARD, highlightthickness=0)
        self.status_dot.pack(side="left", padx=(0, 6))
        self._main_dot = self.status_dot.create_oval(1, 1, 9, 9, fill=SLATE_DOT, outline="")
        self.status_var = tk.StringVar(value="Standby · Low RAM")
        tk.Label(self.status_pill, textvariable=self.status_var, bg=CARD, fg=MUTED, font=(self.ui_font, 8, "bold")).pack(side="left")

        self.cancel_btn = tk.Button(
            right_h,
            text="Cancel",
            command=self.cancel_recording,
            bg=CARD,
            fg=TEXT,
            activebackground=KEYCAP_BG,
            relief="flat",
            font=(self.ui_font, 9),
            padx=12,
            pady=6,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=BORDER_STRONG,
        )
        self.record_btn = tk.Button(
            right_h,
            text="Start Long Session",
            command=self._on_main_record_btn,
            bg=TEXT,
            fg="#FFFFFF",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            relief="flat",
            font=(self.ui_font, 9, "bold"),
            padx=15,
            pady=7,
            cursor="hand2",
        )
        self.record_btn.pack(side="right")

        # Slim visual shortcut strip (plain words, no dropdowns)
        self._shortcut_strip = self._card(pad, padx=14, pady=9, outer_pady=(0, 14))
        self._render_shortcut_strip()

        # Subtle live meter bar (shows activity only when recording)
        self.main_meter = tk.Canvas(pad, height=3, bg=BG, highlightthickness=0)
        self.main_meter.pack(fill="x", pady=(0, 8))
        self._main_bar = self.main_meter.create_rectangle(0, 0, 0, 3, fill=MINT, outline="")

        # Two-column body: History feed (left) + Summary card (right)
        body = tk.Frame(pad, bg=BG)
        body.pack(fill="both", expand=True)

        left_col = tk.Frame(body, bg=BG)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 18))

        # Feed header + search
        fh = tk.Frame(left_col, bg=BG)
        fh.pack(fill="x", pady=(0, 8))
        tk.Label(fh, text="TODAY'S DICTATIONS", bg=BG, fg=MUTED, font=(self.ui_font, 8, "bold")).pack(side="left")
        tk.Label(fh, text="  ·  RAM only", bg=BG, fg=SUBTLE, font=(self.ui_font, 8)).pack(side="left")

        self.clear_hist_btn = tk.Button(
            fh,
            text="Clear",
            command=self._clear_history,
            bg=BG,
            fg=MUTED,
            activebackground=KEYCAP_BG,
            activeforeground=TEXT,
            relief="flat",
            font=(self.ui_font, 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        self.clear_hist_btn.pack(side="right")

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_history_list())
        search_box = tk.Frame(fh, bg=CARD, highlightthickness=1, highlightbackground=BORDER, padx=8, pady=2)
        search_box.pack(side="right", padx=(0, 6))
        tk.Entry(
            search_box,
            textvariable=self.search_var,
            bg=CARD,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=(self.gu_font, 8),
            width=18,
        ).pack()

        # Scrollable dictation feed
        feed_outer = tk.Frame(left_col, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        feed_outer.pack(fill="both", expand=True)

        self._hist_canvas = tk.Canvas(feed_outer, bg=CARD, highlightthickness=0, bd=0)
        hist_sb = ttk.Scrollbar(feed_outer, orient="vertical", command=self._hist_canvas.yview)
        self._hist_canvas.configure(yscrollcommand=hist_sb.set)
        hist_sb.pack(side="right", fill="y")
        self._hist_canvas.pack(side="left", fill="both", expand=True)

        self._hist_inner = tk.Frame(self._hist_canvas, bg=CARD)
        self._hist_win = self._hist_canvas.create_window((0, 0), window=self._hist_inner, anchor="nw")
        self._hist_inner.bind("<Configure>", lambda _e: self._hist_canvas.configure(scrollregion=self._hist_canvas.bbox("all")))
        self._hist_canvas.bind("<Configure>", self._on_hist_canvas_resize)
        self._bind_mousewheel(self._hist_canvas)

        # Right summary column
        right_col = tk.Frame(body, bg=BG, width=212)
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)

        stats = self._card(right_col, padx=16, pady=16, outer_pady=(22, 12))
        self.words_val = tk.Label(stats, text="0", bg=CARD, fg=TEXT, font=(self.ui_font, 20, "bold"))
        self.words_val.pack(anchor="w")
        tk.Label(stats, text="words today", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).pack(anchor="w", pady=(0, 10))

        self.dict_count_val = tk.Label(stats, text="0", bg=CARD, fg=TEXT, font=(self.ui_font, 16, "bold"))
        self.dict_count_val.pack(anchor="w")
        tk.Label(stats, text="dictations", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).pack(anchor="w")

        tk.Frame(stats, bg=BORDER, height=1).pack(fill="x", pady=12)

        tk.Label(stats, text="ENGINE", bg=CARD, fg=SUBTLE, font=(self.ui_font, 7, "bold")).pack(anchor="w")
        self.sum_engine_lbl = tk.Label(stats, text="Shruti", bg=CARD, fg=TEXT, font=(self.ui_font, 9, "bold"), cursor="hand2")
        self.sum_engine_lbl.pack(anchor="w", pady=(1, 8))
        self.sum_engine_lbl.bind("<Button-1>", lambda _e: self._show_page("settings"))

        tk.Label(stats, text="MIC IN USE", bg=CARD, fg=SUBTLE, font=(self.ui_font, 7, "bold")).pack(anchor="w")
        self.sum_mic_lbl = tk.Label(stats, text="Auto-detect", bg=CARD, fg=TEXT, font=(self.ui_font, 8), wraplength=176, justify="left", anchor="w")
        self.sum_mic_lbl.pack(anchor="w", pady=(1, 8))

        tk.Label(stats, text="MEMORY", bg=CARD, fg=SUBTLE, font=(self.ui_font, 7, "bold")).pack(anchor="w")
        self.sum_mem_lbl = tk.Label(stats, text="Low-RAM standby", bg=CARD, fg=MINT_DARK, font=(self.ui_font, 8, "bold"))
        self.sum_mem_lbl.pack(anchor="w", pady=(1, 0))

        # Quiet privacy note card
        priv = tk.Frame(right_col, bg=MINT_SOFT, highlightthickness=1, highlightbackground="#A7F3D0", padx=14, pady=12)
        priv.pack(fill="x")
        tk.Label(priv, text="100% Local & Private", bg=MINT_SOFT, fg=MINT_DARK, font=(self.ui_font, 9, "bold")).pack(anchor="w")
        tk.Label(
            priv,
            text="Voice & text never leave this PC. Zero cloud, zero tracking.",
            bg=MINT_SOFT,
            fg="#065F46",
            font=(self.ui_font, 8),
            wraplength=180,
            justify="left",
        ).pack(anchor="w", pady=(3, 0))

    def _render_shortcut_strip(self) -> None:
        for w in self._shortcut_strip.winfo_children():
            w.destroy()
        row = tk.Frame(self._shortcut_strip, bg=CARD)
        row.pack(fill="x")

        if self.cfg.hotkey == "lctrl+lshift":
            tk.Label(row, text="Hold", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).pack(side="left")
            self._keycap(row, "L-Ctrl").pack(side="left", padx=(6, 3))
            tk.Label(row, text="+", bg=CARD, fg=SUBTLE, font=(self.ui_font, 9)).pack(side="left")
            self._keycap(row, "L-Shift").pack(side="left", padx=(3, 6))
            tk.Label(row, text="Short dictation", bg=CARD, fg=TEXT, font=(self.ui_font, 9)).pack(side="left")

            tk.Label(row, text="   ·   ", bg=CARD, fg=BORDER_STRONG, font=(self.ui_font, 9)).pack(side="left")
            self._keycap(row, "2× tap").pack(side="left", padx=(0, 6))
            tk.Label(row, text="Long session", bg=CARD, fg=TEXT, font=(self.ui_font, 9)).pack(side="left")
        else:
            hk = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
            tk.Label(row, text="Hold", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).pack(side="left")
            self._keycap(row, hk).pack(side="left", padx=(6, 6))
            tk.Label(row, text="to speak (click mic pill for Long session)", bg=CARD, fg=TEXT, font=(self.ui_font, 9)).pack(side="left")

        tk.Label(row, text="   ·   ", bg=CARD, fg=BORDER_STRONG, font=(self.ui_font, 9)).pack(side="left")
        self._keycap(row, "Esc").pack(side="left", padx=(0, 6))
        tk.Label(row, text="Cancel", bg=CARD, fg=MUTED, font=(self.ui_font, 9)).pack(side="left")

    def _on_hist_canvas_resize(self, event: tk.Event) -> None:
        self._hist_canvas.itemconfigure(self._hist_win, width=event.width)
        wrap = max(200, event.width - 170)
        for child in self._hist_inner.winfo_children():
            for sub in child.winfo_children():
                if getattr(sub, "_is_hist_text", False):
                    sub.configure(wraplength=wrap)

    def _bind_mousewheel(self, canvas: tk.Canvas) -> None:
        def _on_wheel(event: tk.Event) -> None:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        def _enter(_e: tk.Event) -> None:
            canvas.bind_all("<MouseWheel>", _on_wheel)

        def _leave(_e: tk.Event) -> None:
            canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", _enter)
        canvas.bind("<Leave>", _leave)

    def _render_history_list(self) -> None:
        for w in self._hist_inner.winfo_children():
            w.destroy()

        if not self.cfg.keep_session_history:
            box = tk.Frame(self._hist_inner, bg=CARD, padx=24, pady=40)
            box.pack(fill="both", expand=True)
            tk.Label(box, text="Session history is turned off", bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack()
            tk.Label(
                box,
                text="Turn on 'Session history (RAM only)' in Settings to see today's dictations here.",
                bg=CARD,
                fg=MUTED,
                font=(self.ui_font, 9),
                wraplength=320,
            ).pack(pady=(4, 12))
            tk.Button(
                box,
                text="Open Settings",
                command=lambda: self._show_page("settings"),
                bg=KEYCAP_BG,
                fg=TEXT,
                relief="flat",
                font=(self.ui_font, 9, "bold"),
                padx=14,
                pady=6,
                cursor="hand2",
            ).pack()
            return

        query = self.search_var.get().strip().lower()
        rows = [item for item in reversed(self._history) if not query or query in item[2].lower()]

        if not rows:
            box = tk.Frame(self._hist_inner, bg=CARD, padx=24, pady=48)
            box.pack(fill="both", expand=True)
            msg = "No matching dictations." if query else "Nothing dictated yet today."
            sub = "Try a different word." if query else "Click in Microsoft Word and hold Left Ctrl + Left Shift to start speaking!"
            tk.Label(box, text=msg, bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack()
            tk.Label(box, text=sub, bg=CARD, fg=MUTED, font=(self.ui_font, 9), wraplength=340).pack(pady=(4, 0))
            return

        cw = max(360, self._hist_canvas.winfo_width() or 460)
        wrap = max(190, cw - 170)

        for idx, (ts, _eng, text) in enumerate(rows):
            row = tk.Frame(self._hist_inner, bg=CARD, padx=14, pady=12)
            row.pack(fill="x")

            tk.Label(row, text=ts, bg=CARD, fg=SUBTLE, font=(self.ui_font, 8), width=8, anchor="nw").pack(side="left", anchor="n", padx=(0, 8), pady=(2, 0))

            tl = tk.Label(row, text=text, bg=CARD, fg=TEXT, font=(self.gu_font, 10), justify="left", anchor="nw", wraplength=wrap)
            tl._is_hist_text = True  # type: ignore[attr-defined]
            tl.pack(side="left", fill="x", expand=True, padx=(0, 8))

            acts = tk.Frame(row, bg=CARD)
            acts.pack(side="right", anchor="n")

            copy_btn = tk.Label(acts, image=self._icon("copy", MUTED, CARD), bg=CARD, cursor="hand2", padx=4, pady=2)
            copy_btn.pack(side="left", padx=(0, 4))
            copy_btn.bind("<Button-1>", lambda _e, t=text: self._copy_text_feedback(t))

            paste_btn = tk.Label(acts, image=self._icon("paste", MINT_DARK, CARD), bg=CARD, cursor="hand2", padx=4, pady=2)
            paste_btn.pack(side="left")
            paste_btn.bind("<Button-1>", lambda _e, t=text: self._paste_specific_text(t))

            if idx < len(rows) - 1:
                tk.Frame(self._hist_inner, bg=BORDER, height=1).pack(fill="x", padx=14)

    def _update_summary_card(self) -> None:
        self.words_val.configure(text=f"{self._words_today:,}")
        self.dict_count_val.configure(text=str(len(self._history)))
        self.sum_engine_lbl.configure(text=ENGINE_META[self.cfg.engine]["short"])
        self.sum_mic_lbl.configure(text=self._active_mic_label)
        if self._engine is not None:
            self.sum_mem_lbl.configure(text="Warm & ready", fg=MINT_DARK)
        else:
            self.sum_mem_lbl.configure(text="Low-RAM standby", fg=MUTED)

    # ---------------- Page 2: Settings (Simple, Zero Jargon) ----------------

    def _build_settings_page(self, parent: tk.Frame) -> None:
        outer = tk.Frame(parent, bg=BG)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=BG, padx=26, pady=22)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        self._bind_mousewheel(canvas)

        tk.Label(inner, text="Settings", bg=BG, fg=TEXT, font=(self.ui_font, 18, "bold")).pack(anchor="w")
        tk.Label(inner, text="Everything runs locally on your PC — change options anytime.", bg=BG, fg=MUTED, font=(self.ui_font, 9)).pack(anchor="w", pady=(2, 16))

        # 1. Speech Engine (3 clean cards)
        eng_card = self._card(inner, padx=18, pady=16)
        tk.Label(eng_card, text="Speech Engine", bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack(anchor="w", pady=(0, 8))
        cards_row = tk.Frame(eng_card, bg=CARD)
        cards_row.pack(fill="x")
        cards_row.columnconfigure(0, weight=1, uniform="eng")
        cards_row.columnconfigure(1, weight=1, uniform="eng")
        cards_row.columnconfigure(2, weight=1, uniform="eng")

        self._eng_cards: dict[str, tuple[tk.Frame, list[tk.Widget], tk.Label]] = {}
        eng_keys = ("shruti", "sravaani", "tinyasr")
        for col_idx, key in enumerate(eng_keys):
            meta = ENGINE_META[key]
            box = tk.Frame(cards_row, bg=CARD_ALT, padx=12, pady=12, cursor="hand2", highlightthickness=2, highlightbackground=BORDER)
            pad_x = (0, 6) if col_idx == 0 else ((6, 0) if col_idx == len(eng_keys) - 1 else (3, 3))
            box.grid(row=0, column=col_idx, sticky="nsew", padx=pad_x)
            top = tk.Frame(box, bg=CARD_ALT)
            top.pack(fill="x")
            t_lbl = tk.Label(top, text=meta["label"], bg=CARD_ALT, fg=TEXT, font=(self.ui_font, 10, "bold"))
            t_lbl.pack(side="left")
            ck_lbl = tk.Label(top, text="✓ Active", bg=CARD_ALT, fg=MINT_DARK, font=(self.ui_font, 8, "bold"))
            ck_lbl.pack(side="right")
            b_lbl = tk.Label(box, text=meta["badge"], bg=CARD_ALT, fg=MINT_DARK, font=(self.ui_font, 8, "bold"))
            b_lbl.pack(anchor="w", pady=(3, 2))
            d_lbl = tk.Label(box, text=meta["detail"], bg=CARD_ALT, fg=MUTED, font=(self.ui_font, 8), wraplength=172, justify="left")
            d_lbl.pack(anchor="w")

            ws = [box, top, t_lbl, ck_lbl, b_lbl, d_lbl]
            for w in ws:
                w.bind("<Button-1>", lambda _e, k=key: self._select_engine_by_key(k))
            self._eng_cards[key] = (box, ws, ck_lbl)
        self._refresh_engine_cards()

        # 2. Microphone (Auto-detect default!)
        mic_card = self._card(inner, padx=18, pady=16)
        tk.Label(mic_card, text="Microphone", bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack(anchor="w")
        tk.Label(
            mic_card,
            text="Auto-detect chooses a connected Bluetooth, USB, or wired headset automatically.",
            bg=CARD,
            fg=MUTED,
            font=(self.ui_font, 8),
        ).pack(anchor="w", pady=(2, 10))
        mic_row = tk.Frame(mic_card, bg=CARD)
        mic_row.pack(fill="x")
        self.mic_var = tk.StringVar(value="Auto-detect")
        self.mic_box = ttk.Combobox(mic_row, textvariable=self.mic_var, state="readonly", style="DFlow.TCombobox", font=(self.ui_font, 9))
        self.mic_box.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.mic_box.bind("<<ComboboxSelected>>", self._on_mic_change)
        tk.Button(
            mic_row,
            text="Refresh",
            command=self._refresh_mics,
            bg=KEYCAP_BG,
            fg=TEXT,
            activebackground=BORDER,
            relief="flat",
            font=(self.ui_font, 9),
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="right")
        self.mic_in_use_var = tk.StringVar(value="Mic in use: Auto-detect")
        tk.Label(mic_card, textvariable=self.mic_in_use_var, bg=CARD, fg=MINT_DARK, font=(self.ui_font, 8, "bold")).pack(anchor="w", pady=(8, 0))

        # 3. Shortcut (simple, NO + X)
        sc_card = self._card(inner, padx=18, pady=16)
        tk.Label(sc_card, text="Shortcut", bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack(anchor="w", pady=(0, 6))
        self._hk_by_label = {v: k for k, v in HOTKEY_PRESETS.items()}
        self.hotkey_var = tk.StringVar(value=HOTKEY_PRESETS[self.cfg.hotkey])
        hk_box = ttk.Combobox(
            sc_card,
            textvariable=self.hotkey_var,
            values=list(HOTKEY_PRESETS.values()),
            state="readonly",
            style="DFlow.TCombobox",
            font=(self.ui_font, 9),
        )
        hk_box.pack(fill="x")
        hk_box.bind("<<ComboboxSelected>>", self._on_hotkey_setting_change)
        self.hk_explain_var = tk.StringVar()
        tk.Label(sc_card, textvariable=self.hk_explain_var, bg=CARD, fg=MUTED, font=(self.ui_font, 8)).pack(anchor="w", pady=(6, 0))
        self._update_hotkey_explain()

        # 4. Preferences — EXACTLY 5 clean ON/OFF switches with '?' English+Gujarati popups
        pref_card = self._card(inner, padx=18, pady=16)
        tk.Label(pref_card, text="Preferences", bg=CARD, fg=TEXT, font=(self.ui_font, 11, "bold")).pack(anchor="w")
        tk.Label(pref_card, text="Click  ?  beside any option for a quick explanation in English & ગુજરાતી.", bg=CARD, fg=MUTED, font=(self.ui_font, 8)).pack(anchor="w", pady=(2, 8))

        self._switch_labels: dict[str, tk.Label] = {}
        for idx, info in enumerate(PREFERENCE_INFO):
            key = info["key"]
            row = tk.Frame(pref_card, bg=CARD, pady=9)
            row.pack(fill="x")

            tcol = tk.Frame(row, bg=CARD)
            tcol.pack(side="left", fill="x", expand=True, padx=(0, 12))
            tk.Label(tcol, text=info["title"], bg=CARD, fg=TEXT, font=(self.ui_font, 9, "bold")).pack(anchor="w")
            tk.Label(tcol, text=info["short"], bg=CARD, fg=MUTED, font=(self.ui_font, 8)).pack(anchor="w")

            # Circled '?' info button
            q_lbl = tk.Label(row, text="?", image=self._help_img(False), compound="center", bg=CARD, fg=MUTED, font=(self.ui_font, 9, "bold"), cursor="hand2")
            q_lbl.pack(side="left", padx=(0, 12))
            q_lbl.bind("<Enter>", lambda _e, ql=q_lbl: ql.configure(image=self._help_img(True), fg=TEXT))
            q_lbl.bind("<Leave>", lambda _e, ql=q_lbl: ql.configure(image=self._help_img(False), fg=MUTED))
            q_lbl.bind("<Button-1>", lambda _e, inf=info: self._show_info_popup(inf))

            sw = tk.Label(row, image=self._toggle_img(bool(getattr(self.cfg, key))), bg=CARD, cursor="hand2")
            sw.pack(side="right")
            sw.bind("<Button-1>", lambda _e, k=key: self._toggle_preference(k))
            self._switch_labels[key] = sw

            if idx < len(PREFERENCE_INFO) - 1:
                tk.Frame(pref_card, bg=BORDER, height=1).pack(fill="x")

    def _refresh_engine_cards(self) -> None:
        for key, (box, ws, ck_lbl) in self._eng_cards.items():
            active = key == self.cfg.engine
            bg = MINT_SOFT if active else CARD_ALT
            bd = MINT if active else BORDER
            box.configure(highlightbackground=bd, highlightcolor=bd, bg=bg)
            for w in ws:
                w.configure(bg=bg)
            if active:
                ck_lbl.configure(text="✓ Active", fg=MINT_DARK)
            else:
                ck_lbl.configure(text="Select", fg=SUBTLE)

    def _update_hotkey_explain(self) -> None:
        if self.cfg.hotkey == "lctrl+lshift":
            self.hk_explain_var.set("Hold to speak (release to paste) · Double-tap for Long Session · Esc to cancel. Safe in Notepad & Word!")
        else:
            hk = HOTKEY_SHORT.get(self.cfg.hotkey, self.cfg.hotkey)
            self.hk_explain_var.set(f"Hold {hk} to speak (release to paste) · Click the floating mic pill for Long Session · Esc to cancel.")

    def _show_info_popup(self, info: dict[str, str]) -> None:
        """Crisp white modal popup explaining a toggle in both English and Gujarati."""
        win = tk.Toplevel(self.root)
        win.title(info["title"])
        win.configure(bg=CARD)
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()
        if APP_ICON_PATH is not None:
            try:
                win.iconbitmap(str(APP_ICON_PATH))
            except Exception:
                pass

        wrap = tk.Frame(win, bg=CARD, padx=24, pady=20)
        wrap.pack(fill="both", expand=True)

        tk.Label(wrap, text=info["title"], bg=CARD, fg=TEXT, font=(self.ui_font, 12, "bold")).pack(anchor="w")

        tk.Label(wrap, text="ENGLISH", bg=CARD, fg=MINT_DARK, font=(self.ui_font, 7, "bold")).pack(anchor="w", pady=(12, 3))
        tk.Label(wrap, text=info["en"], bg=CARD, fg=TEXT, font=(self.ui_font, 9), justify="left", wraplength=400).pack(anchor="w")

        tk.Frame(wrap, bg=BORDER, height=1).pack(fill="x", pady=12)

        tk.Label(wrap, text="ગુજરાતી", bg=CARD, fg=MINT_DARK, font=(self.gu_font, 8, "bold")).pack(anchor="w", pady=(0, 3))
        tk.Label(wrap, text=info["gu"], bg=CARD, fg=TEXT, font=(self.gu_font, 10), justify="left", wraplength=400).pack(anchor="w")

        tk.Button(
            wrap,
            text="Got it  ·  સમજાયું",
            command=win.destroy,
            bg=TEXT,
            fg="#FFFFFF",
            activebackground="#27272A",
            activeforeground="#FFFFFF",
            relief="flat",
            font=(self.gu_font, 9, "bold"),
            padx=18,
            pady=7,
            cursor="hand2",
        ).pack(anchor="e", pady=(16, 0))

        win.update_idletasks()
        pw, ph = win.winfo_reqwidth(), win.winfo_reqheight()
        rx = self.root.winfo_rootx() + (self.root.winfo_width() - pw) // 2
        ry = self.root.winfo_rooty() + (self.root.winfo_height() - ph) // 2
        win.geometry(f"+{max(20, rx)}+{max(20, ry)}")

    def _toggle_preference(self, key: str) -> None:
        new_val = not bool(getattr(self.cfg, key))
        setattr(self.cfg, key, new_val)
        save_config(self.cfg)
        sw = self._switch_labels.get(key)
        if sw is not None:
            sw.configure(image=self._toggle_img(new_val))

        if key == "auto_punctuate" and not new_val:
            self._unload_punctuator()
        elif key == "show_pill":
            if new_val:
                self._snoozed_until = 0.0
                self.pill.show()
            else:
                self.pill.hide()
        elif key == "low_ram_standby" and not new_val and self._engine is None:
            self._ensure_engine_loading_async()
            if self._engine_needs_punct():
                self._ensure_punct_loading_async()
        elif key == "keep_session_history":
            self._render_history_list()

    # ---------------- Page 3: Guide & Privacy (English + Gujarati) ----------------

    def _build_guide_page(self, parent: tk.Frame) -> None:
        outer = tk.Frame(parent, bg=BG)
        outer.pack(fill="both", expand=True)

        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=BG, padx=26, pady=22)
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        self._bind_mousewheel(canvas)

        tk.Label(inner, text="Guide & Privacy  ·  મદદ અને પ્રાઇવસી", bg=BG, fg=TEXT, font=(self.gu_font, 16, "bold")).pack(anchor="w")
        tk.Label(inner, text="Simple everyday guide in English & ગુજરાતી", bg=BG, fg=MUTED, font=(self.ui_font, 9)).pack(anchor="w", pady=(2, 14))

        def _bilingual_card(title: str, en_text: str, gu_text: str) -> None:
            c = self._card(inner, padx=18, pady=14)
            tk.Label(c, text=title, bg=CARD, fg=TEXT, font=(self.gu_font, 11, "bold")).pack(anchor="w", pady=(0, 8))
            tk.Label(c, text="ENGLISH", bg=CARD, fg=MINT_DARK, font=(self.ui_font, 7, "bold")).pack(anchor="w")
            tk.Label(c, text=en_text, bg=CARD, fg=TEXT, font=(self.ui_font, 9), justify="left", wraplength=580).pack(anchor="w", pady=(2, 10))
            tk.Frame(c, bg=BORDER, height=1).pack(fill="x", pady=(0, 8))
            tk.Label(c, text="ગુજરાતી", bg=CARD, fg=MINT_DARK, font=(self.gu_font, 8, "bold")).pack(anchor="w")
            tk.Label(c, text=gu_text, bg=CARD, fg=TEXT, font=(self.gu_font, 10), justify="left", wraplength=580).pack(anchor="w", pady=(2, 0))

        _bilingual_card(
            "1. How to Dictate  ·  કેવી રીતે બોલીને લખવું",
            "• Click inside Microsoft Word (or any app) where you want text.\n"
            "• Hold Left Ctrl + Left Shift → speak → release. Text appears right at your cursor.\n"
            "• Double-tap Left Ctrl + Left Shift (or click the floating mic pill) for a Long Session "
            "up to 60 minutes. Click Done (or tap the keys again) when finished.\n"
            "• Press Esc (or click ✕ on the pill) to cancel without pasting.\n"
            "• Drag the floating mic pill to snap it to the Left edge, Right edge, or Bottom center.",
            "• Microsoft Word (અથવા કોઈપણ app) માં જ્યાં લખવું હોય ત્યાં click કરો.\n"
            "• Left Ctrl + Left Shift દબાવી રાખો → બોલો → છોડી દો. લખાણ તરત cursor પર આવી જશે.\n"
            "• લાંબા paragraph માટે Left Ctrl + Left Shift બે વાર ઝડપથી દબાવો (અથવા floating mic pill પર "
            "click કરો). પૂરું થાય એટલે Done click કરો.\n"
            "• રદ કરવા માટે Esc દબાવો (અથવા pill પર ✕ click કરો).\n"
            "• Mic pill ને drag કરીને screen ની Left, Right અથવા Bottom બાજુએ set કરી શકો છો.",
        )

        _bilingual_card(
            "2. 100% Offline Privacy  ·  તમારો ડેટા સુરક્ષિત છે",
            "• Everything runs strictly on your own PC — zero cloud APIs, zero accounts, zero internet needed.\n"
            "• Your voice audio lives only in RAM while speaking and is never saved to disk.\n"
            "• Today's Dictations history lives only in RAM and is wiped automatically when you quit DFlow.\n"
            "• Closing the X button keeps the floating mic pill ready. Use 'Quit DFlow' in the pill menu or sidebar to fully exit.",
            "• બધું કામ ફક્ત તમારા પોતાના PC પર જ ચાલે છે — કોઈ internet, account કે cloud server નથી.\n"
            "• તમારો અવાજ ક્યારેય hard disk પર save થતો નથી.\n"
            "• Home પર દેખાતી history ફક્ત RAM માં જ રહે છે અને DFlow Quit કરતા જ ભૂંસાઈ જાય છે.\n"
            "• X button દબાવવાથી app background માં pill તરીકે ચાલુ રહે છે. સંપૂર્ણ બંધ કરવા pill menu કે sidebar માંથી Quit DFlow કરો.",
        )

        _bilingual_card(
            "3. Microsoft Word Setup  ·  Microsoft Word માટે જરૂરી સેટિંગ",
            "• Use a Unicode Gujarati font: Nirmala UI, Shruti, or Noto Sans Gujarati (old non-Unicode fonts show garbled letters).\n"
            "• Do NOT use Word's built-in Dictate button — that sends audio to Microsoft's servers.\n"
            "• Turn OFF Word AutoSave / OneDrive and save .docx files in a local folder.\n"
            "• In Word → File → Options → Trust Center → Privacy Options, turn off Connected experiences.\n"
            "• In Windows Settings → System → Clipboard, turn OFF Sync across devices.",
            "• Word માં હંમેશા Unicode ગુજરાતી font વાપરો: Nirmala UI, Shruti, અથવા Noto Sans Gujarati.\n"
            "• Word નું પોતાનું Dictate button ન વાપરો — તે તમારો અવાજ Microsoft ના server પર મોકલે છે.\n"
            "• Word માં AutoSave / OneDrive OFF રાખો અને file તમારા PC ના local folder માં save કરો.\n"
            "• Word → File → Options → Trust Center → Privacy Options માં જઈને Connected experiences OFF કરો.\n"
            "• Windows Settings → System → Clipboard માં Sync across devices OFF કરો.",
        )

        btn_row = tk.Frame(inner, bg=BG, pady=4)
        btn_row.pack(fill="x")
        for label, cmd in (
            ("Open Models Folder", lambda: os.startfile(str(MODELS_DIR)) if MODELS_DIR.exists() else None),
            ("Check Local Status", self._check_models_popup),
        ):
            tk.Button(
                btn_row,
                text=label,
                command=cmd,
                bg=CARD,
                fg=TEXT,
                activebackground=KEYCAP_BG,
                relief="flat",
                font=(self.ui_font, 9, "bold"),
                padx=14,
                pady=7,
                cursor="hand2",
                highlightthickness=1,
                highlightbackground=BORDER_STRONG,
            ).pack(side="left", padx=(0, 8))

    # ---------------- Pill Menu (Wispr-Flow style with Mic in use footer) ----------------

    def _build_pill_menu_items(self) -> list[dict]:
        self._refresh_mics()
        auto_idx, auto_label, is_auto_active = resolve_effective_mic(None, None)
        mic_opts: list[tuple[str, bool, object]] = [
            (auto_label, self.cfg.mic_device is None and not self.cfg.mic_device_name, lambda: self._select_mic(None, None))
        ]
        for idx, name in self._devices:
            checked = (not is_auto_active and self.cfg.mic_device_name and name.lower() == self.cfg.mic_device_name.lower()) or (
                self.cfg.mic_device is not None and self.cfg.mic_device == idx and not self.cfg.mic_device_name
            )
            mic_opts.append((name, bool(checked), lambda i=idx, n=name: self._select_mic(i, n)))

        eng_opts = [
            (
                f"{ENGINE_META[k]['label']}  ({ENGINE_META[k]['badge']})",
                self.cfg.engine == k,
                lambda key=k: self._select_engine_by_key(key),
            )
            for k in ("shruti", "sravaani", "tinyasr")
        ]

        return [
            {"type": "action", "icon": "clock", "label": "Hide for 1 hour", "callback": self.hide_for_one_hour},
            {"type": "action", "icon": "gear", "label": "Settings", "callback": lambda: self._open_page_and_show("settings")},
            {
                "type": "submenu",
                "icon": "mic",
                "label": "Microphone",
                "options": mic_opts,
                "footer": f"Mic in use:\n{self._active_mic_label}",
            },
            {"type": "submenu", "icon": "engine", "label": "Speech engine", "options": eng_opts},
            {"type": "action", "icon": "history", "label": "Transcript history", "callback": lambda: self._open_page_and_show("home")},
            {
                "type": "action",
                "icon": "paste",
                "label": "Paste last transcript",
                "enabled": bool(self._last_transcript),
                "callback": self.paste_last_transcript,
            },
            {"type": "sep"},
            {"type": "action", "icon": "quit", "label": f"Quit {APP_NAME}", "callback": self.quit_app},
        ]

    # ---------------- Tray & Foreground Tracking ----------------

    def _setup_tray(self) -> None:
        if pystray is None:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("Start / Finish Long Session", lambda _i, _it: self._events.put(("hk_long_toggle",))),
                pystray.MenuItem("Paste Last Transcript", lambda _i, _it: self._events.put(("paste_last",))),
                pystray.MenuItem(f"Open {APP_NAME}", lambda _i, _it: self._events.put(("show_main",))),
                pystray.MenuItem("Show Floating Pill", lambda _i, _it: self._events.put(("show_pill",))),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(f"Quit {APP_NAME}", lambda _i, _it: self._events.put(("quit",))),
            )
            self._tray = pystray.Icon(APP_NAME, make_tray_image(SLATE_DOT), f"{APP_NAME} (Offline)", menu)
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
        _, auto_label, _ = resolve_effective_mic(None, None)
        eff_idx, eff_label, is_auto = resolve_effective_mic(self.cfg.mic_device, self.cfg.mic_device_name)
        self._active_mic_label = eff_label

        labels = [auto_label] + [name for _, name in self._devices]
        self.mic_box.configure(values=labels)
        self.mic_var.set(auto_label if is_auto else eff_label)
        self.mic_in_use_var.set(f"Mic in use: {eff_label}")
        self._update_summary_card()

    def _select_mic(self, dev_idx: int | None, dev_name: str | None) -> None:
        self.cfg.mic_device = dev_idx
        self.cfg.mic_device_name = dev_name
        save_config(self.cfg)
        self._refresh_mics()

    def _on_mic_change(self, _event=None) -> None:
        sel = self.mic_var.get()
        if sel.startswith("Auto-detect"):
            self._select_mic(None, None)
            return
        for idx, name in self._devices:
            if name == sel:
                self._select_mic(idx, name)
                return
        self._select_mic(None, None)

    def _select_engine_by_key(self, key: str) -> None:
        if key == self.cfg.engine:
            return
        self.cfg.engine = key
        save_config(self.cfg)
        self._refresh_engine_cards()
        self._unload_engine()
        if self.cfg.low_ram_standby:
            self._set_visual_state("standby", "Standby · Low RAM", SLATE_DOT)
        else:
            self._ensure_engine_loading_async()
            if self._engine_needs_punct():
                self._ensure_punct_loading_async()
        self._update_summary_card()

    def _on_hotkey_setting_change(self, _event=None) -> None:
        hk = self._hk_by_label.get(self.hotkey_var.get(), "lctrl+lshift")
        mode = "hybrid" if hk == "lctrl+lshift" else "push_to_talk"
        self.cfg.hotkey = hk
        self.cfg.mode = mode
        save_config(self.cfg)
        self._hotkeys.configure(self.cfg.hotkey, self.cfg.mode)
        self._update_hotkey_explain()
        self._render_shortcut_strip()

    def _on_pill_dock_changed(self, dock: str) -> None:
        self.cfg.pill_dock = dock
        save_config(self.cfg)

    def _check_models_popup(self) -> None:
        avail = get_engine_availability()
        lines = []
        for k, (ok, msg) in avail.items():
            mark = "✓" if ok else "✗"
            lines.append(f"{mark} {ENGINE_META[k]['short']}: {msg}")
        p_ok = is_punct_model_ready()
        lines.append(f"{'✓' if p_ok else '✗'} Auto Punctuation (. , ? : -): {'Ready offline' if p_ok else 'Missing'}")
        mem_state = "Loaded" if self._engine is not None else "Standby (unloaded)"
        if self.cfg.engine == "tinyasr":
            p_mem = "Built-in (TinyASR)"
        else:
            p_mem = "Loaded" if (self._punct is not None and self._punct.is_loaded) else "Standby"
        lines.append(f"\nMemory: Speech={mem_state} | Punctuation={p_mem}")
        lines.append(f"Models: {MODELS_DIR}")
        lines.append(f"Config: {CONFIG_PATH}")
        lines.append("\nOffline flags:")
        for env in ("HF_HUB_OFFLINE", "CACTUS_TELEMETRY", "DO_NOT_TRACK"):
            lines.append(f"  {env} = {os.environ.get(env, '(unset)')}")
        messagebox.showinfo(f"{APP_NAME} — Local Offline Status", "\n".join(lines), parent=self.root)

    def _copy_text_feedback(self, text: str) -> None:
        if text and set_clipboard_text(text):
            prev_msg = self.status_var.get()
            self.status_var.set("Copied ✓")
            self.root.after(1200, lambda m=prev_msg: self.status_var.set(m) if self._state in ("ready", "standby") else None)

    def _paste_specific_text(self, text: str) -> None:
        if not text:
            return
        target = self._last_external_hwnd
        payload = text + " "

        def _do() -> None:
            paste_text_into_active_window(payload, restore_clipboard=True, target_hwnd=target)

        threading.Thread(target=_do, daemon=True).start()

    def _clear_history(self) -> None:
        self._history.clear()
        self._words_today = 0
        self._render_history_list()
        self._update_summary_card()

    def _append_history(self, text: str) -> None:
        if not self.cfg.keep_session_history or not text:
            return
        ts = datetime.now().strftime("%I:%M %p").lstrip("0")
        short = ENGINE_META[self.cfg.engine]["short"]
        self._history.append((ts, short, text))
        self._words_today += len(text.split())
        if self._current_page == "home":
            self._render_history_list()
        self._update_summary_card()

    def _open_page_and_show(self, page: str) -> None:
        self._show_page(page)
        self.show_window()

    def hide_for_one_hour(self) -> None:
        self._snoozed_until = time.monotonic() + 3600.0
        self.pill.hide()
        self.root.withdraw()
        self._unload_engine()
        self._set_visual_state("standby", "Hidden (1h)", SLATE_DOT)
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
        self.root.withdraw()
        self.cfg.show_pill = True
        save_config(self.cfg)
        sw = self._switch_labels.get("show_pill")
        if sw is not None:
            sw.configure(image=self._toggle_img(True))
        self.pill.show()

    def paste_last_transcript(self) -> None:
        self._paste_specific_text(self._last_transcript)

    # ---------------- Parallel Lazy Load & Low-RAM Unload ----------------

    def _unload_punctuator(self) -> None:
        self._punct_version += 1
        with self._punct_lock:
            old_p = self._punct
            self._punct = None
            self._punct_loading = False
            self._punct_loaded_event.clear()
        if old_p is not None:
            try:
                old_p.close()
            except Exception:
                pass

    def _engine_needs_punct(self) -> bool:
        # TinyASR includes built-in punctuation, casing, and paragraph breaks
        return self.cfg.engine != "tinyasr" and self.cfg.auto_punctuate and is_punct_model_ready()

    def _ensure_punct_loading_async(self) -> None:
        if not self._engine_needs_punct():
            return
        with self._punct_lock:
            if self._punct is not None or self._punct_loading:
                return
            self._punct_loading = True
            self._punct_loaded_event.clear()
            version = self._punct_version
        threads = self.cfg.num_threads

        def _worker() -> None:
            try:
                p = OfflinePunctuator(num_threads=threads)
                p.load()
                with self._punct_lock:
                    if version != self._punct_version:
                        p.close()
                        return
                    self._punct = p
                    self._punct_loading = False
                    self._punct_loaded_event.set()
            except Exception:
                with self._punct_lock:
                    if version == self._punct_version:
                        self._punct_loading = False
                        self._punct_loaded_event.set()

        threading.Thread(target=_worker, daemon=True).start()

    def _maybe_punctuate(self, text: str) -> str:
        if not text or not self._engine_needs_punct():
            return text
        try:
            with self._punct_lock:
                p = self._punct
                need_start = p is None and not self._punct_loading
            if p is None:
                if need_start:
                    self._ensure_punct_loading_async()
                self._punct_loaded_event.wait(timeout=20.0)
                with self._punct_lock:
                    p = self._punct
            if p is None:
                return text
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
        self._update_summary_card()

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
            self._set_visual_state("loading", f"Waking {short}…", AMBER)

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
        if self._engine_needs_punct():
            self._ensure_punct_loading_async()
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
            self._set_visual_state("standby", "Standby · Low RAM", SLATE_DOT)
        self.root.after(5000, self._check_idle_unload)

    # ---------------- State & Recording ----------------

    def _set_visual_state(self, state: str, message: str, color: str) -> None:
        self._state = state
        self.status_var.set(message)
        self.status_dot.itemconfigure(self._main_dot, fill=color)
        self._update_tray_color(color)
        if state == "loading":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(AMBER)
            self.record_btn.configure(text="Waking…", bg=KEYCAP_BG, fg=MUTED, state="disabled")
        elif state == "standby":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(SLATE_DOT)
            self.record_btn.configure(text="Start Long Session", bg=TEXT, fg="#FFFFFF", state="normal")
        elif state == "recording":
            if self._is_long_session:
                self.cancel_btn.pack(side="left", padx=(0, 8))
                self.record_btn.configure(text="Done", bg=MINT, fg="#FFFFFF", state="normal")
            else:
                self.cancel_btn.pack_forget()
                self.record_btn.configure(text="Listening…", bg=RED, fg="#FFFFFF", state="normal")
        elif state == "transcribing":
            self.cancel_btn.pack_forget()
            self.pill.set_busy("Writing…")
            self.record_btn.configure(text="Writing…", bg=KEYCAP_BG, fg=MUTED, state="disabled")
        elif state == "error":
            self.cancel_btn.pack_forget()
            self.pill.set_idle(RED)
            self.record_btn.configure(text="Start Long Session", bg=TEXT, fg="#FFFFFF", state="normal")
        else:
            self.cancel_btn.pack_forget()
            self.pill.set_idle(MINT)
            self.record_btn.configure(text="Start Long Session", bg=TEXT, fg="#FFFFFF", state="normal")
        self._update_summary_card()

    def _ready_or_standby(self, prefix: str = "") -> None:
        if self._engine is not None:
            self._set_visual_state("ready", f"{prefix}Ready" if prefix else "Ready · Offline", MINT)
        else:
            self._set_visual_state("standby", f"{prefix}Standby" if prefix else "Standby · Low RAM", SLATE_DOT)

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
                    if live_paste:
                        text = self._maybe_punctuate(text)
                        self._session_live_pasted = True
                        paste_text_into_active_window(text + " ", restore_clipboard=True, target_hwnd=target_hwnd)
                        self._events.put(("live_chunk", session_id, text))
                    else:
                        self._session_parts.append(text)

                if kind == "final":
                    if live_paste:
                        dt = time.monotonic() - t_start_final
                        self._events.put(("long_finished_live", session_id, dt))
                    else:
                        full_text = " ".join(self._session_parts).strip()
                        if full_text:
                            full_text = self._maybe_punctuate(full_text)
                        dt = time.monotonic() - t_start_final
                        pasted = False
                        if full_text:
                            pasted = paste_text_into_active_window(full_text + " ", restore_clipboard=True, target_hwnd=target_hwnd)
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

        # Resolve active mic fresh (supports Bluetooth / USB hot-plug!)
        mic_idx, mic_label, _ = resolve_effective_mic(self.cfg.mic_device, self.cfg.mic_device_name)
        self._active_mic_label = mic_label
        self.mic_in_use_var.set(f"Mic in use: {mic_label}")

        try:
            self._recorder.start(device=mic_idx)
        except Exception as exc:
            self._is_long_session = False
            self._ready_or_standby(prefix=f"Mic error · ")
            return

        # Parallel pre-warm: wake ASR (and external punctuator if engine doesn't include it) while speaking
        self._ensure_engine_loading_async(silent_if_recording=True)
        if self._engine_needs_punct():
            self._ensure_punct_loading_async()

        if is_long:
            self._ensure_chunk_worker(self._session_id)
            self._set_visual_state("recording", "Long Session…", RED)
            self.pill.set_recording("0:00", 0.15, is_long=True)
        else:
            self._set_visual_state("recording", "Listening…", RED)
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
        self._ready_or_standby(prefix="Cancelled · ")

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
            self._set_visual_state("transcribing", "Writing…", AMBER)
            q.put(("final", audio))
            return

        self._is_long_session = False
        if audio.size < int(0.25 * SAMPLE_RATE):
            self._ready_or_standby()
            return

        self._set_visual_state("transcribing", "Writing…", AMBER)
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
                if text:
                    pasted = paste_text_into_active_window(text + " ", restore_clipboard=True, target_hwnd=target_hwnd)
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
            self.main_meter.coords(self._main_bar, 0, 0, int(round(self._level * w)), 3)
        elif self._state == "transcribing":
            self.pill.set_busy("Writing…")
            self.main_meter.coords(self._main_bar, 0, 0, 0, 3)
        else:
            self.main_meter.coords(self._main_bar, 0, 0, 0, 3)
        self.root.after(70, self._tick_timer)

    def _poll_events(self) -> None:
        if self._quitting:
            return
        try:
            while True:
                ev = self._events.get_nowait()
                kind = ev[0]
                if kind == "engine_loaded":
                    _, version, _short, _dt = ev
                    if version != self._engine_version:
                        continue
                    if self._state in ("loading", "standby"):
                        self._set_visual_state("ready", "Ready · Offline", MINT)
                elif kind == "engine_error":
                    _, version, msg = ev
                    if version != self._engine_version:
                        continue
                    self._set_visual_state("error", "Model error", RED)
                    messagebox.showerror(f"{APP_NAME} — Engine Error", msg, parent=self.root)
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
                        sec = int(self._recorder.elapsed_seconds)
                        mm, ss = divmod(sec, 60)
                        self._set_visual_state("recording", "Long Session…", RED)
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
                        self._append_history(chunk_text)
                elif kind == "long_finished_live":
                    _, sid, _dt = ev
                    if sid != self._session_id:
                        continue
                    self._last_activity = time.monotonic()
                    self._ready_or_standby(prefix="Done ✓ · ")
                    self.pill.set_inserted("Done ✓")
                    self.root.after(1400, self._restore_idle_pill)
                elif kind == "transcribed":
                    _, sid, text, _dt, pasted = ev
                    if sid != self._session_id:
                        continue
                    self._last_activity = time.monotonic()
                    if text:
                        self._last_transcript = text
                        self._append_history(text)
                        badge = "Inserted ✓" if pasted else "Done ✓"
                        self._ready_or_standby(prefix=f"{badge} · ")
                        self.pill.set_inserted(badge)
                        self.root.after(1400, self._restore_idle_pill)
                    else:
                        self._ready_or_standby(prefix="No speech · ")
                elif kind == "transcribe_error":
                    _, msg = ev
                    self._ready_or_standby(prefix=f"Error · ")
                elif kind == "show_main":
                    self.show_window()
                elif kind == "show_pill":
                    self._end_snooze()
                    self.cfg.show_pill = True
                    save_config(self.cfg)
                    sw = self._switch_labels.get("show_pill")
                    if sw is not None:
                        sw.configure(image=self._toggle_img(True))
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
