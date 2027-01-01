from __future__ import annotations

import ctypes
import sys

# Enforce strict offline & zero-telemetry BEFORE importing any model/hub package.
from app.config import APP_NAME, enforce_offline_env

enforce_offline_env()


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _acquire_single_instance_mutex():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.CreateMutexW(None, False, "Local\\DFlowOfflineMutex")
    if not handle:
        return None, True
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return handle, False
    return handle, True


def _run_self_test() -> int:
    """Headless offline self-test used to verify frozen builds (no GUI loop, no internet)."""
    from pathlib import Path

    import numpy as np

    from app.audio import resolve_effective_mic
    from app.config import MODELS_DIR, PUNCT_DIR, SHRUTI_DIR, SRAVAANI_DIR, TINYASR_DIR
    from app.engines import ShrutiEngine, SraVaaniEngine, TinyASREngine
    from app.paste import GWL_EXSTYLE, WS_EX_NOACTIVATE, get_window_hwnd
    from app.punctuate import OfflinePunctuator
    from app.ui import DFlowApp

    out_lines: list[str] = [
        f"APP_NAME={APP_NAME}",
        f"MODELS_DIR={MODELS_DIR}",
        f"SRAVAANI_EXISTS={SRAVAANI_DIR.exists()}",
        f"SHRUTI_EXISTS={SHRUTI_DIR.exists()}",
        f"TINYASR_EXISTS={TINYASR_DIR.exists()}",
        f"PUNCT_EXISTS={PUNCT_DIR.exists()}",
    ]

    _, mic_label, is_auto = resolve_effective_mic(None, None)
    out_lines.append(f"MIC_AUTO={is_auto}:{mic_label}")

    s = ShrutiEngine()
    s.load()
    _ = s.transcribe(np.zeros(16000, dtype=np.float32))
    s.close()
    out_lines.append("SHRUTI_FROZEN_OK")

    v = SraVaaniEngine(num_threads=2)
    v.load()
    _ = v.transcribe(np.zeros(16000, dtype=np.float32))
    v.close()
    out_lines.append("SRAVAANI_FROZEN_OK")

    t = TinyASREngine(num_threads=2)
    t.load()
    _ = t.transcribe(np.zeros(16000, dtype=np.float32))
    t_info = f"v{t.version}:{','.join(t.languages)}"
    t.close()
    out_lines.append(f"TINYASR_FROZEN_OK={t_info}")

    p = OfflinePunctuator(num_threads=2)
    p.load()
    res = p.punctuate("તો તમે શું કરો છો હું મજા કરું છું hello what are you doing")
    assert "?" in res and "." in res and "Hello" in res, f"Bad punct: {res!r}"
    p.close()
    out_lines.append(f"PUNCT_FROZEN_OK={res}")

    app = DFlowApp()
    app.root.update()
    hwnd = get_window_hwnd(app.pill.win)
    noact = bool(ctypes.WinDLL("user32").GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_NOACTIVATE)
    assert noact, "Pill missing WS_EX_NOACTIVATE"
    app.quit_app()
    out_lines.append("UI_FROZEN_OK")

    report = "\n".join(out_lines)
    for arg in sys.argv[1:]:
        if arg.startswith("--report="):
            Path(arg.split("=", 1)[1]).write_text(report, encoding="utf-8")
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return _run_self_test()

    _enable_dpi_awareness()
    _mutex, is_first = _acquire_single_instance_mutex()
    if not is_first:
        try:
            ctypes.windll.user32.MessageBoxW(
                None,
                f"{APP_NAME} is already running.\nLook for the floating mic pill or system tray icon.",
                APP_NAME,
                0x40,
            )
        except Exception:
            pass
        return 0

    from app.ui import DFlowApp

    app = DFlowApp()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
