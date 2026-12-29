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


def _draw_mic_glyph(d: ImageDraw.ImageDraw, cx: int, cy: int, scale: int, color: str = "#FFFFFF") -> None:
    d.rounded_rectangle(
        (cx - 4 * scale, cy - 10 * scale, cx + 4 * scale, cy + 1 * scale),
        radius=4 * scale,
        fill=color,
    )
    d.arc(
        (cx - 7 * scale, cy - 5 * scale, cx + 7 * scale, cy + 6 * scale),
        start=0,
        end=180,
        fill=color,
        width=2 * scale,
    )
    d.line((cx, cy + 6 * scale, cx, cy + 10 * scale), fill=color, width=2 * scale)
    d.line((cx - 4 * scale, cy + 10 * scale, cx + 4 * scale, cy + 10 * scale), fill=color, width=2 * scale)


def _make_idle_pill_image(
    dock: str,
    hovered_mic: bool,
    hovered_menu: bool,
    dot_color: str,
    scale: int = 4,
) -> ImageTk.PhotoImage:
    """Render sleek single mic capsule + subtle '⋯' menu tab (zero Notetaker clutter)."""
    if dock == "bottom":
        W, H = 88, 48
        img = Image.new("RGBA", (W * scale, H * scale), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        # Left horizontal mic capsule
        mic_bg = "#27272A" if hovered_mic else "#18181B"
        mic_bd = "#71717A" if hovered_mic else "#3F3F46"
        d.rounded_rectangle((3 * scale, 4 * scale, 57 * scale, 44 * scale), radius=20 * scale, fill=mic_bd)
        d.rounded_rectangle((4 * scale, 5 * scale, 56 * scale, 43 * scale), radius=19 * scale, fill=mic_bg)
        _draw_mic_glyph(d, 30 * scale, 24 * scale, scale)

        # Tiny status dot on upper-right rim of mic capsule
        dx, dy = 50 * scale, 10 * scale
        d.ellipse((dx - 5 * scale, dy - 5 * scale, dx + 5 * scale, dy + 5 * scale), fill="#18181B")
        d.ellipse((dx - 4 * scale, dy - 4 * scale, dx + 4 * scale, dy + 4 * scale), fill=dot_color)

        # Subtle slim vertical '⋮' menu tab
        mb_bg = "#3F3F46" if hovered_menu else "#27272A"
        mb_bd = "#71717A" if hovered_menu else "#3F3F46"
        d.rounded_rectangle((62 * scale, 9 * scale, 84 * scale, 39 * scale), radius=11 * scale, fill=mb_bd)
        d.rounded_rectangle((63 * scale, 10 * scale, 83 * scale, 38 * scale), radius=10 * scale, fill=mb_bg)
        dot_col = "#FFFFFF" if hovered_menu else "#D4D4D8"
        for off in (-6, 0, 6):
            cy = (24 + off) * scale
            d.ellipse((73 * scale - 2 * scale, cy - 2 * scale, 73 * scale + 2 * scale, cy + 2 * scale), fill=dot_col)

        return _composite_for_key(img.resize((W, H), Image.LANCZOS))

    # Left / Right vertical dock
    W, H = 48, 88
    img = Image.new("RGBA", (W * scale, H * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    mic_bg = "#27272A" if hovered_mic else "#18181B"
    mic_bd = "#71717A" if hovered_mic else "#3F3F46"
    d.rounded_rectangle((4 * scale, 3 * scale, 44 * scale, 57 * scale), radius=20 * scale, fill=mic_bd)
    d.rounded_rectangle((5 * scale, 4 * scale, 43 * scale, 56 * scale), radius=19 * scale, fill=mic_bg)
    _draw_mic_glyph(d, 24 * scale, 30 * scale, scale)

    # Tiny status dot on upper-right rim of mic capsule
    dx, dy = 38 * scale, 10 * scale
    d.ellipse((dx - 5 * scale, dy - 5 * scale, dx + 5 * scale, dy + 5 * scale), fill="#18181B")
    d.ellipse((dx - 4 * scale, dy - 4 * scale, dx + 4 * scale, dy + 4 * scale), fill=dot_color)

    # Subtle slim horizontal '⋯' menu tab underneath
    mb_bg = "#3F3F46" if hovered_menu else "#27272A"
    mb_bd = "#71717A" if hovered_menu else "#3F3F46"
    d.rounded_rectangle((9 * scale, 62 * scale, 39 * scale, 84 * scale), radius=11 * scale, fill=mb_bd)
    d.rounded_rectangle((10 * scale, 63 * scale, 38 * scale, 83 * scale), radius=10 * scale, fill=mb_bg)
    dot_col = "#FFFFFF" if hovered_menu else "#D4D4D8"
    for off in (-6, 0, 6):
        cx = (24 + off) * scale
        d.ellipse((cx - 2 * scale, 73 * scale - 2 * scale, cx + 2 * scale, 73 * scale + 2 * scale), fill=dot_col)

    return _composite_for_key(img.resize((W, H), Image.LANCZOS))


def _make_long_capsule_bg(width: int, height: int, scale: int = 4) -> ImageTk.PhotoImage:
    w, h = width * scale, height * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = h // 2
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill="#3F3F46")
    d.rounded_rectangle((scale, scale, w - 1 - scale, h - 1 - scale), radius=r - scale, fill="#18181B")

    cx0, cy0, cx1, cy1 = 9 * scale, 10 * scale, 37 * scale, 38 * scale
    d.ellipse((cx0, cy0, cx1, cy1), fill="#27272A")
    d.line((19 * scale, 20 * scale, 27 * scale, 28 * scale), fill="#E4E4E7", width=int(1.9 * scale))
    d.line((27 * scale, 20 * scale, 19 * scale, 28 * scale), fill="#E4E4E7", width=int(1.9 * scale))

    dx0, dy0, dx1, dy1 = 180 * scale, 9 * scale, (width - 9) * scale, (height - 9) * scale
    d.rounded_rectangle((dx0, dy0, dx1, dy1), radius=15 * scale, fill="#10B981")

    return _composite_for_key(img.resize((width, height), Image.LANCZOS))


def _make_menu_icon(kind: str, color: str = "#18181B", size: int = 18, scale: int = 4) -> ImageTk.PhotoImage:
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
            d.line(
                (
                    cx + math.cos(ang) * 5.0 * scale,
                    cy + math.sin(ang) * 5.0 * scale,
                    cx + math.cos(ang) * 7.2 * scale,
                    cy + math.sin(ang) * 7.2 * scale,
                ),
                fill=color,
                width=int(2.4 * scale),
            )
        d.ellipse((4.2 * scale, 4.2 * scale, 13.8 * scale, 13.8 * scale), fill="#FFFFFF", outline=color, width=w)
        d.ellipse((6.8 * scale, 6.8 * scale, 11.2 * scale, 11.2 * scale), outline=color, width=w)
    elif kind == "mic":
        d.rounded_rectangle((6.3 * scale, 2 * scale, 11.7 * scale, 10 * scale), radius=2.7 * scale, outline=color, width=w)
        d.arc((4 * scale, 5 * scale, 14 * scale, 13 * scale), start=0, end=180, fill=color, width=w)
        d.line((9 * scale, 13 * scale, 9 * scale, 16 * scale), fill=color, width=w)
        d.line((6.2 * scale, 16 * scale, 11.8 * scale, 16 * scale), fill=color, width=w)
    elif kind == "engine":
        d.polygon(
            [
                (9 * scale, 2 * scale),
                (11 * scale, 7 * scale),
                (16 * scale, 9 * scale),
                (11 * scale, 11 * scale),
                (9 * scale, 16 * scale),
                (7 * scale, 11 * scale),
                (2 * scale, 9 * scale),
                (7 * scale, 7 * scale),
            ],
            outline=color,
            width=w,
        )
    elif kind == "history":
        d.rounded_rectangle((3.5 * scale, 3 * scale, 14.5 * scale, 16 * scale), radius=2 * scale, outline=color, width=w)
        d.rounded_rectangle(
            (6.5 * scale, 1.5 * scale, 11.5 * scale, 4.5 * scale),
            radius=1 * scale,
            fill="#FFFFFF",
            outline=color,
            width=w,
        )
        d.line((6 * scale, 8 * scale, 12 * scale, 8 * scale), fill=color, width=w)
        d.line((6 * scale, 11.5 * scale, 10.5 * scale, 11.5 * scale), fill=color, width=w)
    elif kind == "paste":
        d.rounded_rectangle((3 * scale, 3 * scale, 12.5 * scale, 15.5 * scale), radius=2 * scale, outline=color, width=w)
        d.rounded_rectangle(
            (6 * scale, 1.5 * scale, 10 * scale, 4.2 * scale),
            radius=1 * scale,
            fill="#FFFFFF",
            outline=color,
            width=w,
        )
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
    rgba = _rounded_card_photo(width, height, height // 2, "#18181B", border_hex, border_width=1, scale=4)
    return _composite_for_key(rgba)


class SnapZonesOverlay:
    """3 translucent magnetic dock zones (Left, Right, Bottom) shown while dragging the pill."""

    def __init__(self, master: tk.Tk) -> None:
        self.master = master
        self._zones: dict[str, tk.Toplevel] = {}
        self._canvases: dict[str, tk.Canvas] = {}
        self._imgs: dict[tuple[str, bool], ImageTk.PhotoImage] = {}
        self._active_zone: str | None = None
        self._visible = False

        for name in ("left", "right", "bottom"):
            win = tk.Toplevel(master)
            win.withdraw()
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=KEY_COLOR)
            try:
                win.wm_attributes("-transparentcolor", KEY_COLOR)
                win.attributes("-alpha", 0.48)
            except Exception:
                pass
            c = tk.Canvas(win, bg=KEY_COLOR, highlightthickness=0, bd=0)
            c.pack()
            self._zones[name] = win
            self._canvases[name] = c

    def _zone_rect(self, name: str) -> tuple[int, int, int, int]:
        sw = self.master.winfo_screenwidth()
        sh = self.master.winfo_screenheight()
        if name == "left":
            w, h = 56, 98
            return 16, (sh - h) // 2, w, h
        if name == "right":
            w, h = 56, 98
            return sw - w - 16, (sh - h) // 2, w, h
        # bottom center, neatly above Windows taskbar
        w, h = 98, 56
        return (sw - w) // 2, sh - h - 56, w, h

    def _photo(self, name: str, highlighted: bool) -> ImageTk.PhotoImage:
        key = (name, highlighted)
        if key not in self._imgs:
            _, _, w, h = self._zone_rect(name)
            fill = "#10B981" if highlighted else "#A1A1AA"
            border = "#FFFFFF" if highlighted else "#D4D4D8"
            self._imgs[key] = _composite_for_key(_rounded_card_photo(w, h, min(w, h) // 2, fill, border, border_width=2, scale=4))
        return self._imgs[key]

    def nearest_dock(self, px: int, py: int) -> str:
        best = "right"
        best_dist = float("inf")
        for name in ("left", "right", "bottom"):
            x, y, w, h = self._zone_rect(name)
            cx, cy = x + w / 2, y + h / 2
            d = (px - cx) ** 2 + (py - cy) ** 2
            if d < best_dist:
                best_dist = d
                best = name
        return best

    def show_and_highlight(self, px: int, py: int) -> str:
        target = self.nearest_dock(px, py)
        for name in ("left", "right", "bottom"):
            win = self._zones[name]
            c = self._canvases[name]
            x, y, w, h = self._zone_rect(name)
            is_hi = name == target
            if not self._visible or self._active_zone != target:
                c.configure(width=w, height=h)
                c.delete("all")
                c.create_image(0, 0, anchor="nw", image=self._photo(name, is_hi))
                try:
                    win.attributes("-alpha", 0.78 if is_hi else 0.42)
                except Exception:
                    pass
            if not self._visible:
                win.geometry(f"{w}x{h}+{x}+{y}")
                win.deiconify()
                win.lift()
                make_window_noactivate(win)
        self._visible = True
        self._active_zone = target
        return target

    def hide(self) -> None:
        if not self._visible:
            return
        self._visible = False
        self._active_zone = None
        for win in self._zones.values():
            win.withdraw()

    def close(self) -> None:
        self.hide()
        for win in self._zones.values():
            try:
                win.destroy()
            except Exception:
                pass


class FloatingTooltip:
    """Crisp dark rounded hover tooltip showing shortcuts."""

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
        longest = max(len(a) + len(b) for a, b in lines)
        est_w = max(168, int(longest * 7.6) + 34)
        h = 20 + len(lines) * 19
        rgba = _rounded_card_photo(est_w, h, 14, "#18181B", "#3F3F46", border_width=1, scale=4)
        self._bg_img = _composite_for_key(rgba)
        self.canvas.configure(width=est_w, height=h)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._bg_img)

        y0 = 19
        for i, (reg, bold) in enumerate(lines):
            cy = y0 + i * 19
            t1 = self.canvas.create_text(0, cy, text=reg, anchor="w", fill="#D4D4D8", font=(self.ui_font, 9))
            b1 = self.canvas.bbox(t1)
            w1 = (b1[2] - b1[0]) if b1 else 36
            t2 = self.canvas.create_text(0, cy, text=" " + bold, anchor="w", fill="#FFFFFF", font=(self.ui_font, 9, "bold"))
            b2 = self.canvas.bbox(t2)
            w2 = (b2[2] - b2[0]) if b2 else 60
            sx = (est_w - (w1 + w2)) // 2
            self.canvas.coords(t1, sx, cy)
            self.canvas.coords(t2, sx + w1, cy)

        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        if side == "top":
            x = max(8, min(anchor_x - est_w // 2, sw - est_w - 8))
            y = max(8, anchor_y - h - 10)
        elif side == "right":
            x = min(sw - est_w - 8, anchor_x + 10)
            y = max(8, min(anchor_y - h // 2, sh - h - 8))
        else:
            x = max(8, anchor_x - est_w - 10)
            y = max(8, min(anchor_y - h // 2, sh - h - 8))

        self.win.geometry(f"{est_w}x{h}+{x}+{y}")
        self.win.deiconify()
        self.win.lift()
        make_window_noactivate(self.win)

    def hide(self) -> None:
        self.win.withdraw()


class WhitePopupMenu:
    """Crisp white rounded context menu matching Wispr Flow (with submenu footer support)."""

    MENU_BG = "#FFFFFF"
    HOVER_BG = "#F4F4F5"
    BORDER = "#E4E4E7"
    TEXT_DARK = "#18181B"
    TEXT_MUTED = "#71717A"
    TEXT_DISABLED = "#A1A1AA"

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

    def _icon(self, kind: str, color: str = "#18181B") -> ImageTk.PhotoImage:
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
        bg_photo = _composite_for_key(
            _rounded_card_photo(width, height, 14, self.MENU_BG, self.BORDER, border_width=1, scale=4)
        )
        canvas = tk.Canvas(win, width=width, height=height, bg=KEY_COLOR, highlightthickness=0, bd=0)
        canvas.pack()
        canvas.create_image(0, 0, anchor="nw", image=bg_photo)
        inner = tk.Frame(win, bg=self.MENU_BG)
        canvas.create_window(8, 8, anchor="nw", width=width - 16, height=height - 16, window=inner)
        return win, inner, bg_photo

    def show(self, anchor_x: int, anchor_y: int, anchor_side: str, items: list[dict]) -> None:
        self.close()
        width = 236
        row_h = 38
        total_h = 16
        for it in items:
            total_h += 9 if it.get("type") == "sep" else row_h

        win, inner, bg_photo = self._make_shell(width, total_h)
        self.win = win
        self._bg_img = bg_photo

        sw = self.master.winfo_screenwidth()
        sh = self.master.winfo_screenheight()
        if anchor_side == "top":
            x = max(10, min(anchor_x - width // 2, sw - width - 10))
            y = max(12, anchor_y - total_h - 10)
        elif anchor_side == "right":
            x = min(sw - width - 10, anchor_x + 10)
            y = max(12, min(anchor_y - total_h + 44, sh - total_h - 16))
        else:
            x = max(10, anchor_x - width - 10)
            y = max(12, min(anchor_y - total_h + 44, sh - total_h - 16))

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
                chev = tk.Label(row, image=self._icon("chevron", "#71717A"), bg=self.MENU_BG)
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
                        self._show_submenu(
                            item_def["options"],
                            x,
                            x + width,
                            ry,
                            footer=item_def.get("footer"),
                        )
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
                        self._show_submenu(
                            item_def["options"],
                            x,
                            x + width,
                            ry,
                            footer=item_def.get("footer"),
                        )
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

    def _show_submenu(
        self,
        options: list[tuple[str, bool, Callable]],
        parent_left: int,
        parent_right: int,
        row_y: int,
        footer: str | None = None,
    ) -> None:
        self._close_sub()
        if not options and not footer:
            return
        max_len = max([len(lbl) for lbl, _, _ in options] + ([len(ln) for ln in footer.splitlines()] if footer else [16]))
        width = min(350, max(230, int(max_len * 7.2) + 48))
        row_h = 34
        footer_h = (10 + 18 * len(footer.splitlines()) + 8) if footer else 0
        height = 16 + row_h * len(options) + footer_h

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
            short_lbl = label if len(label) <= 42 else label[:39] + "…"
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

        if footer:
            tk.Frame(inner, bg=self.BORDER, height=1).pack(fill="x", padx=6, pady=(4, 6))
            lines = footer.splitlines()
            for idx, ln in enumerate(lines):
                tk.Label(
                    inner,
                    text=ln if len(ln) <= 44 else ln[:41] + "…",
                    bg=self.MENU_BG,
                    fg=self.TEXT_MUTED if idx == 0 else self.TEXT_DARK,
                    font=(self.ui_font, 8, "normal" if idx == 0 else "bold"),
                    anchor="w",
                    padx=10,
                ).pack(fill="x")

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
    """Single clean non-activating mic capsule + 3 magnetic snap zones (Left / Right / Bottom)."""

    IDLE_V_W, IDLE_V_H = 48, 88
    IDLE_H_W, IDLE_H_H = 88, 48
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
        on_dock_changed: Callable[[str], None],
        get_tooltip_lines: Callable[[], list[tuple[str, str]]],
        initial_dock: str = "right",
    ) -> None:
        self.master = master
        self.ui_font = ui_font
        self._on_start_long = on_start_long
        self._on_done_recording = on_done_recording
        self._on_cancel_recording = on_cancel_recording
        self._on_build_menu_items = on_build_menu_items
        self._on_dock_changed = on_dock_changed
        self._get_tooltip_lines = get_tooltip_lines

        self._dock = initial_dock if initial_dock in ("left", "right", "bottom") else "right"
        self._mode = "idle"
        self._dot_color = "#94A3B8"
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

        self.canvas = tk.Canvas(self.win, bg=KEY_COLOR, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack()

        self.snap_overlay = SnapZonesOverlay(master)
        self.tooltip = FloatingTooltip(master, ui_font)
        self.menu = WhitePopupMenu(master, ui_font)

        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", lambda _e: self._open_menu())

        self.snap_to_dock(self._dock, notify=False)
        self._render()

    def _idle_size(self) -> tuple[int, int]:
        if self._dock == "bottom":
            return self.IDLE_H_W, self.IDLE_H_H
        return self.IDLE_V_W, self.IDLE_V_H

    def _dock_origin(self, dock: str, w: int, h: int) -> tuple[int, int]:
        sw = self.master.winfo_screenwidth()
        sh = self.master.winfo_screenheight()
        if dock == "left":
            return 16, max(16, (sh - h) // 2)
        if dock == "bottom":
            return max(16, (sw - w) // 2), max(16, sh - h - 56)
        return max(16, sw - w - 16), max(16, (sh - h) // 2)

    def snap_to_dock(self, dock: str, notify: bool = True) -> None:
        if dock not in ("left", "right", "bottom"):
            dock = "right"
        changed = dock != self._dock
        self._dock = dock
        if self._mode == "idle":
            w, h = self._idle_size()
        elif self._mode == "recording_long":
            w, h = self.LONG_W, self.LONG_H
        elif self._mode == "recording_short":
            w, h = self.REC_W, self.REC_H
        else:
            w, h = self.BUSY_W, self.BUSY_H
        x, y = self._dock_origin(dock, w, h)
        self.canvas.configure(width=w, height=h)
        self.win.geometry(f"{w}x{h}+{x}+{y}")
        self.win.update_idletasks()
        make_window_noactivate(self.win)
        self._render()
        if notify and changed:
            self._on_dock_changed(dock)

    def _menu_anchor(self) -> tuple[int, int, str]:
        if self._dock == "left":
            return self.win.winfo_x() + self.win.winfo_width(), self.win.winfo_y() + self.win.winfo_height() - 10, "right"
        if self._dock == "bottom":
            return self.win.winfo_x() + self.win.winfo_width() // 2, self.win.winfo_y(), "top"
        return self.win.winfo_x(), self.win.winfo_y() + self.win.winfo_height() - 10, "left"

    def _on_motion(self, event: tk.Event) -> None:
        if self._mode != "idle":
            self.tooltip.hide()
            return
        if self._dock == "bottom":
            hm = 3 <= event.x <= 57 and 4 <= event.y <= 44
            hb = 61 <= event.x <= 86 and 8 <= event.y <= 40
        else:
            hm = 4 <= event.x <= 44 and 3 <= event.y <= 57
            hb = 8 <= event.x <= 40 and 61 <= event.y <= 86
        if hm != self._hover_mic or hb != self._hover_menu:
            self._hover_mic = hm
            self._hover_menu = hb
            self._render()
        if hm and not self.menu.is_open:
            if self._dock == "left":
                ax, ay, side = self.win.winfo_x() + self.win.winfo_width(), self.win.winfo_y() + 30, "right"
            elif self._dock == "bottom":
                ax, ay, side = self.win.winfo_x() + 30, self.win.winfo_y(), "top"
            else:
                ax, ay, side = self.win.winfo_x(), self.win.winfo_y() + 30, "left"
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
            if self._dock == "bottom":
                self._press_zone = "menu" if event.x >= 59 else "mic"
            else:
                self._press_zone = "menu" if event.y >= 59 else "mic"
        elif self._mode == "recording_long":
            self._press_zone = "cancel" if event.x <= 42 else "done"
        elif self._mode == "recording_short":
            self._press_zone = "done"
        else:
            self._press_zone = "none"

    def _on_drag(self, event: tk.Event) -> None:
        if self._drag_origin is None or self._mode != "idle":
            return
        nx = event.x_root - self._drag_origin[0]
        ny = event.y_root - self._drag_origin[1]
        if abs(nx - self.win.winfo_x()) > 4 or abs(ny - self.win.winfo_y()) > 4:
            self._drag_moved = True
            self.menu.close()
        if self._drag_moved:
            self.win.geometry(f"+{nx}+{ny}")
            self.snap_overlay.show_and_highlight(event.x_root, event.y_root)

    def _on_release(self, event: tk.Event) -> None:
        moved = self._drag_moved
        zone = self._press_zone
        self._drag_origin = None
        self._drag_moved = False
        if moved:
            self.snap_overlay.hide()
            target_dock = self.snap_overlay.nearest_dock(event.x_root, event.y_root)
            self.snap_to_dock(target_dock, notify=True)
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
        ax, ay, side = self._menu_anchor()
        self.menu.show(ax, ay, side, self._on_build_menu_items())

    def _reposition_for_size(self, new_w: int, new_h: int) -> None:
        x, y = self._dock_origin(self._dock, new_w, new_h)
        self.win.geometry(f"{new_w}x{new_h}+{x}+{y}")
        self.canvas.configure(width=new_w, height=new_h)
        make_window_noactivate(self.win)

    def set_idle(self, dot_color: str = "#94A3B8") -> None:
        prev = self._mode
        self._mode = "idle"
        self._dot_color = dot_color
        if prev != "idle":
            w, h = self._idle_size()
            self._reposition_for_size(w, h)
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
            self._idle_photo = _make_idle_pill_image(self._dock, self._hover_mic, self._hover_menu, self._dot_color)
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
        self.snap_overlay.hide()
        self.tooltip.hide()
        self.menu.close()
        self.win.withdraw()

    def close(self) -> None:
        self.snap_overlay.close()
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
