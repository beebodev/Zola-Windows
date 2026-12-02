# Ported from speech-spike-2/listener/vad.py
# Source SHA-256: b1e495e0122022702fd817993e39ba6d1a66a7a0d64d69bb4ee611e0172c4e1b
# Spike tree is not modified. No torch and no silero-vad package.
"""Silero VAD through sherpa-onnx. Per-window decisions; the session owns the silence hold.

Peak probability comes from the same ONNX weights via onnxruntime. Sherpa still owns
the speech/silence decision so behaviour stays pinned to today's threshold.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from listen_config import SAMPLE_RATE, VAD_WINDOW


class SileroVad:
    def __init__(self, model_path: Path):
        import onnxruntime as ort
        import sherpa_onnx

        path = Path(model_path)
        if not path.is_file():
            raise FileNotFoundError(f"Silero VAD model not found: {path}")
        cfg = sherpa_onnx.VadModelConfig()
        cfg.silero_vad.model = str(path)
        cfg.silero_vad.threshold = 0.5
        cfg.silero_vad.min_silence_duration = 0.001
        cfg.silero_vad.min_speech_duration = 0.001
        cfg.silero_vad.window_size = VAD_WINDOW
        cfg.sample_rate = SAMPLE_RATE
        cfg.num_threads = 1
        cfg.provider = "cpu"
        if not cfg.validate():
            raise RuntimeError("sherpa-onnx rejected the Silero VAD config")
        self._model = sherpa_onnx.VadModel.create(cfg)
        if int(self._model.window_size()) != VAD_WINDOW:
            raise RuntimeError("unexpected Silero window size")
        self._ort = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        self._h = np.zeros((2, 1, 64), dtype=np.float32)
        self._c = np.zeros((2, 1, 64), dtype=np.float32)
        self._last_prob = 0.0

    def reset(self) -> None:
        self._model.reset()
        self._h = np.zeros((2, 1, 64), dtype=np.float32)
        self._c = np.zeros((2, 1, 64), dtype=np.float32)
        self._last_prob = 0.0

    def is_speech(self, window: np.ndarray) -> bool:
        audio = np.asarray(window, dtype=np.float32)
        self._last_prob = self._probability(audio)
        return bool(self._model.is_speech(audio))

    def speech_prob(self, window: np.ndarray) -> float:
        """Peak-tracking helper. Prefer is_speech, which already updates last_prob."""
        _ = window
        return float(self._last_prob)

    def _probability(self, audio: np.ndarray) -> float:
        x = audio.reshape(1, VAD_WINDOW)
        prob, self._h, self._c = self._ort.run(
            None,
            {"x": x, "h": self._h, "c": self._c},
        )
        return float(prob.reshape(-1)[0])
