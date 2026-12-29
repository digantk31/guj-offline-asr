"""Generate a crisp multi-resolution Windows icon (assets/icon.ico) for DFlow.

Brand mark: Option A — D-Wave Monogram (charcoal squircle with white + emerald
rounded voice-wave bars sculpted into a geometric 'D' flowing forward).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_ICON = ROOT / "assets" / "icon.ico"


def render_icon(size: int = 512) -> Image.Image:
    s = 1024  # Always render at 1024px then downsample for razor-sharp anti-aliasing
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = int(s * 0.05)
    d.rounded_rectangle((pad, pad, s - pad, s - pad), radius=int(s * 0.23), fill="#3F3F46")
    d.rounded_rectangle((pad + 8, pad + 8, s - pad - 8, s - pad - 8), radius=int(s * 0.22), fill="#18181B")

    # Subtle top sheen for modern depth
    sheen = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sheen)
    top_y = pad + 8
    half_y = s // 2
    for y in range(top_y, half_y):
        alpha = int(22 * (1.0 - (y - top_y) / (half_y - top_y)))
        sd.line((pad + 40, y, s - pad - 40, y), fill=(255, 255, 255, alpha))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((pad + 8, pad + 8, s - pad - 8, s - pad - 8), radius=int(s * 0.22), fill=255)
    img.paste(Image.alpha_composite(img, sheen), (0, 0), mask)

    # 5 rounded bars forming a bold geometric 'D' sound wave
    d = ImageDraw.Draw(img)
    cy = s // 2
    bw = int(s * 0.088)
    gap = int(s * 0.132)
    start_x = int(s * 0.24)
    specs = [
        (0, int(s * 0.54), "#FFFFFF"),
        (1, int(s * 0.50), "#FFFFFF"),
        (2, int(s * 0.44), "#34D399"),
        (3, int(s * 0.33), "#10B981"),
        (4, int(s * 0.18), "#10B981"),
    ]
    for i, h, col in specs:
        cx = start_x + i * gap
        d.rounded_rectangle((cx - bw // 2, cy - h // 2, cx + bw // 2, cy + h // 2), radius=bw // 2, fill=col)

    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT_ICON.parent.mkdir(parents=True, exist_ok=True)
    base = render_icon(512)
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    base.save(OUT_ICON, format="ICO", sizes=sizes)
    print(f"Generated {OUT_ICON} ({OUT_ICON.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
