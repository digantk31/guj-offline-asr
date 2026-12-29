# Contributing to guj-offline-asr (BookWrite Voice)

Thank you for helping improve offline Gujarati & English dictation!

## Setup

1. Clone the repository and run **`Setup BookWrite Voice.bat`** (or follow [docs/INSTALLATION.md](docs/INSTALLATION.md)).
2. Copy `config.example.json` to `config.json` only if you want custom local settings (`config.json` is git-ignored).

## Guidelines

- **Offline & privacy first:** Never introduce cloud endpoints, telemetry, analytics, or disk storage of voice audio or transcripts.
- **Preserve Gujarati script fidelity:** All text insertion must use `CF_UNICODETEXT` clipboard paste (never per-character key simulation).
- **Read [AGENTS.md](AGENTS.md)** before modifying `app/hotkeys.py`, `app/paste.py`, `app/punctuate.py`, or `app/ui.py` — it lists key invariants and known gotchas.
- **Do not commit** `.venv/`, `models/`, `config.json`, or test `.wav` files.

## Testing Your Changes

Run the offline smoke suite with network disabled at the library level:

```powershell
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe tests\smoke_test.py
```

Also do a quick manual check in **Microsoft Word** (with Wi-Fi off) covering:
1. Pure Gujarati sentence
2. Pure English sentence
3. Mixed Gujarati–English ("Gujlish") sentence with a question mark
4. Short hold (`Left Ctrl + Left Shift`) and Long Session (`Left Ctrl + Left Shift + X` → `Done`)
5. Cancel (`Esc` / `✕`) verifying nothing is pasted
