# Third-Party Notices & Attributions — DFlow (`guj-offline-asr`)

DFlow's own application code is licensed under the **[MIT License](LICENSE)**
(`Copyright (c) 2026 digantk31`). All third-party models, native libraries, and
Python packages retain their own licenses and copyright notices listed below.

> **Not legal advice:** This document records open-source compliance metadata,
> required attributions, modification notices, and trademark disclaimers.

---

## 1. Third-Party Speech & NLP Models

*Models are not stored in the git repository (downloaded via `setup_models.py`).
Offline Windows installers redistribute them under their original licenses.*

| Component | Upstream Source | License | Attribution / Notes |
| :--- | :--- | :--- | :--- |
| **Shruti Gujarati** | [`udgamlabs/shruti-gujarati`](https://huggingface.co/udgamlabs/shruti-gujarati) | [Apache-2.0](LICENSES/Apache-2.0.txt) | © Udgam Labs. Unmodified `.cact` model weights. |
| **SraVaani 1.5** (INT8 ONNX) | [`ARTPARK-IISc/SraVaani-1.5`](https://huggingface.co/ARTPARK-IISc/SraVaani-1.5) via [`SumanthBolle/SraVaani-1.5-sherpa-onnx-int8`](https://huggingface.co/SumanthBolle/SraVaani-1.5-sherpa-onnx-int8) | MIT | © ARTPARK-IISc (SPIRE Lab) / Sumanth Bolle. Unmodified INT8 ONNX export. |
| **TinyASR (`gu-bn-pa-si-or-as` + `tinypar`)** | [`TelegramMessenger/TinyASR`](https://huggingface.co/TelegramMessenger/TinyASR) / [`dkaraush/tinyasr`](https://github.com/dkaraush/tinyasr) | [Apache-2.0](LICENSES/Apache-2.0.txt) | © Telegram / dkaraush. Upstream notes models were trained primarily on [ESPnet YODAS v3](https://huggingface.co/datasets/espnet/yodas3) (**CC BY 3.0**). |
| **Silero VAD** (`silero_vad.onnx`) | [`snakers4/silero-vad`](https://github.com/snakers4/silero-vad) *(bundled via `TelegramMessenger/TinyASR`)* | MIT | © Silero Team. Unmodified ONNX voice activity detector. |
| **Multilingual Punctuation** (INT8 ONNX) | [`Horizon-Labs/punctuation-restoration-small`](https://huggingface.co/Horizon-Labs/punctuation-restoration-small) | [Apache-2.0](LICENSES/Apache-2.0.txt) | © Horizon Labs. Unmodified INT8 ONNX weights & tokenizer. |

---

## 2. Native Runtime Libraries & Modifications (Apache-2.0 Sec. 4)

| Component | Upstream Source | License | Modifications |
| :--- | :--- | :--- | :--- |
| **`tinyasr.dll`** (C API v10) | [`dkaraush/tinyasr`](https://github.com/dkaraush/tinyasr) | [Apache-2.0](LICENSES/Apache-2.0.txt) | **Modified build configuration:** changed `crate-type = ["rlib", "staticlib"]` to `["rlib", "cdylib"]` in `Cargo.toml` to compile a Windows dynamic library (`tinyasr.dll`). No source-code changes to recognition logic. |
| **`libcactus.dll`** (`cactus-compute` 4.4.3) | [`cactus-compute`](https://pypi.org/project/cactus-compute/) | [Apache-2.0](LICENSES/Apache-2.0.txt) | Unmodified prebuilt DLL staged into the Windows bundle. |
| **PortAudio** (via `sounddevice`) | [`PortAudio`](https://www.portaudio.com/) | MIT | Unmodified binaries bundled by `_sounddevice_data`. |

---

## 3. Key Python Dependencies Bundled in Windows Releases

| Package | Version | License | Upstream |
| :--- | :--- | :--- | :--- |
| `pynput` | 1.8.2 | [LGPL-3.0](LICENSES/LGPL-3.0.txt) | https://github.com/moses-palmer/pynput |
| `pystray` | 0.19.5 | [LGPL-3.0](LICENSES/LGPL-3.0.txt) | https://github.com/moses-palmer/pystray |
| `sherpa-onnx` / `sherpa-onnx-core` | 2.0.4 | [Apache-2.0](LICENSES/Apache-2.0.txt) | https://github.com/k2-fsa/sherpa-onnx |
| `tokenizers` | 0.23.3 | [Apache-2.0](LICENSES/Apache-2.0.txt) | https://github.com/huggingface/tokenizers |
| `huggingface_hub` | 2.9.0 | [Apache-2.0](LICENSES/Apache-2.0.txt) | https://github.com/huggingface/huggingface_hub |
| `onnxruntime` | 1.32.0 | MIT | https://github.com/microsoft/onnxruntime |
| `sounddevice` | 0.5.6 | MIT | https://github.com/spatialaudio/python-sounddevice |
| `pydantic` | 2.14.4 | MIT | https://github.com/pydantic/pydantic |
| `numpy` | 2.6.0 | BSD-3-Clause (with 0BSD / MIT / CC0-1.0 components) | https://github.com/numpy/numpy |
| `pyperclip` | 1.11.0 | BSD-3-Clause | https://github.com/asweigart/pyperclip |
| `Pillow` | 13.0.0 | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow |

**LGPL-3.0 Notice (`pynput`, `pystray`):** Both packages are included **unmodified** under the GNU Lesser General Public License v3.0 (see [`LICENSES/LGPL-3.0.txt`](LICENSES/LGPL-3.0.txt)). DFlow itself is open-source at https://github.com/digantk31/guj-offline-asr so users can inspect, modify, rebuild, or substitute those libraries at any time.

*(Transitive Python packages installed via `pip` retain their own licenses inside their respective `.dist-info` directories in `_internal/`.)*

---

## 4. Trademark & Non-Affiliation Notice

- **DFlow** is an independent, free, open-source community project. It is **not affiliated with, sponsored by, or endorsed by**:
  - **Microsoft Corporation** (*Microsoft Word*, *Windows*, *OneDrive* are trademarks of Microsoft Corporation, referenced solely to describe compatibility).
  - **Wispr** (*Wispr Flow* is referenced solely as a general UX inspiration).
  - **Telegram Messenger Inc.** (upstream publisher of the Apache-2.0 `TinyASR` models).
  - **ARTPARK-IISc**, **Udgam Labs**, **Horizon Labs**, **Cactus Compute**, or **Silero Team**.
- The DFlow **D-Wave Monogram** icon (`installer/make_icon.py` → `assets/icon.ico`) is original artwork created for this repository.

---

## 5. License Texts

- Project code: [`LICENSE`](LICENSE) (MIT)
- Apache License 2.0: [`LICENSES/Apache-2.0.txt`](LICENSES/Apache-2.0.txt)
- GNU LGPL v3.0: [`LICENSES/LGPL-3.0.txt`](LICENSES/LGPL-3.0.txt)
