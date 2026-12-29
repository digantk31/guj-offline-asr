from __future__ import annotations

import ctypes
import math
import tkinter as tk
from typing import Callable

from PIL import Image, ImageDraw, ImageTk

from .paste import make_window_noactivate

KEY_COLOR = "#010203"
KEY_RGB = (1, 2, 3, 255)
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02

_user32 = ctypes.WinDLL("user32", use_last_error=True)


def _rounded_card_photo(
    width: int,
    height: int,
    radius: int,
    fill_hex: str,
    border_hex: str | None = None,
    border_width: int = 1,
    scale: int = 4,
) -> Image.Image:
    w, h, r, bw = width * scale, height * scale, radius * scale, border_width * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if border_hex:
        draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=border_hex)
        draw.rounded_rectangle((bw, bw, w - 1 - bw, h - 1 - bw), radius=max(0, r - bw), fill=fill_hex)
    else:
        draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=fill_hex)
    return img.resize((width, height), Image.LANCZOS)


def _composite_for_key(rgba: Image.Image) -> ImageTk.PhotoImage:
    base = Image.new("RGBA", rgba.size, KEY_RGB)
    px = rgba.load()
    bpx = base.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 150:
                bpx[x, y] = (r, g, b, 255)
    return ImageTk.PhotoImage(base.convert("RGB"))


def _make_vertical_idle_image(
    hovered_mic: bool,
    hovered_menu: bool,
    dot_color: str,
    scale: int = 4,
) -> ImageTk.PhotoImage:
    W, H = 56, 108
    img = Image.new("RGBA", (W * scale, H * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Top mic pill
    mx0, my0, mx1, my1 = 7 * scale, 4 * scale, 49 * scale, 62 * scale
    mic_bg = "#4A4D52" if hovered_mic else "#393B3F"
    mic_bd = "#6E7278" if hovered_mic else "#585B60"
    d.rounded_rectangle((mx0, my0, mx1, my1), radius=21 * scale, fill=mic_bd)
    d.rounded_rectangle((mx0 + scale, my0 + scale, mx1 - scale, my1 - scale), radius=20 * scale, fill=mic_bg)

    cx, cy = 28 * scale, 31 * scale
    d.rounded_rectangle((cx - 4 * scale, cy - 11 * scale, cx + 4 * scale, cy + 1 * scale), radius=4 * scale, fill="#F5F6F8")
    d.arc((cx - 7 * scale, cy - 6 * scale, cx + 7 * scale, cy + 6 * scale), start=0, end=180, fill="#F5F6F8", width=2 * scale)
    d.line((cx, cy + 6 * scale, cx, cy + 10 * scale), fill="#F5F6F8", width=2 * scale)
    d.line((cx - 4 * scale, cy + 10 * scale, cx + 4 * scale, cy + 10 * scale), fill="#F5F6F8", width=2 * scale)

    # Bottom menu circle button
    bx0, by0, bx1, by1 = 8 * scale, 65 * scale, 48 * scale, 105 * scale
    bt_bg = "#4A4D52" if hovered_menu else "#393B3F"
    bt_bd = "#6E7278" if hovered_menu else "#585B60"
    d.ellipse((bx0, by0, bx1, by1), fill=bt_bd)
    d.ellipse((bx0 + scale, by0 + scale, bx1 - scale, by1 - scale), fill=bt_bg)

    rcx, rcy = 28 * scale, 85 * scale
    d.ellipse((rcx - 9 * scale, rcy - 9 * scale, rcx + 9 * scale, rcy + 9 * scale), outline="#F5F6F8", width=2 * scale)
    d.ellipse((rcx - 4 * scale, rcy - 4 * scale, rcx + 4 * scale, rcy + 4 * scale), fill="#F5F6F8")

    # Status dot on upper-right rim
    dx, dy = 41 * scale, 69 * scale
    d.ellipse((dx - 6 * scale, dy - 6 * scale, dx + 6 * scale, dy + 6 * scale), fill="#26282C")
    d.ellipse((dx - 5 * scale, dy - 5 * scale, dx + 5 * scale, dy + 5 * scale), fill=dot_color)

    return _composite_for_key(img.resize((W, H), Image.LANCZOS))


def _make_long_capsule_bg(width: int, height: int, scale: int = 4) -> ImageTk.PhotoImage:
    """Dark rounded capsule with Cancel (X) circle on left and mint Done pill on right."""
    w, h = width * scale, height * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = h // 2
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill="#384152")
    d.rounded_rectangle((scale, scale, w - 1 - scale, h - 1 - scale), radius=r - scale, fill="#14161B")

    # Left Cancel circle (x=8..36, centered)
    cx0, cy0, cx1, cy1 = 9 * scale, 10 * scale, 37 * scale, 38 * scale
    d.ellipse((cx0, cy0, cx1, cy1), fill="#272C35")
    d.line((19 * scale, 20 * scale, 27 * scale, 28 * scale), fill="#D1D5DB", width=int(1.9 * scale))
    d.line((27 * scale, 20 * scale, 19 * scale, 28 * scale), fill="#D1D5DB", width=int(1.9 * scale))

    # Right mint Done pill (x=180..240)
    dx0, dy0, dx1, dy1 = 180 * scale, 9 * scale, (width - 9) * scale, (height - 9) * scale
    d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=15 * scale, fill="#10B981")

    return _composite_for_key(img.resize((width, height), Image.LANCZOS))


def _make_menu_icon(kind: str, color: str = "#1F2937", size: int = 18, scale: int = 4) -> ImageTk.PhotoImage:
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(1, int(1.6 * scale))

    if kind == "clock":
        d.ellipse((3 * scale, 3 * scale, 15 * scale, 15 * scale), outline=color, width=w)
        d.line((9 * scale, 5.5 * scale, 9 * scale, 9 * scale, 12 * scale, 10.5 * scale), fill=color, width=w)
        d.line((2.5 * scale, 4.5 * scale, 5 * scale, 2 * scale), fill=color, width=w)
        d.line((15.5 * scale, 4.5 * scale, 13 * scale, 2 * scale), fill=color, width=w)
    elif kind == "gear":
        cx, cy = 9 * scale, 9 * scale
        for i in range(8):
            ang = i * math.pi / 4
            x0 = cx + math.cos(ang) * 5.0 * scale
            y0 = cy + math.sin(ang) * 5.0 * scale
            x1 = cx + math.cos(ang) * 7.2 * scale
            y1 = cy + math.sin(ang) * 7.2 * scale
            d.line((x0, y0, x1, y1), fill=color, width=int(2.4 * scale))
        d.ellipse((4.2 * scale, 4.2 * scale, 13.8 * scale, 13.8 * scale), fill="#FFFFFF", outline=color, width=w)
        d.ellipse((6.8 * scale, 6.8 * scale, 11.2 * scale, 11.2 * scale), outline=color, width=w)
    elif kind == "mic":
        d.rounded_rectangle((6.3 * scale, 2 * scale, 11.7 * scale, 10 * scale), radius=2.7 * scale, outline=color, width=w)
        d.arc((4 * scale, 5 * scale, 14 * scale, 13 * scale), start=0, end=180, fill=color, width=w)
        d.line((9 * scale, 13 * scale, 9 * scale, 16 * scale), fill=color, width=w)
        d.line((6.2 * scale, 16 * scale, 11.8 * scale, 16 * scale), fill=color, width=w)
    elif kind == "engine":
        d.polygon(
            [(9 * scale, 2 * scale), (11 * scale, 7 * scale), (16 * scale, 9 * scale),
             (11 * scale, 11 * scale), (9 * scale, 16 * scale), (7 * scale, 11 * scale),
             (2 * scale, 9 * scale), (7 * scale, 7 * scale)],
            outline=color,
            width=w,
        )
    elif kind == "history":
        d.rounded_rectangle((3.5 * scale, 3 * scale, 14.5 * scale, 16 * scale), radius=2 * scale, outline=color, width=w)
        d.rounded_rectangle((6.5 * scale, 1.5 * scale, 11.5 * scale, 4.5 * scale), radius=1 * scale, fill="#FFFFFF", outline=color, width=w)
        d.line((6 * scale, 8 * scale, 12 * scale, 8 * scale), fill=color, width=w)
        d.line((6 * scale, 11.5 * scale, 10.5 * scale, 11.5 * scale), fill=color, width=w)
    elif kind == "paste":
        d.rounded_rectangle((3 * scale, 3 * scale, 12.5 * scale, 15.5 * scale), radius=2 * scale, outline=color, width=w)
        d.rounded_rectangle((6 * scale, 1.5 * scale, 10 * scale, 4.2 * scale), radius=1 * scale, fill="#FFFFFF", outline=color, width=w)
        d.line((8.5 * scale, 10 * scale, 16 * scale, 10 * scale), fill=color, width=w)
        d.line((13 * scale, 7.2 * scale, 16 * scale, 10 * scale, 13 * scale, 12.8 * scale), fill=color, width=w)
    elif kind == "quit":
        d.arc((3.5 * scale, 4 * scale, 14.5 * scale, 15 * scale), start=-50, end=230, fill=color, width=w)
        d.line((9 * scale, 2 * scale, 9 * scale, 8.5 * scale), fill=color, width=w)
    elif kind == "check":
        d.line((3.5 * scale, 9.5 * scale, 7.5 * scale, 13.5 * scale, 14.5 * scale, 5 * scale), fill=color, width=int(2.1 * scale))
    elif kind == "chevron":
        d.line((6.5 * scale, 4.5 * scale, 11.5 * scale, 9 * scale, 6.5 * scale, 13.5 * scale), fill=color, width=int(1.8 * scale))

    return ImageTk.PhotoImage(img.resize((size, size), Image.LANCZOS))


def _make_active_capsule_bg(width: int, height: int, border_hex: str) -> ImageTk.PhotoImage:
    rgba = _rounded_card_photo(width, height, height // 2, "#14161B", border_hex, border_width=1, scale=4)
    return _composite_for_key(rgba)


class FloatingTooltip:
    """Crisp black rounded hover tooltip showing short & long shortcuts."""

    def __init__(self, master: tk.Tk, ui_font: str) -> None:
        self.ui_font = ui_font
        self.win = tk.Toplevel(master)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=KEY_COLOR)
        try:
            self.win.wm_attributes("-transparentcolor", KEY_COLOR)
        except Exception:
            pass
        self._bg_img = None
        self.canvas = tk.Canvas(self.win, bg=KEY_COLOR, highlightthickness=0, bd=0)
        self.canvas.pack()

    def show_lines(self, lines: list[tuple[str, str]], anchor_x: int, anchor_y: int, side: str = "right") -> None:
        """Each item in `lines` is (regular_prefix, bold_shortcut)."""
        longest = max(len(a) + len(b) for a, b in lines)
        est_w = max(168, int(longest * 7.6) + 34)
        h = 20 + len(lines) * 19
        rgba = _rounded_card_photo(est_w, h, 14, "#0A0A0A", "#2C2F36", border_width=1, scale=4)
        self._bg_img = _composite_for_key(rgba)
        self.canvas.configure(width=est_w, height=h)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._bg_img)

        y0 = 19
        for i, (reg, bold) in enumerate(lines):
            cy = y0 + i * 19
            t1 = self.canvas.create_text(0, cy, text=reg, anchor="w", fill="#D1D5DB", font=(self.ui_font, 9))
            b1 = self.canvas.bbox(t1)
            w1 = (b1[2] - b1[0]) if b1 else 36
            t2 = self.canvas.create_text(0, cy, text=" " + bold, anchor="w", fill="#FFFFFF", font=(self.ui_font, 9, "bold"))
            b2 = self.canvas.bbox(t2)
            w2 = (b2[2] - b2[0]) if b2 else 60
            sx = (est_w - (w1 + w2)) // 2
            self.canvas.coords(t1, sx, cy)
            self.canvas.coords(t2, sx + w1, cy)

        sw = self.win.winfo_screenwidth()
        x = anchor_x + 10 if side == "right" else anchor_x - est_w - 10
        if x + est_w > sw - 8:
            x = anchor_x - est_w - 10
        if x < 8:
            x = 8
        y = max(8, anchor_y - h // 2)
        self.win.geometry(f"{est_w}x{h}+{x}+{y}")
        self.win.deiconify()
        self.win.lift()
        make_window_noactivate(self.win)

    def hide(self) -> None:
        self.win.withdraw()


class WhitePopupMenu:
    """Crisp white rounded context menu matching the Wispr-Flow popup menu."""

    MENU_BG = "#FFFFFF"
    HOVER_BG = "#F3F4F6"
    BORDER = "#E5E7EB"
    TEXT_DARK = "#111827"
    TEXT_DISABLED = "#9CA3AF"

    def __init__(self, master: tk.Tk, ui_font: str) -> None:
        self.master = master
        self.ui_font = ui_font
        self.win: tk.Toplevel | None = None
        self.sub_win: tk.Toplevel | None = None
        self._icons: dict[str, ImageTk.PhotoImage] = {}
        self._bg_img: ImageTk.PhotoImage | None = None
        self._sub_bg_img: ImageTk.PhotoImage | None = None
        self._dismiss_job: str | None = None
        self._opened_at_pressed = False
        self._last_rects: list[tuple[int, int, int, int]] = []

    def _icon(self, kind: str, color: str = "#1F2937") -> ImageTk.PhotoImage:
        key = f"{kind}:{color}"
        if key not in self._icons:
            self._icons[key] = _make_menu_icon(kind, color=color, size=18)
        return self._icons[key]

    @property
    def is_open(self) -> bool:
        return self.win is not None

    def close(self) -> None:
        if self._dismiss_job is not None:
            try:
                self.master.after_cancel(self._dismiss_job)
            except Exception:
                pass
            self._dismiss_job = None
        self._close_sub()
        if self.win is not None:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None
        self._last_rects = []

    def _close_sub(self) -> None:
        if self.sub_win is not None:
            try:
                self.sub_win.destroy()
            except Exception:
                pass
            self.sub_win = None

    def _make_shell(self, width: int, height: int) -> tuple[tk.Toplevel, tk.Frame, ImageTk.PhotoImage]:
        win = tk.Toplevel(self.master)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=KEY_COLOR)
        try:
            win.wm_attributes("-transparentcolor", KEY_COLOR)
        except Exception:
            pass
        bg_photo = _composite_for_key(_rounded_card_photo(width, height, 14, self.MENU_BG, self.BORDER, border_width=1, scale=4))
        canvas = tk.Canvas(win, width=width, height=height, bg=KEY_COLOR, highlightthickness=0, bd=0)
        canvas.pack()
        canvas.create_image(0, 0, anchor="nw", image=bg_photo)
        inner = tk.Frame(win, bg=self.MENU_BG)
        canvas.create_window(8, 8, anchor="nw", width=width - 16, height=height - 16, window=inner)
        return win, inner, bg_photo

    def show(self, anchor_x: int, anchor_y: int, anchor_side: str, items: list[dict]) -> None:
        self.close()
        width = 244
        row_h = 38
        total_h = 16
        for it in items:
            total_h += 9 if it.get("type") == "sep" else row_h

        win, inner, bg_photo = self._make_shell(width, total_h)
        self.win = win
        self._bg_img = bg_photo

        sw = self.master.winfo_screenwidth()
        sh = self.master.winfo_screenheight()
        x = anchor_x + 10 if anchor_side == "right" else anchor_x - width - 10
        if x + width > sw - 10:
            x = anchor_x - width - 10
        if x < 10:
            x = 10
        y = anchor_y - total_h + 44
        if y + total_h > sh - 16:
            y = sh - total_h - 16
        if y < 12:
            y = 12
        win.geometry(f"{width}x{total_h}+{x}+{y}")
        win.update_idletasks()
        make_window_noactivate(win)
        self._last_rects = [(x, y, x + width, y + total_h)]

        for it in items:
            kind = it.get("type", "action")
            if kind == "sep":
                sep_wrap = tk.Frame(inner, bg=self.MENU_BG, height=9)
                sep_wrap.pack(fill="x")
                sep_wrap.pack_propagate(False)
                tk.Frame(sep_wrap, bg=self.BORDER, height=1).pack(fill="x", padx=6, pady=4)
                continue

            enabled = it.get("enabled", True)
            fg = self.TEXT_DARK if enabled else self.TEXT_DISABLED
            row = tk.Frame(inner, bg=self.MENU_BG, height=row_h, cursor="hand2" if enabled else "arrow")
            row.pack(fill="x")
            row.pack_propagate(False)

            icon_lbl = tk.Label(row, image=self._icon(it["icon"], fg), bg=self.MENU_BG)
            icon_lbl.pack(side="left", padx=(10, 10))
            txt_lbl = tk.Label(row, text=it["label"], bg=self.MENU_BG, fg=fg, font=(self.ui_font, 10), anchor="w")
            txt_lbl.pack(side="left", fill="x", expand=True)

            widgets = [row, icon_lbl, txt_lbl]
            if kind == "submenu":
                chev = tk.Label(row, image=self._icon("chevron", "#6B7280"), bg=self.MENU_BG)
                chev.pack(side="right", padx=(4, 8))
                widgets.append(chev)

            def _bind_hover(ws, r_frame, item_def, is_en):
                def _enter(_e):
                    if not is_en:
                        return
                    for w in ws:
                        w.configure(bg=self.HOVER_BG)
                    if item_def.get("type") == "submenu":
                        ry = r_frame.winfo_rooty()
                        self._show_submenu(item_def["options"], x, x + width, ry)
                    else:
                        self._close_sub()

                def _leave(_e):
                    for w in ws:
                        w.configure(bg=self.MENU_BG)

                def _click(_e):
                    if not is_en:
                        return
                    if item_def.get("type") == "submenu":
                        ry = r_frame.winfo_rooty()
                        self._show_submenu(item_def["options"], x, x + width, ry)
                        return
                    cb = item_def.get("callback")
                    self.close()
                    if cb:
                        cb()

                for w in ws:
                    w.bind("<Enter>", _enter)
                    w.bind("<Leave>", _leave)
                    w.bind("<Button-1>", _click)

            _bind_hover(widgets, row, it, enabled)

        self._opened_at_pressed = bool(_user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)
        self._poll_outside_click()

    def _show_submenu(self, options: list[tuple[str, bool, Callable]], parent_left: int, parent_right: int, row_y: int) -> None:
        self._close_sub()
        if not options:
            return
        max_len = max(len(lbl) for lbl, _, _ in options)
        width = min(380, max(230, int(max_len * 7.2) + 56))
        row_h = 34
        height = 16 + row_h * len(options)

        sub, inner, sub_bg = self._make_shell(width, height)
        self.sub_win = sub
        self._sub_bg_img = sub_bg

        sw = self.master.winfo_screenwidth()
        sh = self.master.winfo_screenheight()
        x = parent_right + 6
        if x + width > sw - 10:
            x = parent_left - width - 6
        if x < 10:
            x = 10
        y = max(12, min(row_y - 6, sh - height - 16))
        sub.geometry(f"{width}x{height}+{x}+{y}")
        sub.update_idletasks()
        make_window_noactivate(sub)
        if self._last_rects:
            self._last_rects = [self._last_rects[0], (x, y, x + width, y + height)]

        for label, checked, cb in options:
            short_lbl = label if len(label) <= 44 else label[:41] + "…"
            row = tk.Frame(inner, bg=self.MENU_BG, height=row_h, cursor="hand2")
            row.pack(fill="x")
            row.pack_propagate(False)

            ck_holder = tk.Frame(row, bg=self.MENU_BG, width=22, height=row_h)
            ck_holder.pack(side="left", padx=(6, 4))
            ck_holder.pack_propagate(False)
            if checked:
                ck_lbl = tk.Label(ck_holder, image=self._icon("check", "#10B981"), bg=self.MENU_BG)
                ck_lbl.place(relx=0.5, rely=0.5, anchor="center")
            else:
                ck_lbl = None
            txt = tk.Label(row, text=short_lbl, bg=self.MENU_BG, fg=self.TEXT_DARK, font=(self.ui_font, 9), anchor="w")
            txt.pack(side="left", fill="x", expand=True, padx=(0, 8))

            ws = [w for w in (row, ck_holder, ck_lbl, txt) if w is not None]

            def _bind(widgets, fn):
                def _ent(_e):
                    for w in widgets:
                        w.configure(bg=self.HOVER_BG)

                def _lv(_e):
                    for w in widgets:
                        w.configure(bg=self.MENU_BG)

                def _clk(_e):
                    self.close()
                    fn()

                for w in widgets:
                    w.bind("<Enter>", _ent)
                    w.bind("<Leave>", _lv)
                    w.bind("<Button-1>", _clk)

            _bind(ws, cb)

    def _poll_outside_click(self) -> None:
        if self.win is None:
            return
        pressed = bool((_user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000) or (_user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000))
        if not pressed:
            self._opened_at_pressed = False
        elif not self._opened_at_pressed:
            px = self.master.winfo_pointerx()
            py = self.master.winfo_pointery()
            inside = any(x0 <= px <= x1 and y0 <= py <= y1 for x0, y0, x1, y1 in self._last_rects)
            if not inside:
                self.close()
                return
        self._dismiss_job = self.master.after(35, self._poll_outside_click)


class WisprPill:
    """Wispr-Flow-style non-activating vertical capsule + Short Hold & Long Session waveform pills."""

    IDLE_W, IDLE_H = 56, 108
    REC_W, REC_H = 166, 46
    LONG_W, LONG_H = 248, 48
    BUSY_W, BUSY_H = 136, 42

    def __init__(
        self,
        master: tk.Tk,
        ui_font: str,
        on_start_long: Callable[[], None],
        on_done_recording: Callable[[], None],
        on_cancel_recording: Callable[[], None],
        on_build_menu_items: Callable[[], list[dict]],
        on_moved: Callable[[int, int], None],
        get_tooltip_lines: Callable[[], list[tuple[str, str]]],
    ) -> None:
        self.master = master
        self.ui_font = ui_font
        self._on_start_long = on_start_long
        self._on_done_recording = on_done_recording
        self._on_cancel_recording = on_cancel_recording
        self._on_build_menu_items = on_build_menu_items
        self._on_moved = on_moved
        self._get_tooltip_lines = get_tooltip_lines

        self._mode = "idle"  # idle | recording_short | recording_long | busy | inserted
        self._dot_color = "#5EEAD4"
        self._hover_mic = False
        self._hover_menu = False
        self._drag_origin: tuple[int, int] | None = None
        self._drag_moved = False
        self._press_zone = ""
        self._visible = True
        self._idle_photo: ImageTk.PhotoImage | None = None
        self._rec_bg: ImageTk.PhotoImage | None = None
        self._long_bg: ImageTk.PhotoImage | None = None
        self._busy_bg: ImageTk.PhotoImage | None = None
        self._inserted_bg: ImageTk.PhotoImage | None = None
        self._bars: list[float] = [0.15] * 7
        self._busy_phase = 0
        self._rec_text = "0:00"
        self._status_label = "Writing…"

        self.win = tk.Toplevel(master)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=KEY_COLOR)
        try:
            self.win.wm_attributes("-transparentcolor", KEY_COLOR)
        except Exception:
            pass

        self.canvas = tk.Canvas(
            self.win,
            width=self.IDLE_W,
            height=self.IDLE_H,
            bg=KEY_COLOR,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self.canvas.pack()

        self.tooltip = FloatingTooltip(master, ui_font)
        self.menu = WhitePopupMenu(master, ui_font)

        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", lambda _e: self._open_menu())

        self._render()

    def place_initial(self, x: int | None, y: int | None) -> None:
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        if x is None or y is None or x < 0 or y < 0 or x > sw - 40 or y > sh - 60:
            x = sw - self.IDLE_W - 18
            y = (sh - self.IDLE_H) // 2
        self.win.geometry(f"{self.IDLE_W}x{self.IDLE_H}+{x}+{y}")
        self.win.update_idletasks()
        make_window_noactivate(self.win)

    def _screen_side(self) -> str:
        sw = self.win.winfo_screenwidth()
        cx = self.win.winfo_x() + self.win.winfo_width() // 2
        return "left" if cx > sw // 2 else "right"

    def _on_motion(self, event: tk.Event) -> None:
        if self._mode != "idle":
            self.tooltip.hide()
            return
        hm = 4 <= event.y <= 62 and 7 <= event.x <= 49
        hb = 65 <= event.y <= 105 and 8 <= event.x <= 48
        if hm != self._hover_mic or hb != self._hover_menu:
            self._hover_mic = hm
            self._hover_menu = hb
            self._render()
        if hm and not self.menu.is_open:
            side = self._screen_side()
            ax = self.win.winfo_x() + (self.IDLE_W if side == "right" else 0)
            ay = self.win.winfo_y() + 33
            self.tooltip.show_lines(self._get_tooltip_lines(), ax, ay, side=side)
        else:
            self.tooltip.hide()

    def _on_leave(self, _event: tk.Event) -> None:
        if self._hover_mic or self._hover_menu:
            self._hover_mic = False
            self._hover_menu = False
            self._render()
        self.tooltip.hide()

    def _on_press(self, event: tk.Event) -> None:
        self.tooltip.hide()
        self._drag_origin = (event.x_root - self.win.winfo_x(), event.y_root - self.win.winfo_y())
        self._drag_moved = False
        if self._mode == "idle":
            self._press_zone = "menu" if event.y >= 64 else "mic"
        elif self._mode == "recording_long":
            if event.x <= 42:
                self._press_zone = "cancel"
            elif event.x >= 176:
                self._press_zone = "done"
            else:
                self._press_zone = "done"
        elif self._mode == "recording_short":
            self._press_zone = "done"
        else:
            self._press_zone = "none"

    def _on_drag(self, event: tk.Event) -> None:
        if self._drag_origin is None:
            return
        nx = event.x_root - self._drag_origin[0]
        ny = event.y_root - self._drag_origin[1]
        if abs(nx - self.win.winfo_x()) > 3 or abs(ny - self.win.winfo_y()) > 3:
            self._drag_moved = True
            self.menu.close()
        if self._drag_moved:
            self.win.geometry(f"+{nx}+{ny}")

    def _on_release(self, _event: tk.Event) -> None:
        moved = self._drag_moved
        zone = self._press_zone
        self._drag_origin = None
        self._drag_moved = False
        if moved:
            self._on_moved(self.win.winfo_x(), self.win.winfo_y())
            return
        if zone == "menu":
            self._open_menu()
        elif zone == "mic":
            self.menu.close()
            self._on_start_long()
        elif zone == "cancel":
            self._on_cancel_recording()
        elif zone == "done":
            self._on_done_recording()

    def _open_menu(self) -> None:
        if self.menu.is_open:
            self.menu.close()
            return
        side = self._screen_side()
        ax = self.win.winfo_x() + (self.win.winfo_width() if side == "right" else 0)
        ay = self.win.winfo_y() + self.win.winfo_height() - 10
        self.menu.show(ax, ay, side, self._on_build_menu_items())

    def _reposition_for_size(self, new_w: int, new_h: int) -> None:
        old_w = self.win.winfo_width()
        old_h = self.win.winfo_height()
        x = self.win.winfo_x()
        y = self.win.winfo_y()
        sw = self.win.winfo_screenwidth()
        if x + old_w // 2 > sw // 2:
            x = x + old_w - new_w
        y = y + (old_h - new_h) // 2
        x = max(8, min(x, sw - new_w - 8))
        y = max(8, min(y, self.win.winfo_screenheight() - new_h - 48))
        self.win.geometry(f"{new_w}x{new_h}+{x}+{y}")
        self.canvas.configure(width=new_w, height=new_h)
        make_window_noactivate(self.win)

    def set_idle(self, dot_color: str = "#5EEAD4") -> None:
        prev = self._mode
        self._mode = "idle"
        self._dot_color = dot_color
        if prev != "idle":
            self._reposition_for_size(self.IDLE_W, self.IDLE_H)
        self._render()

    def set_recording(self, elapsed_text: str, level: float, is_long: bool = False) -> None:
        target_mode = "recording_long" if is_long else "recording_short"
        prev = self._mode
        self._mode = target_mode
        self._rec_text = elapsed_text
        self._bars = self._bars[1:] + [max(0.14, min(1.0, level * 1.15))]
        if prev != target_mode:
            self.tooltip.hide()
            self.menu.close()
            if is_long:
                self._reposition_for_size(self.LONG_W, self.LONG_H)
            else:
                self._reposition_for_size(self.REC_W, self.REC_H)
        self._render()

    def set_busy(self, label: str = "Writing…") -> None:
        prev = self._mode
        self._mode = "busy"
        self._status_label = label
        self._busy_phase = (self._busy_phase + 1) % 3
        if prev != "busy":
            self.tooltip.hide()
            self.menu.close()
            self._reposition_for_size(self.BUSY_W, self.BUSY_H)
        self._render()

    def set_inserted(self, label: str = "Inserted ✓") -> None:
        prev = self._mode
        self._mode = "inserted"
        self._status_label = label
        if prev != "inserted":
            self._reposition_for_size(self.BUSY_W, self.BUSY_H)
        self._render()

    def _render(self) -> None:
        c = self.canvas
        c.delete("all")
        if self._mode == "idle":
            self._idle_photo = _make_vertical_idle_image(self._hover_mic, self._hover_menu, self._dot_color)
            c.create_image(0, 0, anchor="nw", image=self._idle_photo)
        elif self._mode == "recording_short":
            if self._rec_bg is None:
                self._rec_bg = _make_active_capsule_bg(self.REC_W, self.REC_H, "#EF4444")
            c.create_image(0, 0, anchor="nw", image=self._rec_bg)
            c.create_oval(14, 15, 30, 31, fill="#EF4444", outline="")
            bx = 44
            cy = self.REC_H // 2
            for idx, val in enumerate(self._bars):
                env = 0.72 + 0.28 * (1.0 - abs(idx - 3) / 3.0)
                bh = max(4, int(round(val * env * 22)))
                c.create_line(bx + idx * 9, cy - bh // 2, bx + idx * 9, cy + bh // 2, fill="#F9FAFB", width=3, capstyle="round")
            c.create_text(134, cy, text=self._rec_text, fill="#E5E7EB", font=(self.ui_font, 9, "bold"))
        elif self._mode == "recording_long":
            if self._long_bg is None:
                self._long_bg = _make_long_capsule_bg(self.LONG_W, self.LONG_H)
            c.create_image(0, 0, anchor="nw", image=self._long_bg)
            cy = self.LONG_H // 2
            # Small live recording dot next to Cancel
            c.create_oval(47, cy - 4, 55, cy + 4, fill="#EF4444", outline="")
            bx = 66
            for idx, val in enumerate(self._bars):
                env = 0.72 + 0.28 * (1.0 - abs(idx - 3) / 3.0)
                bh = max(4, int(round(val * env * 22)))
                c.create_line(bx + idx * 9, cy - bh // 2, bx + idx * 9, cy + bh // 2, fill="#F9FAFB", width=3, capstyle="round")
            c.create_text(151, cy, text=self._rec_text, fill="#E5E7EB", font=(self.ui_font, 9, "bold"))
            c.create_text(210, cy, text="Done", fill="#0B1F17", font=(self.ui_font, 9, "bold"))
        elif self._mode == "busy":
            if self._busy_bg is None:
                self._busy_bg = _make_active_capsule_bg(self.BUSY_W, self.BUSY_H, "#F59E0B")
            c.create_image(0, 0, anchor="nw", image=self._busy_bg)
            for i in range(3):
                col = "#F59E0B" if i == self._busy_phase else "#525866"
                c.create_oval(18 + i * 11, 17, 24 + i * 11, 23, fill=col, outline="")
            c.create_text(84, self.BUSY_H // 2, text=self._status_label, fill="#F9FAFB", font=(self.ui_font, 9, "bold"))
        elif self._mode == "inserted":
            if self._inserted_bg is None:
                self._inserted_bg = _make_active_capsule_bg(self.BUSY_W, self.BUSY_H, "#10B981")
            c.create_image(0, 0, anchor="nw", image=self._inserted_bg)
            c.create_text(self.BUSY_W // 2, self.BUSY_H // 2, text=self._status_label, fill="#5EEAD4", font=(self.ui_font, 9, "bold"))

    def show(self) -> None:
        self._visible = True
        self.win.deiconify()
        self.win.lift()
        make_window_noactivate(self.win)

    def hide(self) -> None:
        self._visible = False
        self.tooltip.hide()
        self.menu.close()
        self.win.withdraw()

    def close(self) -> None:
        self.tooltip.hide()
        self.menu.close()
        try:
            self.tooltip.win.destroy()
        except Exception:
            pass
        try:
            self.win.destroy()
        except Exception:
            pass
