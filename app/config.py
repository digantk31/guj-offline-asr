from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "DFlow"
APP_VERSION = "1.1.0"
APP_TAGLINE = "Offline Gujarati & English Voice"

IS_FROZEN = bool(getattr(sys, "frozen", False))
if IS_FROZEN:
    BASE_DIR = Path(sys.executable).resolve().parent
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "DFlow"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    DATA_DIR = BASE_DIR

MODELS_DIR = BASE_DIR / "models"
CONFIG_PATH = DATA_DIR / "config.json"

SRAVAANI_DIR = MODELS_DIR / "sravaani-1.5-int8"
SHRUTI_DIR = MODELS_DIR / "shruti-gujarati"
TINYASR_DIR = MODELS_DIR / "tinyasr-gu"
PUNCT_DIR = MODELS_DIR / "punct-multilang-int8"


def _find_bundled_asset(rel_path: str) -> Path | None:
    candidates = [BASE_DIR / rel_path]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.insert(0, Path(meipass) / rel_path)
    candidates.append(BASE_DIR / "_internal" / rel_path)
    for p in candidates:
        if p.exists():
            return p
    return None


APP_ICON_PATH = _find_bundled_asset("assets/icon.ico")

HOTKEY_PRESETS: dict[str, str] = {
    "lctrl+lshift": "Left Ctrl + Left Shift (Recommended)",
    "right_ctrl": "Right Ctrl (Hold to speak)",
    "right_alt": "Right Alt (Hold to speak)",
}

HOTKEY_SHORT: dict[str, str] = {
    "lctrl+lshift": "L-Ctrl + L-Shift",
    "right_ctrl": "Right Ctrl",
    "right_alt": "Right Alt",
}

VALID_DOCKS = ("left", "right", "bottom")


def enforce_offline_env() -> None:
    """Block telemetry and force local-only model/runtime loading."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["CACTUS_TELEMETRY"] = "0"
    os.environ["NEEDLE_TELEMETRY"] = "0"
    os.environ["DO_NOT_TRACK"] = "1"
    bundled_cactus = _find_bundled_asset("runtime/cactus/libcactus.dll")
    if bundled_cactus is not None:
        os.environ.setdefault("CACTUS_LIB_PATH", str(bundled_cactus))
    bundled_tinyasr = _find_bundled_asset("runtime/tinyasr/tinyasr.dll")
    if bundled_tinyasr is not None:
        os.environ.setdefault("TINYASR_LIB_PATH", str(bundled_tinyasr))


@dataclass
class AppConfig:
    engine: str = "shruti"  # "shruti" | "sravaani" | "tinyasr"
    hotkey: str = "lctrl+lshift"
    mode: str = "hybrid"  # "hybrid" | "push_to_talk" | "toggle"
    mic_device: int | None = None  # None = Auto-detect
    mic_device_name: str | None = None  # Remembered friendly name across USB/BT reconnects
    append_space: bool = True  # Core behavior (always ON)
    restore_clipboard: bool = True  # Core behavior (always ON)
    auto_paste: bool = True  # Core behavior (always ON)
    live_paste_long_session: bool = False  # False = paste full paragraph cleanly on Done
    auto_punctuate: bool = True  # Offline Gujarati + English punctuation & casing (. , ? : -)
    low_ram_standby: bool = True  # Unload models after idle; wake in parallel on hotkey
    idle_unload_seconds: int = 600  # 10 minutes idle -> release model RAM
    keep_session_history: bool = True  # RAM-only, shown on Home, wiped on quit
    show_pill: bool = True
    pill_dock: str = "right"  # "left" | "right" | "bottom"
    pill_x: int | None = None
    pill_y: int | None = None
    num_threads: int = 4
    hotwords: list[str] = field(default_factory=list)  # Advanced config.json option (hidden from UI)
    hotwords_score: float = 1.5
    max_record_seconds: int = 3600

    def to_dict(self) -> dict:
        return asdict(self)


def load_config() -> AppConfig:
    if not CONFIG_PATH.exists():
        cfg = AppConfig()
        save_config(cfg)
        return cfg
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        valid = {k: v for k, v in raw.items() if k in AppConfig.__dataclass_fields__}
        cfg = AppConfig(**valid)
        if cfg.engine not in ("sravaani", "shruti", "tinyasr"):
            cfg.engine = "shruti"
        if cfg.hotkey not in HOTKEY_PRESETS:
            cfg.hotkey = "lctrl+lshift"
        cfg.mode = "hybrid" if cfg.hotkey == "lctrl+lshift" else "push_to_talk"
        if cfg.pill_dock not in VALID_DOCKS:
            cfg.pill_dock = "right"
        if cfg.max_record_seconds < 300:
            cfg.max_record_seconds = 3600
        # Core UX invariants: always paste at cursor, add trailing space, restore user's clipboard
        cfg.auto_paste = True
        cfg.append_space = True
        cfg.restore_clipboard = True
        return cfg
    except Exception:
        return AppConfig()


def save_config(cfg: AppConfig) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(CONFIG_PATH)
