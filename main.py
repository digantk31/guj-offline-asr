from __future__ import annotations

import ctypes
import sys

# Enforce strict offline & zero-telemetry BEFORE importing any model/hub package.
from app.config import enforce_offline_env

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
    handle = kernel32.CreateMutexW(None, False, "Local\\BookWriteVoiceOfflineMutex")
    if not handle:
        return None, True
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return handle, False
    return handle, True


def _run_self_test() -> int:
    """Headless offline self-test used to verify frozen builds (no GUI loop, no internet)."""
    import ctypes
    from pathlib import Path
    import numpy as np

    from app.config import MODELS_DIR, SHRUTI_DIR, SRAVAANI_DIR, PUNCT_DIR
    from app.engines import ShrutiEngine, SraVaaniEngine
    from app.paste import GWL_EXSTYLE, WS_EX_NOACTIVATE, get_window_hwnd
    from app.punctuate import OfflinePunctuator
    from app.ui import BookWriteApp

    out_lines: list[str] = []
    out_lines.append(f"MODELS_DIR={MODELS_DIR}")
    out_lines.append(f"SRAVAANI_EXISTS={SRAVAANI_DIR.exists()}")
    out_lines.append(f"SHRUTI_EXISTS={SHRUTI_DIR.exists()}")
    out_lines.append(f"PUNCT_EXISTS={PUNCT_DIR.exists()}")

    # 1. Verify ShrutiEngine offline via bundled libcactus.dll
    s = ShrutiEngine()
    s.load()
    _ = s.transcribe(np.zeros(16000, dtype=np.float32))
    s.close()
    out_lines.append("SHRUTI_FROZEN_OK")

    # 2. Verify SraVaaniEngine offline via sherpa-onnx
    v = SraVaaniEngine(num_threads=2)
    v.load()
    _ = v.transcribe(np.zeros(16000, dtype=np.float32))
    v.close()
    out_lines.append("SRAVAANI_FROZEN_OK")

    # 3. Verify OfflinePunctuator offline via onnxruntime + tokenizers
    p = OfflinePunctuator(num_threads=2)
    p.load()
    res = p.punctuate("તો તમે શું કરો છો હું મજા કરું છું hello what are you doing")
    assert "?" in res and "." in res and "Hello" in res, f"Bad punct: {res!r}"
    p.close()
    out_lines.append(f"PUNCT_FROZEN_OK={res}")

    # 4. Verify GUI + WS_EX_NOACTIVATE pill construction and clean quit
    app = BookWriteApp()
    app.root.update()
    hwnd = get_window_hwnd(app.pill.win)
    noact = bool(ctypes.WinDLL("user32").GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_NOACTIVATE)
    assert noact, "Pill missing WS_EX_NOACTIVATE"
    app.quit_app()
    out_lines.append("UI_FROZEN_OK")

    report = "\n".join(out_lines)
    # Write report only if explicitly passed --report=<path> (never logs user speech!)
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
                "BookWrite Voice is already running.\nLook for the floating pill or system tray icon.",
                "BookWrite Voice",
                0x40,
            )
        except Exception:
            pass
        return 0

    from app.ui import BookWriteApp

    app = BookWriteApp()
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
