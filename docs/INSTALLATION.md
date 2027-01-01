# Installation & Offline Setup Guide — guj-offline-asr (`DFlow`, Windows)

## System Requirements

| Tier | OS | CPU | RAM | Free Disk | GPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Minimum** | Windows 10/11 (64-bit) | 4-core x64 | 4 GB (8 GB recommended with Word open) | 1.5 GB | None (CPU-only) |
| **Recommended** | Windows 11 (64-bit) | 6–8 core CPU (Ryzen 5/7, Core i5/i7) | 8–16 GB | 2 GB | None needed |

---

## Option 0 — Standalone Windows Installer (Recommended for Writers)

Download **`DFlow-Setup-1.1.0-Offline.exe`** (~727 MB) from **[GitHub Release `v1.1.0`](https://github.com/digantk31/guj-offline-asr/releases/tag/v1.1.0)** (or use your local build at `installer\output\DFlow-Setup-1.1.0-Offline.exe`).
*(If the repository is private, invite your friend as a collaborator or share the `.exe` directly via USB / Drive.)*

- **No Python, no pip, no internet, and no admin/UAC prompt.**
- Installs per-user into `%LOCALAPPDATA%\Programs\DFlow`.
- Bundles all 4 offline models (`Shruti`, `SraVaani 1.5`, `TinyASR`, `Horizon Punctuation`) + native runtimes (`libcactus.dll`, `tinyasr.dll`, `sherpa-onnx`, `onnxruntime`, PortAudio).
- Stores preferences in `%LOCALAPPDATA%\DFlow\config.json` (preserved across upgrades).
- Adds Start Menu shortcut, optional **Desktop shortcut**, optional **Start on Windows sign-in** (Low-RAM Standby), and clean removal via **Windows Settings → Installed apps**.

> **SmartScreen note:** Because the `.exe` is an unsigned open-source build, Windows SmartScreen may show *"Windows protected your PC"* on first run — click **More info → Run anyway**.

### Rebuilding the Installer Yourself
Requires **Inno Setup 6** (`winget install JRSoftware.InnoSetup`) and **PyInstaller** inside `.venv`:

```powershell
# Full offline installer (includes all models)
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version 1.1.0

# Slim installer (excludes models/ folder)
powershell -ExecutionPolicy Bypass -File installer\build_installer.ps1 -Version 1.1.0 -Slim
```

---

## Option A — One-Click Source Setup (Developers)

1. Install **Python 3.11–3.14 (64-bit)** with **"Add python.exe to PATH"** checked.
2. Double-click **`Setup DFlow.bat`** (creates `.venv`, installs dependencies, downloads ~840 MB models, caches Shruti's native runtime DLL, and runs `tests\smoke_test.py`).
3. Turn off Wi-Fi and double-click **`Start DFlow.bat`**.

---

## Option B — Manual Setup (PowerShell)

```powershell
git clone https://github.com/digantk31/guj-offline-asr.git
cd guj-offline-asr
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

$env:HF_HUB_DISABLE_TELEMETRY="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe setup_models.py

$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"
.\.venv\Scripts\python.exe tests\smoke_test.py
```

---

## Optional Hardening: Block Outbound Traffic in Windows Firewall

1. Open **`Windows Defender Firewall with Advanced Security`**.
2. Click **Outbound Rules** → **New Rule…** → **Program**.
3. Browse to `%LOCALAPPDATA%\Programs\DFlow\DFlow.exe` (or `.venv\Scripts\pythonw.exe` for source runs).
4. Choose **Block the connection** → check Domain, Private, and Public → name it **`DFlow — Offline Lock`**.

---

## Microsoft Word Setup (Do Once)

1. Use a **Unicode Gujarati font**: **`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**.
2. Do **not** use Word's built-in **Dictate** button (sends audio to Microsoft's cloud).
3. Turn **OFF** Word **AutoSave / OneDrive** and save `.docx` files locally.
4. In Word → `File → Options → Trust Center → Privacy Options`, turn off **Connected experiences**.
5. In Windows `Settings → System → Clipboard`, turn **OFF** **Sync across devices**.

---

## Upgrading, Offline PC Transfer & Uninstalling

- **Upgrading:** Run the newer `DFlow-Setup-<version>-Offline.exe` right over the existing installation. Your settings in `%LOCALAPPDATA%\DFlow\config.json` are preserved automatically.
- **Icon cache note:** If you rebuild an installer with the *exact same filename* and Windows Explorer shows the old icon, press **`F5`** or run `ie4uinit.exe -show`.
- **Air-gapped PC transfer:** Copy `DFlow-Setup-1.1.0-Offline.exe` onto a USB drive — no internet connection or Python installation is ever required on the target machine.
- **Uninstalling:** Quit DFlow (`pill ⋯ menu → Quit DFlow`), then remove **DFlow** from **Windows Settings → Apps → Installed apps** (and optionally delete `%LOCALAPPDATA%\DFlow` to remove preferences).
