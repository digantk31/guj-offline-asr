# Writer's User Guide — guj-offline-asr

A simple daily handbook for using **BookWrite Voice** (`guj-offline-asr`) with **Microsoft Word** (100% offline).

---

## Daily Workflow

1. Double-click **`Start BookWrite Voice.bat`**.
   - A small vertical **floating capsule** appears on the right edge of your screen.
   - It sits in **Low-RAM Standby** (slate dot, mic closed, ~0% CPU) until you speak.
2. Open **Microsoft Word**, pick a Unicode Gujarati font (**`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**), and click where you want to write.
3. Speak naturally:
   - **Quick sentence / line:** **Hold `Left Ctrl + Left Shift`** → speak → **release**. Punctuated text pastes right at your cursor!
   - **Long paragraph / chapter:** Press **`Left Ctrl + Left Shift + X`** *(or **double-tap `Left Ctrl + Left Shift`**, or click the **mic pill**)*. Keep speaking as long as you like (up to 60 min); pauses transcribe silently in the background. Click **`Done`** (or tap `Left Ctrl + Left Shift`) when finished.
   - **Made a mistake / interrupted?** Press **`Esc`** or click **`✕`** on the pill to cancel without pasting.

> **Tip:** You can drag the floating capsule anywhere on your screen — it remembers its position!

---

## Floating Pill Menu (Click the Bottom Circle Button or Right-Click)

| Item | What It Does |
| :--- | :--- |
| **Hide for 1 hour** | Hides the pill, pauses shortcuts, and unloads models for 60 minutes (auto-returns afterwards, or restore from the system tray icon). |
| **Settings** | Opens the full window (engine, shortcut, mic, custom words, toggles, scratchpad). |
| **Microphone ▸** | Switch headsets/mics live with a checkmark on the active device. |
| **Speech engine ▸** | Switch instantly between **Shruti Gujarati** and **SraVaani 1.5**. |
| **Transcript history** | Opens the **RAM-only** history tab (automatically cleared when you quit). |
| **Paste last transcript** | Re-pastes your previous dictation directly at your cursor without losing focus. |
| **Quit** | Exits the entire app cleanly (mic, pill, hotkeys, and tray icon). |

*(Clicking the **`X`** button on the Settings window hides it back to the floating pill so it stays ready while you write.)*

---

## Which Speech Engine Should I Choose?

| Use Case | Best Engine | Why |
| :--- | :--- | :--- |
| **Mixed Gujarati + English ("Gujlish")** or everyday drafting | **Shruti Gujarati** *(28 MB)* | Ultra-fast on any laptop; writes English words in English letters (e.g., *"meeting માટે laptop લઈને આવજો"*). |
| **Pure formal / literary Gujarati** or novels with specific names | **SraVaani 1.5** *(479 MB)* | Larger Indian-language model; supports **Custom Words (hotwords)** for character names and places. |
| **Pure English passages** | Either works well | Both pair with offline auto-punctuation and English capitalization (`I`, sentence starts, `I'm`). |

### Using Custom Words (Hotwords)
In **Settings → Custom Words**, type comma-separated character names, village names, or book terms (e.g., `કાંતિભાઈ, અમદાવાદ, BookWrite`), then click **`Apply Words`**. This boosts recognition accuracy when using **SraVaani 1.5**.

---

## Tips for Best Accuracy

- **Use a decent headset mic** in a quiet room (laptop built-in mics pick up fan/room echo).
- **Pause briefly between sentences** in Long Session mode — the background worker splits cleanly at pauses.
- **Check your auto-punctuation toggle:** Leave **`Auto punctuation (. , ? : -) & English casing`** ON for polished `.`, `,`, `?` output. Uncheck it if you prefer raw unpunctuated text.
- **Proofread light edits:** Small offline models can occasionally confuse similar-sounding Gujarati words (e.g., `ઉછીની` vs `ઓછીની`) or add an extra word in noisy rooms — speaking clearly a few sentences at a time keeps edits fast.

---

## Troubleshooting

| Symptom | Fix |
| :--- | :--- |
| **Mic bar stays flat while speaking** | Open pill menu → **Microphone** (or Settings → **Refresh Mics**) and pick your headset mic instead of `System Default`. |
| **Text displays as boxes or garbled letters in Word** | Switch Word's font to **`Nirmala UI`**, **`Shruti`**, or **`Noto Sans Gujarati`**. |
| **First dictation after 2 min idle feels slightly delayed** | Normal — Low-RAM Standby wakes the model while the mic records immediately (Shruti ~0.3s, SraVaani ~2s, Punctuator ~2.6s). Uncheck **Low-RAM standby** if you prefer keeping models loaded constantly. |
| **Pill disappeared** | Check the Windows system tray (`^` arrow near the clock) → right-click **BookWrite Voice** → **Show Floating Pill**, or relaunch `Start BookWrite Voice.bat`. |
| **App won't start / shows error** | Double-click **`Start BookWrite Voice (Debug).bat`** to view the console message. |
| **Windows Smart App Control blocks Shruti** | Switch to **SraVaani 1.5** (pure ONNX via `sherpa-onnx`, zero dynamic C downloads). |
| **Claude Desktop / Notepad menus pop up** | Make sure Shortcut is set to **`L-Ctrl + L-Shift`** (no `Alt` key!). |
