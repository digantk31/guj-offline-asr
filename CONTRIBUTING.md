# Contributing to guj-offline-asr (DFlow)

Thank you for helping improve offline Gujarati & English dictation!

## Setup

1. Clone the repository, stage `runtime\tinyasr\tinyasr.dll` (see [docs/INSTALLATION.md](docs/INSTALLATION.md#building-tinyasrdll-from-source)), and run **`Setup DFlow.bat`**.
2. Copy `config.example.json` to `config.json` only if you want custom local settings (`config.json` is git-ignored).

## Guidelines

- **Offline & privacy first:** Never introduce cloud endpoints, telemetry, analytics, or disk storage of voice audio or transcripts.
- **Keep the UI calm & non-technical:** Warm-white palette, English + Gujarati `?` explanations on preferences, zero clutter on Home.
- **Preserve Gujarati script fidelity:** Always insert text via `CF_UNICODETEXT` clipboard paste (never per-character key simulation).
- **Read [AGENTS.md](AGENTS.md)** before modifying `app/hotkeys.py`, `app/paste.py`, `app/punctuate.py`, `app/pill.py`, or `app/ui.py`.
- **Do not commit** `.venv/`, `models/`, `config.json`, `build/`, `dist/`, `installer/output/`, `runtime/`, or test `.wav` files.
- **Keep attributions current:** If you add or upgrade a third-party model, native binary, or Python dependency, update [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) (and `LICENSES/` if a new license text applies).

## Testing Your Changes

Run the offline smoke suite with network disabled:

```powershell
$env:HF_HUB_OFFLINE="1"; $env:TRANSFORMERS_OFFLINE="1"; $env:CACTUS_TELEMETRY="0"; $env:NEEDLE_TELEMETRY="0"; $env:DO_NOT_TRACK="1"
.\.venv\Scripts\python.exe tests\smoke_test.py
```

Also verify manually in **Microsoft Word** (with Wi-Fi off): all 3 engines (`Shruti`, `SraVaani 1.5`, `TinyASR`), pure Gujarati, pure English, mixed Gujlish with `?`, short hold (`L-Ctrl + L-Shift`), Long Session (`2× tap` → `Done`), and Cancel (`Esc` / `✕`).
