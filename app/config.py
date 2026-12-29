from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

IS_FROZEN = bool(getattr(sys, "frozen", False))
if IS_FROZEN:
    BASE_DIR = Path(sys.executable).resolve().parent
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "BookWriteVoice"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    DATA_DIR = BASE_DIR

MODELS_DIR = BASE_DIR / "models"
CONFIG_PATH = DATA_DIR / "config.json"

SRAVAANI_DIR = MODELS_DIR / "sravaani-1.5-int8"
SHRUTI_DIR = MODELS_DIR / "shruti-gujarati"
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
    "lctrl+lshift": "L-Ctrl + L-Shift  (Hold / +X / 2×)",
    "right_ctrl": "Right Ctrl  (Hold / Push-to-Talk)",
    "right_alt": "Right Alt  (Hold / Push-to-Talk)",
    "lctrl+lalt": "L-Ctrl + L-Alt  (Hold / +X / 2×)",
    "ctrl+alt+z": "Ctrl + Alt + Z",
    "scroll_lock": "Scroll Lock",
    "pause": "Pause / Break",
}

HOTKEY_SHORT: dict[str, str] = {
    "lctrl+lshift": "L-Ctrl + L-Shift",
    "right_ctrl": "Right Ctrl",
    "right_alt": "Right Alt",
    "lctrl+lalt": "L-Ctrl + L-Alt",
    "ctrl+alt+z": "Ctrl + Alt + Z",
    "scroll_lock": "Scroll Lock",
    "pause": "Pause",
}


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


@dataclass
class AppConfig:
    engine: str = "shruti"  # "shruti" | "sravaani"
    hotkey: str = "lctrl+lshift"
    mode: str = "hybrid"  # "hybrid" | "push_to_talk" | "toggle"
    mic_device: int | None = None  # None = system default
    append_space: bool = True
    restore_clipboard: bool = True
    live_paste_long_session: bool = False  # False = paste full text cleanly on Done
    auto_punctuate: bool = True  # Offline Gujarati + English punctuation & casing (. , ? : -)
    low_ram_standby: bool = True  # Unload model when idle; wake automatically on hotkey
    idle_unload_seconds: int = 120  # 2 minutes idle -> release model RAM
    keep_session_history: bool = False  # RAM-only, never written to disk
    auto_paste: bool = True
    show_pill: bool = True
    pill_x: int | None = None
    pill_y: int | None = None
    num_threads: int = 4
    hotwords: list[str] = field(default_factory=list)
    hotwords_score: float = 1.5
    max_record_seconds: int = 3600  # Long sessions run cleanly via rolling pause chunking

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
        if cfg.engine not in ("sravaani", "shruti"):
            cfg.engine = "shruti"
        if cfg.mode not in ("hybrid", "push_to_talk", "toggle"):
            cfg.mode = "hybrid"
        if cfg.hotkey not in HOTKEY_PRESETS:
            cfg.hotkey = "lctrl+lshift"
        if cfg.max_record_seconds < 300:
            cfg.max_record_seconds = 3600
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
