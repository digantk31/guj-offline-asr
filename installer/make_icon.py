"""Generate a crisp multi-resolution Windows icon (assets/icon.ico) for BookWrite Voice."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_ICON = ROOT / "assets" / "icon.ico"


def render_icon(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = int(size * 0.05)
    radius = int(size * 0.24)
    # Outer border + deep slate rounded square
    d.rounded_rectangle((pad, pad, size - pad, size - pad), radius=radius, fill="#2E3646")
    in_pad = pad + int(size * 0.025)
    d.rounded_rectangle((in_pad, in_pad, size - in_pad, size - in_pad), radius=int(size * 0.22), fill="#161A22")

    # Subtle glowing ring accent
    cx, cy = size // 2, size // 2
    stroke = max(4, int(size * 0.052))

    # Microphone capsule (warm white)
    mw = int(size * 0.115)
    mt = int(size * 0.21)
    mb = int(size * 0.54)
    d.rounded_rectangle((cx - mw, mt, cx + mw, mb), radius=mw, fill="#F8FAFC")

    # Cradle arc (mint teal)
    aw = int(size * 0.215)
    at = int(size * 0.34)
    ab = int(size * 0.65)
    d.arc((cx - aw, at, cx + aw, ab), start=0, end=180, fill="#5EEAD4", width=stroke)

    # Stem + base (mint teal)
    stem_top = int(size * 0.63)
    stem_bot = int(size * 0.77)
    d.line((cx, stem_top, cx, stem_bot), fill="#5EEAD4", width=stroke)
    bw = int(size * 0.135)
    d.line((cx - bw, stem_bot, cx + bw, stem_bot), fill="#5EEAD4", width=stroke)

    # Small amber corner status dot (echoes the floating capsule dot)
    dot_r = int(size * 0.072)
    dx = int(size * 0.74)
    dy = int(size * 0.25)
    d.ellipse((dx - dot_r - 6, dy - dot_r - 6, dx + dot_r + 6, dy + dot_r + 6), fill="#161A22")
    d.ellipse((dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r), fill="#F59E0B")

    return img


def main() -> None:
    OUT_ICON.parent.mkdir(parents=True, exist_ok=True)
    base = render_icon(512)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    base.save(OUT_ICON, format="ICO", sizes=sizes)
    print(f"Generated {OUT_ICON} ({OUT_ICON.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
