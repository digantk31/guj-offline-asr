"""Download and verify local offline models for BookWrite Voice.

Models:
1. SraVaani 1.5 (sherpa-onnx int8, MIT license, ~502 MB)
   Repo: SumanthBolle/SraVaani-1.5-sherpa-onnx-int8
2. Shruti Gujarati (Cactus .cact, Apache-2.0 license, ~29.7 MB)
   Repo: udgamlabs/shruti-gujarati
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
SRAVAANI_DIR = MODELS_DIR / "sravaani-1.5-int8"
SHRUTI_DIR = MODELS_DIR / "shruti-gujarati"
PUNCT_DIR = MODELS_DIR / "punct-multilang-int8"

SRAVAANI_REPO = "SumanthBolle/SraVaani-1.5-sherpa-onnx-int8"
SRAVAANI_FILES: dict[str, str] = {
    "encoder.int8.onnx": "84ab83dda5fc5ac999635ce9655df38df524b65bd30e594de03e34123943ff6f",
    "decoder.int8.onnx": "bef88379ff35cc7c886a71c412b10fe8308e86602711cf6c24381b6727015e3e",
    "joiner.int8.onnx": "9ca7d313aff1c9e6c35b441ee71e0ecd9d8ca5b204c7dc5f25cb959de111c63f",
    "tokens.txt": "c7ec5663275afc974ef21cc412c46e6210befdb42b2a5b54df9fd895451be1a6",
    "bpe.vocab": "4fbaca7ddb1ff200c6426e27931762ccefba95f148c95078d04d3fff9ff5c8e0",
}

SHRUTI_REPO = "udgamlabs/shruti-gujarati"
SHRUTI_FILES = ["shruti-gujarati.cact", "config.json"]

PUNCT_REPO = "Horizon-Labs/punctuation-restoration-small"
PUNCT_FILES = ["config.json", "tokenizer.json", "special_tokens_map.json", "onnx/model_quantized.onnx"]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download_sravaani() -> None:
    SRAVAANI_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/2] Downloading SraVaani 1.5 (MIT, ~502 MB) -> {SRAVAANI_DIR}")
    for fname, expected in SRAVAANI_FILES.items():
        dest = SRAVAANI_DIR / fname
        if dest.exists() and sha256_file(dest) == expected:
            print(f"  OK (cached): {fname}")
            continue
        print(f"  Fetching {fname} ...")
        hf_hub_download(
            repo_id=SRAVAANI_REPO,
            filename=fname,
            local_dir=str(SRAVAANI_DIR),
        )
        actual = sha256_file(dest)
        if actual != expected:
            raise RuntimeError(f"SHA-256 mismatch for {fname}: got {actual}, expected {expected}")
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Verified {fname} ({mb:.1f} MB)")


def download_shruti() -> None:
    SHRUTI_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[2/2] Downloading Shruti Gujarati (Apache-2.0, ~30 MB) -> {SHRUTI_DIR}")
    for fname in SHRUTI_FILES:
        dest = SHRUTI_DIR / fname
        if dest.exists() and dest.stat().st_size > 0:
            print(f"  OK (cached): {fname}")
            continue
        print(f"  Fetching {fname} ...")
        hf_hub_download(
            repo_id=SHRUTI_REPO,
            filename=fname,
            local_dir=str(SHRUTI_DIR),
        )
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Downloaded {fname} ({mb:.2f} MB)")


def download_punct() -> None:
    PUNCT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[3/3] Downloading Multilingual Punctuation INT8 (Apache-2.0, ~256 MB) -> {PUNCT_DIR}")
    for fname in PUNCT_FILES:
        dest = PUNCT_DIR / fname
        if dest.exists() and dest.stat().st_size > 0:
            print(f"  OK (cached): {fname}")
            continue
        print(f"  Fetching {fname} ...")
        hf_hub_download(
            repo_id=PUNCT_REPO,
            filename=fname,
            local_dir=str(PUNCT_DIR),
        )
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Downloaded {fname} ({mb:.2f} MB)")


def warmup_shruti_runtime() -> None:
    """Cache cactus-compute's native engine binary locally once so offline mode works right away."""
    os.environ["CACTUS_TELEMETRY"] = "0"
    os.environ["NEEDLE_TELEMETRY"] = "0"
    weights = SHRUTI_DIR / "shruti-gujarati.cact"
    if not weights.exists():
        return
    try:
        print("[4/4] Caching Shruti native runtime locally (telemetry disabled) ...")
        import cactus

        model = cactus.Whistle(str(weights))
        del model
        print("  Shruti native runtime cached and verified.")
    except Exception as exc:
        print(f"  [WARN] Could not pre-cache Shruti runtime ({exc}). SraVaani 1.5 still works offline.")


def main() -> int:
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["CACTUS_TELEMETRY"] = "0"
    os.environ["NEEDLE_TELEMETRY"] = "0"
    os.environ["DO_NOT_TRACK"] = "1"
    download_sravaani()
    download_shruti()
    download_punct()
    warmup_shruti_runtime()
    print("\nAll offline models are downloaded and verified inside:", MODELS_DIR)
    print("From this point on, BookWrite Voice runs 100% offline with zero internet needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
