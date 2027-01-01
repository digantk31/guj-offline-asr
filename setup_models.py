"""Download and verify local offline models for DFlow (guj-offline-asr).

Models:
1. SraVaani 1.5 (sherpa-onnx int8, MIT license, ~502 MB)
   Repo: SumanthBolle/SraVaani-1.5-sherpa-onnx-int8
2. Shruti Gujarati (Cactus .cact, Apache-2.0 license, ~29.7 MB)
   Repo: udgamlabs/shruti-gujarati
"""

from __future__ import annotations

import gzip
import hashlib
import os
import shutil
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
SRAVAANI_DIR = MODELS_DIR / "sravaani-1.5-int8"
SHRUTI_DIR = MODELS_DIR / "shruti-gujarati"
TINYASR_DIR = MODELS_DIR / "tinyasr-gu"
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
SHRUTI_FILES: dict[str, str] = {
    "shruti-gujarati.cact": "23fd52c8edb36b24383c70b82d6dd21bfa7b070ca1606b15510e75bbf3822e1f",
    "config.json": "ed460254030017fd61f81e7d751e47503eea4d13d7d95d55e6161313112cf34a",
}

PUNCT_REPO = "Horizon-Labs/punctuation-restoration-small"
PUNCT_FILES: dict[str, str] = {
    "config.json": "b55927e786501482731accad4cd375b5cb0fe91366619b8dd27b6239302cdd51",
    "tokenizer.json": "f34b44a6dc8a0eef651bfa10e8325057530152606a69d9c3b6ae02efb1558f0a",
    "special_tokens_map.json": "baec30ea10906f16adb8c18af7a34023002c1746542612b8b41c9f09e1351351",
    "onnx/model_quantized.onnx": "5679870be92c7fa47c9be9b2872fac389ef28d43d2c33f35e1315b93a82f4ace",
}

TINYASR_REPO = "TelegramMessenger/TinyASR"
TINYASR_FILES: list[tuple[str, str, str]] = [
    ("models/gu-bn-pa-si-or-as.tzf.gz", "gu-bn-pa-si-or-as.tzf", "51e11a0bd0b8f4d5ca1f5fd30211fb9f5f06e9de6a19a7a14af079e7c96bbab1"),
    ("models/silero_vad.onnx.gz", "silero_vad.onnx", "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"),
    ("models/tinypar.tpar.gz", "tinypar.tpar", "0a1d94dd4580a67ba3a38946ff66681e2640bf02e411604410a12b6103896ac9"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download_sravaani() -> None:
    SRAVAANI_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/5] Downloading SraVaani 1.5 (MIT, ~502 MB) -> {SRAVAANI_DIR}")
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
    print(f"[2/5] Downloading Shruti Gujarati (Apache-2.0, ~30 MB) -> {SHRUTI_DIR}")
    for fname, expected in SHRUTI_FILES.items():
        dest = SHRUTI_DIR / fname
        if dest.exists() and sha256_file(dest) == expected:
            print(f"  OK (cached): {fname}")
            continue
        print(f"  Fetching {fname} ...")
        hf_hub_download(
            repo_id=SHRUTI_REPO,
            filename=fname,
            local_dir=str(SHRUTI_DIR),
        )
        actual = sha256_file(dest)
        if actual != expected:
            raise RuntimeError(f"SHA-256 mismatch for {fname}: got {actual}, expected {expected}")
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Verified {fname} ({mb:.2f} MB)")


def download_punct() -> None:
    PUNCT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[3/5] Downloading Multilingual Punctuation INT8 (Apache-2.0, ~289 MB) -> {PUNCT_DIR}")
    for fname, expected in PUNCT_FILES.items():
        dest = PUNCT_DIR / fname
        if dest.exists() and sha256_file(dest) == expected:
            print(f"  OK (cached): {fname}")
            continue
        print(f"  Fetching {fname} ...")
        hf_hub_download(
            repo_id=PUNCT_REPO,
            filename=fname,
            local_dir=str(PUNCT_DIR),
        )
        actual = sha256_file(dest)
        if actual != expected:
            raise RuntimeError(f"SHA-256 mismatch for {fname}: got {actual}, expected {expected}")
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Verified {fname} ({mb:.2f} MB)")


def download_tinyasr() -> None:
    TINYASR_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[4/5] Downloading Telegram TinyASR Gujarati pack (Apache-2.0, ~39 MB gz) -> {TINYASR_DIR}")
    for remote_gz, local_name, expected in TINYASR_FILES:
        dest = TINYASR_DIR / local_name
        if dest.exists() and sha256_file(dest) == expected:
            print(f"  OK (cached): {local_name}")
            continue
        print(f"  Fetching {remote_gz} ...")
        gz_path = Path(
            hf_hub_download(
                repo_id=TINYASR_REPO,
                filename=remote_gz,
                local_dir=str(TINYASR_DIR / "_gz"),
            )
        )
        tmp = dest.with_suffix(dest.suffix + ".tmp")
        with gzip.open(gz_path, "rb") as fin, tmp.open("wb") as fout:
            shutil.copyfileobj(fin, fout)
        actual = sha256_file(tmp)
        if actual != expected:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"SHA-256 mismatch for {local_name}: got {actual}, expected {expected}")
        tmp.replace(dest)
        mb = dest.stat().st_size / (1024 * 1024)
        print(f"  Verified {local_name} ({mb:.2f} MB)")
    gz_dir = TINYASR_DIR / "_gz"
    if gz_dir.exists():
        shutil.rmtree(gz_dir, ignore_errors=True)


def warmup_shruti_runtime() -> None:
    """Cache cactus-compute's native engine binary locally once so offline mode works right away."""
    os.environ["CACTUS_TELEMETRY"] = "0"
    os.environ["NEEDLE_TELEMETRY"] = "0"
    weights = SHRUTI_DIR / "shruti-gujarati.cact"
    if not weights.exists():
        return
    try:
        print("[5/5] Caching Shruti native runtime locally (telemetry disabled) ...")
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
    download_tinyasr()
    warmup_shruti_runtime()
    print("\nAll offline models are downloaded and verified inside:", MODELS_DIR)
    print("From this point on, DFlow runs 100% offline with zero internet needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
