from __future__ import annotations

import ctypes
import json
import os
import tempfile
import threading
import wave
from pathlib import Path
from typing import Iterable

import numpy as np

from .audio import SAMPLE_RATE, split_audio_for_asr
from .config import SHRUTI_DIR, SRAVAANI_DIR, TINYASR_DIR, _find_bundled_asset

ENGINE_META: dict[str, dict[str, str]] = {
    "shruti": {
        "label": "Shruti",
        "short": "Shruti",
        "badge": "Fast · Gujlish",
        "detail": "Ultra-fast on any laptop. Best for Gujarati + English mixed sentences.",
    },
    "sravaani": {
        "label": "SraVaani 1.5",
        "short": "SraVaani 1.5",
        "badge": "Accurate · Pure Gujarati",
        "detail": "Best for formal Gujarati books, stories, and pure English passages.",
    },
    "tinyasr": {
        "label": "TinyASR",
        "short": "TinyASR",
        "badge": "Tiny · Built-in Punct",
        "detail": "Telegram INT4 Zapformer (~39 MB). Built-in punctuation & paragraphs.",
    },
}


def _check_sravaani_files() -> list[str]:
    needed = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
    return [f for f in needed if not (SRAVAANI_DIR / f).exists()]


def _check_shruti_files() -> list[str]:
    needed = ("shruti-gujarati.cact",)
    return [f for f in needed if not (SHRUTI_DIR / f).exists()]


def _find_tinyasr_dll() -> Path | None:
    env_path = os.environ.get("TINYASR_LIB_PATH")
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p
    return _find_bundled_asset("runtime/tinyasr/tinyasr.dll")


def _check_tinyasr_files() -> list[str]:
    missing: list[str] = []
    if _find_tinyasr_dll() is None:
        missing.append("tinyasr.dll")
    for fname in ("gu-bn-pa-si-or-as.tzf", "silero_vad.onnx"):
        if not (TINYASR_DIR / fname).exists():
            missing.append(fname)
    return missing


def get_engine_availability() -> dict[str, tuple[bool, str]]:
    out: dict[str, tuple[bool, str]] = {}
    miss_s = _check_sravaani_files()
    out["sravaani"] = (len(miss_s) == 0, "Ready offline" if not miss_s else f"Missing: {', '.join(miss_s)}")
    miss_g = _check_shruti_files()
    out["shruti"] = (len(miss_g) == 0, "Ready offline" if not miss_g else f"Missing: {', '.join(miss_g)}")
    miss_t = _check_tinyasr_files()
    out["tinyasr"] = (len(miss_t) == 0, "Ready offline" if not miss_t else f"Missing: {', '.join(miss_t)}")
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
                prefix="dflow_hw_",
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

        try:
            with self._lock:
                self._recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(**kwargs)
        except Exception:
            if self._hotwords_file and self._hotwords_file.exists():
                try:
                    self._hotwords_file.unlink()
                except OSError:
                    pass
                self._hotwords_file = None
            raise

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
            fd, tmp_wav = tempfile.mkstemp(suffix=".wav", prefix="dflow_shruti_")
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


def _join_tinyasr_words(words: list[dict]) -> str:
    parts: list[str] = []
    for w in words:
        txt = str(w.get("text", ""))
        if not txt:
            continue
        if not parts or w.get("join", False) or txt.startswith("\n"):
            parts.append(txt)
        else:
            prev = parts[-1]
            if prev.endswith("\n"):
                parts.append(txt)
            else:
                parts.append(" " + txt)
    return "".join(parts).strip()


class TinyASREngine:
    """Offline Telegram TinyASR INT4 Zapformer runner via bundled tinyasr.dll (C API).

    Includes built-in punctuation, capitalization, Silero VAD, optional context biasing
    (hotwords), and optional tinypar paragraph formatting — zero temp WAV files.
    """

    has_builtin_punct: bool = True

    def __init__(
        self,
        num_threads: int = 4,
        hotwords: list[str] | None = None,
        hotwords_score: float = 1.5,
        lang: str = "gu",
        beam: int = 4,
    ) -> None:
        self._num_threads = max(1, int(num_threads))
        self._hotwords = [w.strip() for w in (hotwords or []) if w.strip()]
        self._hotwords_score = float(hotwords_score)
        self._lang = lang
        self._beam = max(1, int(beam))
        self._lib = None
        self._models = None
        self._lock = threading.Lock()
        self.version: int = 0
        self.languages: list[str] = []

    def _bind_api(self, lib: ctypes.CDLL) -> None:
        lib.tinyasr_version.argtypes = []
        lib.tinyasr_version.restype = ctypes.c_uint32
        lib.tinyasr_load_file.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t]
        lib.tinyasr_load_file.restype = ctypes.c_void_p
        lib.tinyasr_set_para_file.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t]
        lib.tinyasr_set_para_file.restype = ctypes.c_int32
        lib.tinyasr_free.argtypes = [ctypes.c_void_p]
        lib.tinyasr_free.restype = None
        lib.tinyasr_set_threads.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.tinyasr_set_threads.restype = None
        lib.tinyasr_lang_count.argtypes = [ctypes.c_void_p]
        lib.tinyasr_lang_count.restype = ctypes.c_uint32
        lib.tinyasr_lang.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.tinyasr_lang.restype = ctypes.c_char_p
        lib.tinyasr_file_new.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint32,
            ctypes.c_char_p,
            ctypes.c_size_t,
        ]
        lib.tinyasr_file_new.restype = ctypes.c_void_p
        lib.tinyasr_file_set_context.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_float,
        ]
        lib.tinyasr_file_set_context.restype = None
        lib.tinyasr_file_push.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float), ctypes.c_size_t]
        lib.tinyasr_file_push.restype = None
        lib.tinyasr_file_finish.argtypes = [ctypes.c_void_p]
        lib.tinyasr_file_finish.restype = None
        lib.tinyasr_file_next.argtypes = [ctypes.c_void_p]
        lib.tinyasr_file_next.restype = ctypes.c_char_p
        lib.tinyasr_file_free.argtypes = [ctypes.c_void_p]
        lib.tinyasr_file_free.restype = None

    def load(self) -> None:
        dll_path = _find_tinyasr_dll()
        missing = _check_tinyasr_files()
        if missing or dll_path is None:
            raise FileNotFoundError(
                f"TinyASR files missing ({', '.join(missing)}). "
                "Run setup_models.py once while online and ensure runtime/tinyasr/tinyasr.dll is staged."
            )

        lib = ctypes.CDLL(str(dll_path))
        self._bind_api(lib)
        version = int(lib.tinyasr_version())

        asr_path = str(TINYASR_DIR / "gu-bn-pa-si-or-as.tzf").encode("utf-8")
        vad_path = str(TINYASR_DIR / "silero_vad.onnx").encode("utf-8")
        err_buf = ctypes.create_string_buffer(512)

        models = lib.tinyasr_load_file(asr_path, vad_path, err_buf, len(err_buf))
        if not models:
            reason = err_buf.value.decode("utf-8", errors="replace") or "unknown load error"
            raise RuntimeError(f"TinyASR failed to load model: {reason}")

        para_file = TINYASR_DIR / "tinypar.tpar"
        if para_file.exists():
            lib.tinyasr_set_para_file(models, str(para_file).encode("utf-8"), err_buf, len(err_buf))

        lib.tinyasr_set_threads(models, self._num_threads)

        count = int(lib.tinyasr_lang_count(models))
        langs = []
        for i in range(count):
            raw = lib.tinyasr_lang(models, i)
            if raw:
                langs.append(raw.decode("utf-8", errors="replace"))

        with self._lock:
            self._lib = lib
            self._models = models
            self.version = version
            self.languages = langs

    def transcribe(self, audio: np.ndarray) -> str:
        if audio.size < int(0.15 * SAMPLE_RATE):
            return ""
        with self._lock:
            if self._models is None or self._lib is None:
                self.load()
            lib = self._lib
            models = self._models

            err_buf = ctypes.create_string_buffer(512)
            fhandle = lib.tinyasr_file_new(models, self._lang.encode("utf-8"), self._beam, err_buf, len(err_buf))
            if not fhandle:
                reason = err_buf.value.decode("utf-8", errors="replace") or "unknown session error"
                raise RuntimeError(f"TinyASR failed to start transcription: {reason}")

            all_words: list[dict] = []
            try:
                if self._hotwords:
                    title_bytes = " ".join(self._hotwords).encode("utf-8")
                    lib.tinyasr_file_set_context(fhandle, title_bytes, None, None, self._hotwords_score)

                samples = np.ascontiguousarray(np.clip(audio, -1.0, 1.0), dtype=np.float32)
                step = SAMPLE_RATE * 10
                for off in range(0, samples.size, step):
                    chunk = samples[off : off + step]
                    ptr = chunk.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                    lib.tinyasr_file_push(fhandle, ptr, chunk.size)
                    while True:
                        raw = lib.tinyasr_file_next(fhandle)
                        if not raw:
                            break
                        all_words.extend(json.loads(raw.decode("utf-8")))

                lib.tinyasr_file_finish(fhandle)
                while True:
                    raw = lib.tinyasr_file_next(fhandle)
                    if not raw:
                        break
                    all_words.extend(json.loads(raw.decode("utf-8")))
            finally:
                lib.tinyasr_file_free(fhandle)

            return _join_tinyasr_words(all_words)

    def close(self) -> None:
        with self._lock:
            if self._models is not None and self._lib is not None:
                try:
                    self._lib.tinyasr_free(self._models)
                except Exception:
                    pass
            self._models = None


def build_engine(
    name: str,
    num_threads: int = 4,
    hotwords: Iterable[str] | None = None,
    hotwords_score: float = 1.5,
):
    hw = [w.strip() for w in (hotwords or []) if w.strip()]
    if name == "shruti":
        return ShrutiEngine(keywords=hw)
    if name == "tinyasr":
        return TinyASREngine(num_threads=num_threads, hotwords=hw, hotwords_score=hotwords_score)
    return SraVaaniEngine(num_threads=num_threads, hotwords=hw, hotwords_score=hotwords_score)
