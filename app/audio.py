from __future__ import annotations

import threading
import time
from typing import Callable

import numpy as np
import sounddevice as sd

SAMPLE_RATE = 16000


def list_input_devices() -> list[tuple[int, str]]:
    """Return (device_index, display_name) for available input microphones."""
    result: list[tuple[int, str]] = []
    try:
        devices = sd.query_devices()
        default_in = None
        try:
            default_in = sd.default.device[0]
        except Exception:
            pass
        hostapis = sd.query_hostapis()
        seen_names: set[str] = set()
        for idx, dev in enumerate(devices):
            if dev.get("max_input_channels", 0) <= 0:
                continue
            api_idx = dev.get("hostapi", 0)
            api_name = hostapis[api_idx]["name"] if api_idx < len(hostapis) else ""
            if api_name and api_name not in ("MME", "Windows WASAPI", "Windows DirectSound"):
                continue
            raw_name = str(dev.get("name", f"Mic {idx}")).strip()
            key = f"{raw_name.lower()}|{api_name}"
            if key in seen_names:
                continue
            seen_names.add(key)
            suffix = " (Default)" if idx == default_in else ""
            tag = f" [{api_name.replace('Windows ', '')}]" if api_name else ""
            result.append((idx, f"{raw_name}{tag}{suffix}"))
    except Exception:
        pass
    return result


class AudioRecorder:
    """In-memory 16 kHz mono float32 microphone recorder with pause-aware chunk draining.

    Audio is never written to disk and drained chunks can be freed immediately after
    background transcription so long book sessions stay light on RAM.
    """

    def __init__(
        self,
        on_level: Callable[[float], None] | None = None,
        on_max_duration: Callable[[], None] | None = None,
        max_seconds: int = 3600,
    ) -> None:
        self._on_level = on_level
        self._on_max_duration = on_max_duration
        self._max_seconds = max_seconds
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None
        self._buffer = np.empty(0, dtype=np.float32)
        self._recording = False
        self._start_time = 0.0
        self._native_sr = SAMPLE_RATE

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    @property
    def elapsed_seconds(self) -> float:
        with self._lock:
            if not self._recording:
                return 0.0
            return max(0.0, time.monotonic() - self._start_time)

    def start(self, device: int | None = None) -> None:
        with self._lock:
            if self._recording:
                return
            self._buffer = np.empty(0, dtype=np.float32)
            self._recording = True
            self._start_time = time.monotonic()

        target_sr = SAMPLE_RATE
        try:
            sd.check_input_settings(device=device, channels=1, samplerate=SAMPLE_RATE, dtype="float32")
        except Exception:
            dev_info = sd.query_devices(device, "input")
            target_sr = int(round(dev_info.get("default_samplerate", 44100)))
        self._native_sr = target_sr

        def _callback(indata: np.ndarray, frames: int, time_info, status) -> None:
            data = indata[:, 0].astype(np.float32, copy=True)
            if self._native_sr != SAMPLE_RATE and data.size > 0:
                data16 = resample_linear(data, self._native_sr, SAMPLE_RATE)
            else:
                data16 = data
            with self._lock:
                if not self._recording:
                    return
                if self._buffer.size == 0:
                    self._buffer = data16
                else:
                    self._buffer = np.concatenate((self._buffer, data16))
                elapsed = time.monotonic() - self._start_time
            if self._on_level is not None:
                rms = float(np.sqrt(np.mean(np.square(data16)))) if data16.size else 0.0
                level = min(1.0, max(0.0, rms * 8.5))
                self._on_level(level)
            if self._on_max_duration is not None and elapsed >= self._max_seconds:
                threading.Thread(target=self._on_max_duration, daemon=True).start()

        try:
            stream = sd.InputStream(
                device=device,
                channels=1,
                samplerate=target_sr,
                dtype="float32",
                blocksize=int(target_sr * 0.05),
                callback=_callback,
            )
            stream.start()
            with self._lock:
                self._stream = stream
        except Exception:
            with self._lock:
                self._recording = False
                self._stream = None
            raise

    def pop_ready_chunk(
        self,
        soft_sec: float = 8.0,
        hard_sec: float = 18.0,
        pause_sec: float = 0.65,
        silence_rms: float = 0.012,
        live_mode: bool = False,
    ) -> np.ndarray | None:
        """Pop a speech segment when a natural pause occurs (or at hard_sec max).

        Used during long sessions so earlier sentences transcribe in the background
        while the writer keeps speaking.
        """
        eff_soft = 2.0 if live_mode else soft_sec
        eff_pause = 0.9 if live_mode else pause_sec
        min_samples = int(eff_soft * SAMPLE_RATE)
        pause_samples = int(eff_pause * SAMPLE_RATE)
        hard_samples = int(hard_sec * SAMPLE_RATE)

        with self._lock:
            buf = self._buffer
            if not self._recording or buf.size < min_samples:
                return None

            # Check trailing silence for a clean natural boundary
            if buf.size >= pause_samples:
                tail = buf[-pause_samples:]
                tail_rms = float(np.sqrt(np.mean(np.square(tail))))
                if tail_rms < silence_rms:
                    # Wait until there's actual speech before the pause (skip pure silence)
                    head = buf[:-pause_samples]
                    head_rms = float(np.sqrt(np.mean(np.square(head)))) if head.size else 0.0
                    if head_rms < silence_rms * 0.7:
                        # Drop pure leading silence to save ASR calls & RAM
                        self._buffer = tail[-int(0.15 * SAMPLE_RATE) :].copy()
                        return None
                    cut = buf.size - pause_samples // 2
                    chunk = buf[:cut].copy()
                    self._buffer = buf[cut:].copy()
                    return chunk

            # Continuous non-stop speech past hard_sec -> cut at lowest-energy 50ms window
            if buf.size >= hard_samples:
                win = int(0.05 * SAMPLE_RATE)
                search_start = int(max(eff_soft, hard_sec * 0.55) * SAMPLE_RATE)
                search_end = min(buf.size - win, hard_samples)
                best_pos = search_end
                best_energy = float("inf")
                for pos in range(search_start, search_end, win):
                    seg = buf[pos : pos + win]
                    e = float(np.mean(np.square(seg)))
                    if e < best_energy:
                        best_energy = e
                        best_pos = pos + win // 2
                chunk = buf[:best_pos].copy()
                self._buffer = buf[best_pos:].copy()
                return chunk

            return None

    def stop(self) -> np.ndarray:
        with self._lock:
            if not self._recording:
                return np.empty(0, dtype=np.float32)
            self._recording = False
            stream = self._stream
            self._stream = None
            audio = self._buffer
            self._buffer = np.empty(0, dtype=np.float32)

        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass

        if self._on_level is not None:
            self._on_level(0.0)

        return audio.astype(np.float32, copy=False)


def resample_linear(audio: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr or audio.size == 0:
        return audio.astype(np.float32, copy=False)
    duration = audio.size / float(src_sr)
    out_len = max(1, int(round(duration * dst_sr)))
    x_old = np.linspace(0.0, 1.0, num=audio.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=out_len, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def split_audio_for_asr(
    audio: np.ndarray,
    sr: int = SAMPLE_RATE,
    max_chunk_sec: float = 18.0,
    min_chunk_sec: float = 8.0,
) -> list[np.ndarray]:
    """Split long dictations at quiet pauses so models never truncate or spike RAM."""
    if audio.size <= int(max_chunk_sec * sr):
        return [audio] if audio.size else []

    win = int(0.05 * sr)
    chunks: list[np.ndarray] = []
    start = 0
    total = audio.size
    max_len = int(max_chunk_sec * sr)
    min_len = int(min_chunk_sec * sr)

    while start < total:
        if total - start <= max_len:
            chunks.append(audio[start:])
            break
        search_start = start + min_len
        search_end = min(total, start + max_len)
        best_pos = search_end
        best_energy = float("inf")
        for pos in range(search_start, search_end - win, win):
            seg = audio[pos : pos + win]
            energy = float(np.mean(np.square(seg)))
            if energy < best_energy:
                best_energy = energy
                best_pos = pos + win // 2
        chunks.append(audio[start:best_pos])
        start = best_pos
    return chunks
