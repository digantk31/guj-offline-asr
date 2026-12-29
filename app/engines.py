from __future__ import annotations

import os
import tempfile
import threading
import wave
from pathlib import Path
from typing import Iterable

import numpy as np

from .audio import SAMPLE_RATE, split_audio_for_asr
from .config import SHRUTI_DIR, SRAVAANI_DIR

ENGINE_META: dict[str, dict[str, str]] = {
    "sravaani": {
        "label": "SraVaani 1.5 (Recommended — Gujarati + English, MIT)",
        "short": "SraVaani 1.5",
        "detail": "~458M INT8 FastConformer TDT • Best for literary/formal Gujarati, English & mixed speech • Supports custom hotwords",
    },
    "shruti": {
        "label": "Shruti Gujarati (Ultra-fast — Gujlish & English, Apache-2.0)",
        "short": "Shruti",
        "detail": "~56M (~30 MB) • Fastest on any CPU • Keeps English words in English letters inside Gujarati sentences",
    },
}


def _check_sravaani_files() -> list[str]:
    needed = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
    return [f for f in needed if not (SRAVAANI_DIR / f).exists()]


def _check_shruti_files() -> list[str]:
    needed = ("shruti-gujarati.cact",)
    return [f for f in needed if not (SHRUTI_DIR / f).exists()]


def get_engine_availability() -> dict[str, tuple[bool, str]]:
    out: dict[str, tuple[bool, str]] = {}
    miss_s = _check_sravaani_files()
    out["sravaani"] = (len(miss_s) == 0, "Ready offline" if not miss_s else f"Missing: {', '.join(miss_s)}")
    miss_g = _check_shruti_files()
    out["shruti"] = (len(miss_g) == 0, "Ready offline" if not miss_g else f"Missing: {', '.join(miss_g)}")
    return out


class SraVaaniEngine:
    """Offline ARTPARK-IISc SraVaani-1.5 INT8 runner via sherpa-onnx (zero temp files)."""

    def __init__(self, num_threads: int = 4, hotwords: list[str] | None = None, hotwords_score: float = 1.5) -> None:
        self._num_threads = max(1, int(num_threads))
        self._hotwords = [w.strip() for w in (hotwords or []) if w.strip()]
        self._hotwords_score = float(hotwords_score)
        self._recognizer = None
        self._hotwords_file: Path | None = None
        self._lock = threading.Lock()

    def load(self) -> None:
        import sherpa_onnx

        missing = _check_sravaani_files()
        if missing:
            raise FileNotFoundError(
                f"SraVaani 1.5 model files missing in {SRAVAANI_DIR}: {', '.join(missing)}. "
                "Run setup_models.py once while online."
            )

        bpe_vocab = SRAVAANI_DIR / "bpe.vocab"
        use_hotwords = bool(self._hotwords) and bpe_vocab.exists()

        kwargs: dict = dict(
            encoder=str(SRAVAANI_DIR / "encoder.int8.onnx"),
            decoder=str(SRAVAANI_DIR / "decoder.int8.onnx"),
            joiner=str(SRAVAANI_DIR / "joiner.int8.onnx"),
            tokens=str(SRAVAANI_DIR / "tokens.txt"),
            num_threads=self._num_threads,
            sample_rate=SAMPLE_RATE,
            feature_dim=128,
            provider="cpu",
            model_type="nemo_transducer",
            decoding_method="greedy_search",
        )

        if use_hotwords:
            tmp = tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                suffix=".txt",
                prefix="bw_hw_",
                delete=False,
            )
            try:
                tmp.write("\n".join(self._hotwords) + "\n")
            finally:
                tmp.close()
            self._hotwords_file = Path(tmp.name)
            kwargs.update(
                decoding_method="modified_beam_search",
                max_active_paths=4,
                modeling_unit="bpe",
                bpe_vocab=str(bpe_vocab),
                hotwords_file=str(self._hotwords_file),
                hotwords_score=self._hotwords_score,
            )

        with self._lock:
            self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(**kwargs)

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size == 0:
            return ""
        with self._lock:
            if self._recognizer is None:
                self.load()
            rec = self._recognizer
            chunks = split_audio_for_asr(audio, sr=SAMPLE_RATE, max_chunk_sec=18.0, min_chunk_sec=8.0)
            parts: list[str] = []
            for chunk in chunks:
                if chunk.size < int(0.15 * SAMPLE_RATE):
                    continue
                samples = np.ascontiguousarray(chunk, dtype=np.float32)
                stream = rec.create_stream()
                stream.accept_waveform(SAMPLE_RATE, samples)
                rec.decode_stream(stream)
                txt = stream.result.text.strip()
                if txt:
                    parts.append(txt)
            return " ".join(parts).strip()

    def close(self) -> None:
        with self._lock:
            self._recognizer = None
            if self._hotwords_file and self._hotwords_file.exists():
                try:
                    self._hotwords_file.unlink()
                except OSError:
                    pass
                self._hotwords_file = None


class ShrutiEngine:
    """Offline Udgam Labs Shruti Gujarati runner via cactus-compute / cactus-needle."""

    def __init__(self, keywords: list[str] | None = None) -> None:
        self._keywords = [w.strip() for w in (keywords or []) if w.strip()]
        self._model = None
        self._backend = ""
        self._lock = threading.Lock()

    def load(self) -> None:
        os.environ["CACTUS_TELEMETRY"] = "0"
        os.environ["NEEDLE_TELEMETRY"] = "0"

        missing = _check_shruti_files()
        if missing:
            raise FileNotFoundError(
                f"Shruti Gujarati model missing in {SHRUTI_DIR}: {', '.join(missing)}. "
                "Run setup_models.py once while online."
            )

        weights = str(SHRUTI_DIR / "shruti-gujarati.cact")
        # Prefer cactus-compute (Cactus 4.x) if installed, fall back to cactus-needle
        errors: list[str] = []
        for mod_name in ("cactus", "needle"):
            try:
                mod = __import__(mod_name)
                whistle_cls = getattr(mod, "Whistle")
                model = whistle_cls(weights)
                with self._lock:
                    self._model = model
                    self._backend = mod_name
                return
            except Exception as exc:
                errors.append(f"{mod_name}: {exc}")
        raise RuntimeError("Could not load Shruti Gujarati engine (" + " | ".join(errors) + ")")

    def _run_chunk(self, chunk: np.ndarray) -> str:
        samples = np.ascontiguousarray(np.clip(chunk, -1.0, 1.0), dtype=np.float32)
        kwargs: dict = {}
        if self._keywords:
            kwargs["keywords"] = self._keywords
        try:
            res = self._model.transcribe(samples, **kwargs)
        except TypeError:
            res = self._model.transcribe(samples)
        except Exception:
            # Fallback if a backend only accepts a WAV file path
            fd, tmp_wav = tempfile.mkstemp(suffix=".wav", prefix="bw_shruti_")
            os.close(fd)
            try:
                pcm16 = (samples * 32767.0).astype("<i2")
                with wave.open(tmp_wav, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(SAMPLE_RATE)
                    wf.writeframes(pcm16.tobytes())
                res = self._model.transcribe(tmp_wav)
            finally:
                try:
                    os.unlink(tmp_wav)
                except OSError:
                    pass
        if isinstance(res, dict):
            return str(res.get("text", "")).strip()
        return str(res).strip()

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size == 0:
            return ""
        with self._lock:
            if self._model is None:
                self.load()
            chunks = split_audio_for_asr(audio, sr=SAMPLE_RATE, max_chunk_sec=22.0, min_chunk_sec=10.0)
            parts: list[str] = []
            for chunk in chunks:
                if chunk.size < int(0.15 * SAMPLE_RATE):
                    continue
                txt = self._run_chunk(chunk)
                if txt:
                    parts.append(txt)
            return " ".join(parts).strip()

    def close(self) -> None:
        with self._lock:
            self._model = None


def build_engine(
    name: str,
    num_threads: int = 4,
    hotwords: Iterable[str] | None = None,
    hotwords_score: float = 1.5,
):
    hw = [w.strip() for w in (hotwords or []) if w.strip()]
    if name == "shruti":
        return ShrutiEngine(keywords=hw)
    return SraVaaniEngine(num_threads=num_threads, hotwords=hw, hotwords_score=hotwords_score)
