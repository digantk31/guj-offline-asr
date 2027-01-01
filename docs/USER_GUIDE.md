# Writer's User Guide — guj-offline-asr (`DFlow`)

A simple daily handbook for using **DFlow** (`guj-offline-asr`) with **Microsoft Word** — 100% offline.

---

## Daily Workflow

1. Download **`DFlow-Setup-1.1.0-Offline.exe`** (~727 MB) from **[Release `v1.1.0`](https://github.com/digantk31/guj-offline-asr/releases/tag/v1.1.0)**, install once, and launch **DFlow** from the Desktop shortcut (or `Start DFlow.bat` when running from source).
   - A single clean **floating mic pill** appears docked on the edge of your screen (slate dot = **Low-RAM Standby**, ~0% CPU).
2. Click inside **Microsoft Word**, pick a Unicode Gujarati font (**`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**), and place your cursor.
3. Speak naturally:
   - **Short sentence / line:** **Hold `Left Ctrl + Left Shift`** → speak → **release**. Punctuated text pastes straight at your cursor!
   - **Long paragraph / chapter:** **Double-tap `Left Ctrl + Left Shift`** *(or click the floating **mic pill**)*. Keep speaking as long as you like (up to 60 min). Click **`Done`** (or tap `Left Ctrl + Left Shift`) when finished.
   - **Made a mistake / interrupted?** Press **`Esc`** or click **`✕`** on the pill to cancel without pasting.

> **Dock the pill your way:** Drag the mic pill to snap cleanly to the **Left edge**, **Right edge**, or **Bottom center** (it flips horizontal at the bottom!).

---

## Floating Pill Menu (Click `⋯` or Right-Click the Pill)

| Item | What It Does |
| :--- | :--- |
| **Hide for 1 hour** | Hides the pill and unloads models for 60 minutes (auto-returns afterwards, or restore from the system tray). |
| **Settings** | Opens the warm-white Settings screen (Engine, Microphone, Shortcut, 5 simple toggles with English + ગુજરાતી **`?`** popups). |
| **Microphone ▸** | **`Auto-detect`** (automatically picks connected Bluetooth/USB/wired headsets!) + manual list + live **`Mic in use:`** footer. |
| **Speech engine ▸** | Switch instantly between **Shruti** (fast Gujlish), **SraVaani 1.5** (pure Gujarati), and **TinyASR** (lightweight with built-in punctuation). |
| **Transcript history** | Opens **Home → Today's Dictations** (RAM-only, cleared on exit). |
| **Paste last transcript** | Re-pastes your previous dictation directly at your cursor without losing focus. |
| **Quit DFlow** | Exits cleanly (mic, pill, hotkeys, and tray icon). |

*(Clicking the **`X`** button on the main window hides it back to the floating pill so it stays ready while you write.)*

---

## Which Speech Engine Should I Choose?

| Use Case | Best Engine | Why |
| :--- | :--- | :--- |
| **Mixed Gujarati + English ("Gujlish")** or everyday drafting | **Shruti** *(28.4 MB)* | Ultra-fast on any laptop; writes English words in English letters (e.g., *"meeting માટે laptop લઈને આવજો"*). |
| **Pure formal / literary Gujarati** novels & articles | **SraVaani 1.5** *(479.4 MB)* | Larger Indian-language model trained for formal Gujarati prose + optional `hotwords`. |
| **Lowest RAM + built-in punctuation** *(experimental A/B)* | **TinyASR** *(43.7 MB)* | Telegram's INT4 Zapformer (~48 MB unloaded / ~97 MB loaded). Skips the ~340 MB external punctuator and includes `tinypar` paragraph breaks. Test with your voice for numbers (`10:30`) and noisy rooms. |

---

## The 5 Settings Toggles

Click the **`?`** circle beside any toggle in **Settings** to read a plain explanation in both **English and ગુજરાતી**:

1. **Auto punctuation & English casing** *(ON)* — adds `.`, `,`, `?`, `:`, `-` and capitalizes `I` / sentence starts for Shruti & SraVaani 1.5 *(TinyASR uses built-in punctuation to save ~340 MB RAM)*.
2. **Show floating mic pill** *(ON)* — shows/hides the floating mic button.
3. **Session history (RAM only)** *(ON)* — shows Today's Dictations on Home; wiped automatically on quit.
4. **Low-RAM standby** *(ON)* — unloads models after 10 min idle; wakes in parallel the instant you speak.
5. **Live paste on pause** *(OFF)* — OFF pastes the whole paragraph cleanly on `Done`; ON pastes after every pause.

*(Core behaviors — paste at cursor, trailing space, and preserving your clipboard — are always ON automatically.)*

---

## Troubleshooting

| Symptom | Fix |
| :--- | :--- |
| **Wrong mic selected / flat waveform** | Open pill `⋯` menu → **Microphone** and check **`Mic in use:`** (or click **Refresh** in Settings). |
| **Boxes or garbled Gujarati in Word** | Switch Word's font to **`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**. |
| **First dictation after 10 min idle takes ~1 s** | Normal — Low-RAM Standby wakes both models in parallel while you speak. Turn off **Low-RAM standby** for zero cold delay. |
| **Pill disappeared** | Right-click **DFlow** in the Windows system tray (`^` near clock) → **Show Floating Pill**. |
| **TinyASR miswrites numbers (e.g., `10:30`) or drops words in noisy rooms** | Expected trade-off of a compact INT4 model. Switch to **Shruti** (mixed Gujlish) or **SraVaani 1.5** (formal Gujarati / hotwords). |
| **SmartScreen prompt on install** | Unsigned community build — click **More info → Run anyway**. |
