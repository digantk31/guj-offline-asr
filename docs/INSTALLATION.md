# Installation & Offline Setup Guide (Windows)

## System Requirements

| Tier | OS | CPU | RAM | Free Disk | GPU |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Minimum** | Windows 10/11 (64-bit) | 4-core x64 | 4 GB (8 GB recommended with Word open) | 1.5 GB | None (CPU-only) |
| **Recommended** | Windows 11 (64-bit) | 6–8 core CPU (Ryzen 5/7, Core i5/i7) | 8–16 GB | 2 GB | None needed |

**Software prerequisites:**
- **Python 3.11–3.14 (64-bit)** from [python.org/downloads](https://www.python.org/downloads/) — check **"Add python.exe to PATH"** during installation.
- **One-time internet access** to download Python wheels (~250 MB) and open-source models (~797 MB). After setup completes, internet is never needed again.
- **Microphone** (any laptop mic or USB/headset mic).

---

## Option A — One-Click Setup (Recommended)

1. Place/clone the `BookWrite` folder anywhere (e.g., `D:\Project\BookWrite`).
2. Double-click **`Setup BookWrite Voice.bat`**.
   - Creates `.venv/`
   - Installs dependencies from `requirements.txt`
   - Downloads & verifies all 3 offline models into `models/`
   - Caches Shruti's native runtime DLL (telemetry disabled)
   - Runs `tests\smoke_test.py` in strict offline mode
3. Turn off Wi-Fi and double-click **`Start BookWrite Voice.bat`** to confirm everything works offline.

---

## Option B — Manual Setup (PowerShell)

```powershell
cd D:\Project\BookWrite

# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Download models + SHA-256 check + Shruti native runtime cache
$env:HF_HUB_DISABLE_TELEMETRY="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe setup_models.py

# 3. Verify offline
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"
.\.venv\Scripts\python.exe tests\smoke_test.py
```

---

## Moving BookWrite Voice to a Friend's PC (Offline-Friendly)

1. Copy the entire `BookWrite` folder (excluding `.venv/`, which is tied to your Windows Python path) — keeping `models/` saves re-downloading **797 MB**.
2. On the friend's PC, install **Python 3.11–3.14 (64-bit)**.
3. Double-click **`Setup BookWrite Voice.bat`**:
   - Existing files inside `models/` are skipped automatically (cached).
   - It creates a fresh `.venv/` and caches Shruti's native runtime binary.
4. *(Optional, for a 100% air-gapped PC)*: Also copy `%USERPROFILE%\.cache\huggingface\hub\models--Cactus-Compute--cactus` from the online PC to the same path on the target PC.

---

## Optional Hardening: Block Outbound Traffic in Windows Firewall

For maximum confidence when writing private manuscripts:

1. Press `Win`, type **`Windows Defender Firewall with Advanced Security`**, and open it.
2. Click **Outbound Rules** → **New Rule…**.
3. Choose **Program** → browse to `D:\Project\BookWrite\.venv\Scripts\pythonw.exe`.
4. Select **Block the connection** → check Domain, Private, and Public.
5. Name it **`BookWrite Voice — Offline Lock`** and click **Finish**.
6. Repeat for `.venv\Scripts\python.exe` if you also use the Debug launcher.

The app will continue dictating identically with zero outbound network permission.

---

## Microsoft Word Setup (Do Once)

1. **Font:** Set your document font to a **Unicode Gujarati font**:
   - `Nirmala UI` *(built into Windows 10/11)*
   - `Shruti` *(bundled with older Office / Windows Indic packs)*
   - `Noto Sans Gujarati` *(free from Google Fonts)*
   - Avoid legacy non-Unicode Gujarati fonts (e.g., Gopika / Terafont), which display garbled symbols.
2. **Do not use Word's built-in Dictate button** — it sends voice audio to Microsoft's cloud.
3. **Disable AutoSave / OneDrive** and save `.docx` files to a local folder not synced to cloud storage.
4. **Word Privacy:** `File → Options → Trust Center → Privacy Options` → turn off **Connected experiences**.
5. **Windows Clipboard:** `Settings → System → Clipboard` → turn off **Sync across devices** (and optionally **Clipboard history**).

---

## Upgrading & Uninstalling

- **Start on Windows sign-in (optional):** Press `Win + R` → type `shell:startup` → create a shortcut to `Start BookWrite Voice.bat` inside that folder.
- **Updating:** Replace updated `.py` / `.bat` files, then re-run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `tests\smoke_test.py`.
- **Uninstalling:** Quit the app (`pill menu → Quit`), remove any Startup shortcut and Firewall rule, and delete the `BookWrite` folder. (Optionally remove `%USERPROFILE%\.cache\huggingface\hub\models--Cactus-Compute--cactus`.)
