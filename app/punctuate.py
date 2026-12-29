from __future__ import annotations

import json
import re
import threading
from pathlib import Path

import numpy as np

from .config import PUNCT_DIR

# Preserve decimal/time/comma-grouped numbers (3.14, 1,000, 10:30) while stripping old marks
MARKS_RE = re.compile(r"[.,;:!?。，、；：！？؟،¿¡…।॥۔።፣፧]")
STANDALONE_I_RE = re.compile(r"(?<![A-Za-z'’])i(?=(?:['’](?:m|ve|ll|d|re))?(?![A-Za-z]))")
# Capitalize the first ASCII lowercase letter after start-of-string or sentence-ending punctuation
SENT_CAP_RE = re.compile(r"(^|[.?!]\s+)([a-z])")
WS_RE = re.compile(r"\s+")


def _strip_marks(text: str) -> str:
    return MARKS_RE.sub(
        lambda m: m.group()
        if m.group() in ".,:"
        and 0 < m.start() < len(text) - 1
        and text[m.start() - 1].isdigit()
        and text[m.start() + 1].isdigit()
        else "",
        text,
    )


def _apply_english_casing(text: str) -> str:
    """Fix standalone English 'i' -> 'I' and sentence-start ASCII letters (leaves Gujarati untouched)."""
    if not text:
        return text
    out = STANDALONE_I_RE.sub("I", text)
    out = SENT_CAP_RE.sub(lambda m: m.group(1) + m.group(2).upper(), out)
    # Normalize common contractions spoken lowercase by ASR ("i m" -> "I'm")
    out = re.sub(r"\bI m\b", "I'm", out)
    return out


def is_punct_model_ready() -> bool:
    return (
        (PUNCT_DIR / "onnx" / "model_quantized.onnx").exists()
        and (PUNCT_DIR / "tokenizer.json").exists()
        and (PUNCT_DIR / "config.json").exists()
    )


class OfflinePunctuator:
    """100% offline multilingual punctuation restorer (Gujarati + English + Gujlish).

    Uses Horizon-Labs/punctuation-restoration-small (Apache-2.0, mmBERT-small INT8 ONNX)
    via `onnxruntime` + `tokenizers` — no PyTorch, no internet, CPU-only.
    """

    def __init__(
        self,
        num_threads: int = 4,
        chunk_tokens: int = 380,
        overlap_tokens: int = 48,
    ) -> None:
        self._num_threads = max(1, int(num_threads))
        self._chunk = chunk_tokens
        self._overlap = overlap_tokens
        self._lock = threading.Lock()
        self._session = None
        self._tok = None
        self._id2label: dict[int, str] = {}
        self._cls_id = 0
        self._sep_id = 0
        self._input_names: set[str] = set()

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            return self._session is not None

    def load(self) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if not is_punct_model_ready():
            raise FileNotFoundError(
                f"Punctuation model missing in {PUNCT_DIR}. Run setup_models.py once while online."
            )

        cfg = json.loads((PUNCT_DIR / "config.json").read_text(encoding="utf-8"))
        id2label = {int(k): str(v) for k, v in cfg.get("id2label", {}).items()}
        # Match Horizon-Labs/punctuation-restoration-small punctuate.py (cls_token_id=1, sep_token_id=1)
        cls_id = int(cfg.get("cls_token_id", cfg.get("bos_token_id", 1)))
        sep_id = int(cfg.get("sep_token_id", cfg.get("eos_token_id", 1)))

        tok = Tokenizer.from_file(str(PUNCT_DIR / "tokenizer.json"))
        # Disable baked-in 512-token truncation so long book chapters punctuate all the way to the end
        tok.no_truncation()
        tok.no_padding()

        so = ort.SessionOptions()
        so.intra_op_num_threads = self._num_threads
        so.inter_op_num_threads = 1
        so.log_severity_level = 3

        sess = ort.InferenceSession(
            str(PUNCT_DIR / "onnx" / "model_quantized.onnx"),
            sess_options=so,
            providers=["CPUExecutionProvider"],
        )
        input_names = {inp.name for inp in sess.get_inputs()}

        with self._lock:
            self._session = sess
            self._tok = tok
            self._id2label = id2label
            self._cls_id = cls_id
            self._sep_id = sep_id
            self._input_names = input_names

    def punctuate(self, text: str) -> str:
        clean = WS_RE.sub(" ", _strip_marks(text)).strip()
        if not clean:
            return text.strip()

        with self._lock:
            if self._session is None or self._tok is None:
                self.load()
            sess = self._session
            tok = self._tok
            id2label = self._id2label
            cls_id = self._cls_id
            sep_id = self._sep_id
            input_names = self._input_names

            enc = tok.encode(clean, add_special_tokens=False)
            ids = enc.ids
            offs = enc.offsets
            if not ids:
                return _apply_english_casing(clean)

            labels_by_end: dict[int, str] = {}
            start = 0
            total = len(ids)
            while start < total:
                end = min(total, start + self._chunk)
                seq = [cls_id] + ids[start:end] + [sep_id]
                input_ids = np.asarray([seq], dtype=np.int64)
                feeds: dict[str, np.ndarray] = {"input_ids": input_ids}
                if "attention_mask" in input_names:
                    feeds["attention_mask"] = np.ones_like(input_ids, dtype=np.int64)
                if "token_type_ids" in input_names:
                    feeds["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

                logits = sess.run(None, feeds)[0]
                preds = np.argmax(logits[0, 1:-1], axis=-1).tolist()
                keep_to = end if end == total else max(start + 1, end - self._overlap)
                for k in range(start, keep_to):
                    lab = id2label.get(int(preds[k - start]), "0")
                    s, e = offs[k]
                    if e > s:
                        labels_by_end[e] = lab
                if end == total:
                    break
                start = keep_to

        res: list[str] = []
        prev = 0
        n = len(clean)
        for e in sorted(labels_by_end):
            lab = labels_by_end[e]
            if lab == "0" or e <= prev or e > n:
                continue
            # Only insert punctuation at the end of a word (followed by space or end of string)
            if not (e == n or clean[e] == " "):
                continue
            mark = " -" if lab == "-" else lab
            res.append(clean[prev:e] + mark)
            prev = e
        out = "".join(res) + clean[prev:]
        return _apply_english_casing(out)

    def close(self) -> None:
        with self._lock:
            self._session = None
            self._tok = None
