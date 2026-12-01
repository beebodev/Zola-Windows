# Ported from speech-spike-2/listener/vad.py
# Source SHA-256: b1e495e0122022702fd817993e39ba6d1a66a7a0d64d69bb4ee611e0172c4e1b
# Spike tree is not modified. No torch and no silero-vad package.
"""Silero VAD through sherpa-onnx. Per-window decisions; the session owns the silence hold."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from listen_config import SAMPLE_RATE, VAD_WINDOW


class SileroVad:
    def __init__(self, model_path: Path):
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

    def reset(self) -> None:
        self._model.reset()

    def is_speech(self, window: np.ndarray) -> bool:
        return bool(self._model.is_speech(np.asarray(window, dtype=np.float32)))
