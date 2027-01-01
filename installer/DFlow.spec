# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for DFlow (Windows x64, --onedir, no console)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

datas = []
binaries = []
hiddenimports = [
    "pynput.keyboard._win32",
    "pynput.mouse._win32",
    "pystray._win32",
    "PIL._tkinter_finder",
    "tkinter",
    "tkinter.ttk",
    "tkinter.font",
    "tkinter.messagebox",
    "sounddevice",
    "_sounddevice_data",
    "numpy",
]

for pkg in ("sherpa_onnx", "onnxruntime", "tokenizers", "cactus"):
    p_datas, p_bins, p_hidden = collect_all(pkg)
    datas += p_datas
    binaries += p_bins
    hiddenimports += p_hidden

datas += collect_data_files("_sounddevice_data")

icon_path = ROOT / "assets" / "icon.ico"
if icon_path.exists():
    datas.append((str(icon_path), "assets"))

cactus_dll = ROOT / "runtime" / "cactus" / "libcactus.dll"
if cactus_dll.exists():
    datas.append((str(cactus_dll), "runtime/cactus"))

tinyasr_dll = ROOT / "runtime" / "tinyasr" / "tinyasr.dll"
if tinyasr_dll.exists():
    datas.append((str(tinyasr_dll), "runtime/tinyasr"))

hiddenimports += collect_submodules("cactus.agent")

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=list(set(hiddenimports)),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "torch",
        "torchaudio",
        "torchvision",
        "tensorflow",
        "scipy",
        "pandas",
        "matplotlib",
        "pytest",
        "IPython",
        "jupyter",
        "needle",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="DFlow",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(icon_path) if icon_path.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="DFlow",
)
