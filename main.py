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


def main() -> int:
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
