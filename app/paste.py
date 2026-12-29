from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
HWND_TOPMOST = -1

VK_CONTROL = 0x11
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_MENU = 0x12
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_SHIFT = 0x10
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_V = 0x56

ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32
LONG_PTR = ctypes.c_int64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_int32


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalFree.restype = wintypes.HGLOBAL
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.OpenClipboard.restype = wintypes.BOOL
user32.CloseClipboard.argtypes = []
user32.CloseClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.argtypes = []
user32.EmptyClipboard.restype = wintypes.BOOL
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.GetClipboardSequenceNumber.argtypes = []
user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = wintypes.SHORT
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT

user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND

user32.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL

if ctypes.sizeof(ctypes.c_void_p) == 8:
    _GetWindowLong = user32.GetWindowLongPtrW
    _SetWindowLong = user32.SetWindowLongPtrW
else:
    _GetWindowLong = user32.GetWindowLongW
    _SetWindowLong = user32.SetWindowLongW
_GetWindowLong.argtypes = [wintypes.HWND, ctypes.c_int]
_GetWindowLong.restype = LONG_PTR
_SetWindowLong.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
_SetWindowLong.restype = LONG_PTR

_OWN_PID = os.getpid()


def get_window_hwnd(tk_window) -> int:
    """Resolve the real top-level Win32 HWND for a Tk/Toplevel window."""
    try:
        tk_window.update_idletasks()
        inner = int(tk_window.winfo_id())
        parent = user32.GetParent(inner)
        return int(parent) if parent else inner
    except Exception:
        return 0


def make_window_noactivate(tk_window) -> None:
    """Prevent clicking a floating pill/tooltip from stealing focus from Word or other apps."""
    hwnd = get_window_hwnd(tk_window)
    if not hwnd:
        return
    try:
        style = _GetWindowLong(hwnd, GWL_EXSTYLE)
        style = style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST
        _SetWindowLong(hwnd, GWL_EXSTYLE, style)
        user32.SetWindowPos(
            hwnd,
            wintypes.HWND(HWND_TOPMOST),
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
    except Exception:
        pass


def get_foreground_hwnd() -> int:
    hwnd = user32.GetForegroundWindow()
    return int(hwnd) if hwnd else 0


def get_hwnd_pid(hwnd: int) -> int:
    if not hwnd:
        return 0
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return int(pid.value)


def is_own_window(hwnd: int) -> bool:
    return bool(hwnd) and get_hwnd_pid(hwnd) == _OWN_PID


def is_valid_external_hwnd(hwnd: int) -> bool:
    if not hwnd or is_own_window(hwnd):
        return False
    return bool(user32.IsWindow(wintypes.HWND(hwnd)) and user32.IsWindowVisible(wintypes.HWND(hwnd)))


def restore_focus(target_hwnd: int) -> bool:
    """Return keyboard focus to the user's previous external window (e.g. Microsoft Word)."""
    if not is_valid_external_hwnd(target_hwnd):
        return False
    cur = get_foreground_hwnd()
    if cur == target_hwnd:
        return True
    cur_pid = wintypes.DWORD(0)
    tgt_pid = wintypes.DWORD(0)
    cur_tid = user32.GetWindowThreadProcessId(wintypes.HWND(cur), ctypes.byref(cur_pid)) if cur else 0
    tgt_tid = user32.GetWindowThreadProcessId(wintypes.HWND(target_hwnd), ctypes.byref(tgt_pid))
    my_tid = kernel32.GetCurrentThreadId()

    attached_cur = False
    attached_tgt = False
    try:
        if cur_tid and cur_tid != my_tid:
            attached_cur = bool(user32.AttachThreadInput(my_tid, cur_tid, True))
        if tgt_tid and tgt_tid != my_tid:
            attached_tgt = bool(user32.AttachThreadInput(my_tid, tgt_tid, True))
        ok = bool(user32.SetForegroundWindow(wintypes.HWND(target_hwnd)))
    finally:
        if attached_tgt:
            user32.AttachThreadInput(my_tid, tgt_tid, False)
        if attached_cur:
            user32.AttachThreadInput(my_tid, cur_tid, False)

    time.sleep(0.06)
    return ok or get_foreground_hwnd() == target_hwnd


def _open_clipboard(retries: int = 12, delay: float = 0.02) -> bool:
    for _ in range(retries):
        if user32.OpenClipboard(None):
            return True
        time.sleep(delay)
    return False


def get_clipboard_text() -> str | None:
    """Return current CF_UNICODETEXT string, or None if unavailable/non-text."""
    if not _open_clipboard():
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def set_clipboard_text(text: str) -> bool:
    """Write UTF-16LE Unicode text directly to Windows clipboard (Gujarati-safe)."""
    data = (text + "\0").encode("utf-16-le")
    if not _open_clipboard():
        return False
    hmem = None
    try:
        if not user32.EmptyClipboard():
            return False
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            return False
        try:
            ctypes.memmove(ptr, data, len(data))
        finally:
            kernel32.GlobalUnlock(hmem)
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            return False
        hmem = None  # Owned by OS once SetClipboardData succeeds
        return True
    finally:
        user32.CloseClipboard()


def _send_vk(vk: int, key_up: bool = False) -> None:
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.union.ki.wVk = vk
    inp.union.ki.wScan = user32.MapVirtualKeyW(vk, 0)
    inp.union.ki.dwFlags = KEYEVENTF_KEYUP if key_up else 0
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def _is_pressed(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _wait_and_clear_modifiers(timeout: float = 0.8) -> None:
    """Ensure Shift/Alt/Win/Ctrl are not held so Word/browsers receive clean Ctrl+V."""
    end = time.monotonic() + timeout
    mods = (
        VK_SHIFT,
        VK_LSHIFT,
        VK_RSHIFT,
        VK_MENU,
        VK_LMENU,
        VK_RMENU,
        VK_LWIN,
        VK_RWIN,
        VK_CONTROL,
        VK_LCONTROL,
        VK_RCONTROL,
    )
    while time.monotonic() < end:
        if not any(_is_pressed(vk) for vk in mods):
            return
        time.sleep(0.02)
    for vk in (VK_LSHIFT, VK_RSHIFT, VK_LMENU, VK_RMENU, VK_LWIN, VK_RWIN, VK_LCONTROL, VK_RCONTROL):
        if _is_pressed(vk):
            _send_vk(vk, key_up=True)
    time.sleep(0.04)


def send_ctrl_v() -> None:
    _wait_and_clear_modifiers(timeout=0.8)
    events = (
        (VK_CONTROL, False),
        (VK_V, False),
        (VK_V, True),
        (VK_CONTROL, True),
    )
    arr = (INPUT * len(events))()
    for i, (vk, is_up) in enumerate(events):
        arr[i].type = INPUT_KEYBOARD
        arr[i].union.ki.wVk = vk
        arr[i].union.ki.wScan = user32.MapVirtualKeyW(vk, 0)
        arr[i].union.ki.dwFlags = KEYEVENTF_KEYUP if is_up else 0
    user32.SendInput(len(events), arr, ctypes.sizeof(INPUT))


def paste_text_into_active_window(
    text: str,
    restore_clipboard: bool = True,
    target_hwnd: int | None = None,
) -> bool:
    """Paste Unicode Gujarati/English text cleanly at the cursor in Word or any app.

    If our own window currently has focus, focus is automatically returned to
    `target_hwnd` (the last external app the user was typing in) before Ctrl+V.
    """
    if not text:
        return False

    previous_text: str | None = None
    if restore_clipboard:
        previous_text = get_clipboard_text()

    if not set_clipboard_text(text):
        return False

    seq_after_set = user32.GetClipboardSequenceNumber()

    # If BookWrite Voice itself is focused, return focus to Word / chat / editor first!
    cur = get_foreground_hwnd()
    if target_hwnd and (not cur or is_own_window(cur)):
        restore_focus(target_hwnd)

    time.sleep(0.05)
    send_ctrl_v()

    if restore_clipboard and previous_text is not None:
        # Generous delay so Word / Chromium / Electron finish reading CF_UNICODETEXT
        time.sleep(0.45)
        if user32.GetClipboardSequenceNumber() == seq_after_set:
            set_clipboard_text(previous_text)
    return True
