# Ported from speech-spike-2/listener/stt.py
# Source SHA-256: 899c2cf1f5e8403afca974e51658824e5c16490c608538c97a3467091716eef1
# S1 and S3 only. No faster-whisper, no archive extract, no download, no fetch flag.
"""Local STT. S1 streams partials inside the owner. S3 is the final."""

from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")

import threading
import time
from pathlib import Path

import numpy as np

from listen_config import SAMPLE_RATE


class SttModelMissing(FileNotFoundError):
    pass


def _as_f32(samples: np.ndarray) -> np.ndarray:
    x = np.asarray(samples)
    if x.dtype == np.int16:
        x = x.astype(np.float32) / 32768.0
    else:
        x = x.astype(np.float32)
    return np.clip(x, -1.0, 1.0)


def _pick(directory: Path, stem: str, int8: bool) -> Path:
    cands = sorted(directory.glob(f"{stem}*.onnx"))
    if not cands:
        raise SttModelMissing(f"no {stem}*.onnx in {directory}")
    quantized = [c for c in cands if ".int8." in c.name]
    full = [c for c in cands if ".int8." not in c.name]
    order = (quantized + full) if int8 else (full + quantized)
    return order[0]


def _text(result) -> str:
    if isinstance(result, str):
        return result.strip()
    return str(getattr(result, "text", result)).strip()


class SpareStream:
    """A live stream plus one already built, so reset does not build on the caller."""

    def __init__(self, factory):
        self._factory = factory
        self._lock = threading.Lock()
        self.stream = factory()
        self._spare = factory()

    def reset(self) -> None:
        with self._lock:
            spare = self._spare
            self._spare = None
        self.stream = self._factory() if spare is None else spare
        threading.Thread(target=self._refill, name="speech-owner-s1", daemon=True).start()

    def _refill(self) -> None:
        built = self._factory()
        with self._lock:
            if self._spare is None:
                self._spare = built


class StreamingZipformer:
    """S1. Partials stay in the owner. Decoder stays fp32."""

    def __init__(self, model_dir: Path):
        import sherpa_onnx

        directory = Path(model_dir)
        files = {
            "encoder": _pick(directory, "encoder", True),
            "decoder": _pick(directory, "decoder", False),
            "joiner": _pick(directory, "joiner", True),
            "tokens": directory / "tokens.txt",
        }
        if not files["tokens"].is_file():
            raise SttModelMissing(str(files["tokens"]))
        self._rec = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=str(files["tokens"]),
            encoder=str(files["encoder"]),
            decoder=str(files["decoder"]),
            joiner=str(files["joiner"]),
            num_threads=2,
            sample_rate=SAMPLE_RATE,
            feature_dim=80,
            enable_endpoint_detection=False,
            decoding_method="greedy_search",
            provider="cpu",
        )
        self._streams = SpareStream(self._rec.create_stream)

    def reset(self) -> None:
        self._streams.reset()

    def accept(self, samples: np.ndarray) -> str:
        stream = self._streams.stream
        x = _as_f32(samples)
        stream.accept_waveform(SAMPLE_RATE, x)
        while self._rec.is_ready(stream):
            self._rec.decode_stream(stream)
        return _text(self._rec.get_result(stream))


class ParakeetFinal:
    """S3. One utterance in, one text out. Nothing is written to disk."""

    def __init__(self, model_dir: Path):
        import sherpa_onnx

        directory = Path(model_dir)
        files = {
            "encoder": _pick(directory, "encoder", True),
            "decoder": _pick(directory, "decoder", True),
            "joiner": _pick(directory, "joiner", True),
            "tokens": directory / "tokens.txt",
        }
        if not files["tokens"].is_file():
            raise SttModelMissing(str(files["tokens"]))
        self._rec = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(files["encoder"]),
            decoder=str(files["decoder"]),
            joiner=str(files["joiner"]),
            tokens=str(files["tokens"]),
            num_threads=4,
            sample_rate=SAMPLE_RATE,
            feature_dim=80,
            decoding_method="greedy_search",
            model_type="nemo_transducer",
            provider="cpu",
        )

    def transcribe(self, samples: np.ndarray) -> tuple[str, float]:
        """Return (text, compute_s). Callers that log must drop the text."""
        x = _as_f32(samples)
        started = time.perf_counter()
        stream = self._rec.create_stream()
        stream.accept_waveform(SAMPLE_RATE, x)
        self._rec.decode_stream(stream)
        result = stream.result
        text = _text(result.text if hasattr(result, "text") else result)
        return text, time.perf_counter() - started

    def token_times(self, samples: np.ndarray) -> tuple[list[float], list[str]]:
        """In-memory token times for the wake-offset measurement. Do not log the tokens."""
        x = _as_f32(samples)
        stream = self._rec.create_stream()
        stream.accept_waveform(SAMPLE_RATE, x)
        self._rec.decode_stream(stream)
        result = stream.result
        times = [float(t) for t in getattr(result, "timestamps", []) or []]
        tokens = [str(t) for t in getattr(result, "tokens", []) or []]
        return times, tokens
