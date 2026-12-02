"""sherpa keyword spotter. Today's phrase and threshold. The matched phrase is not stored."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import numpy as np

from listen_config import (
    KEYWORDS_SCORE,
    KEYWORDS_THRESHOLD,
    MAX_ACTIVE_PATHS,
    NUM_TRAILING_BLANKS,
    SAMPLE_RATE,
)

# Tokens for the configured phrase, produced by the same BPE the Hermes engine uses
# (sherpa text2token, tokens_type bpe). Hardcoded so the owner does not import
# sentencepiece. The matched phrase is still not stored at runtime.
_KEYWORD_LINE = "▁HE Y ▁ Z O LA @HEY_ZOLA\n"


class KeywordSpotter:
    def __init__(self, model_dir: Path):
        import sherpa_onnx

        directory = Path(model_dir)
        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", prefix="zola-kws-", delete=False, encoding="utf-8",
        )
        handle.write(_KEYWORD_LINE)
        handle.close()
        self._keywords_path = handle.name

        def model_file(part: str) -> str:
            hits = sorted(directory.glob(f"{part}-*[!8].onnx"))
            if not hits:
                raise FileNotFoundError(f"missing {part} model")
            return str(hits[0])

        self._spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(directory / "tokens.txt"),
            encoder=model_file("encoder"),
            decoder=model_file("decoder"),
            joiner=model_file("joiner"),
            keywords_file=self._keywords_path,
            keywords_threshold=KEYWORDS_THRESHOLD,
            keywords_score=KEYWORDS_SCORE,
            max_active_paths=MAX_ACTIVE_PATHS,
            num_trailing_blanks=NUM_TRAILING_BLANKS,
            num_threads=1,
            provider="cpu",
        )
        self._stream = self._spotter.create_stream()

    def reset(self) -> None:
        self._stream = self._spotter.create_stream()

    def accept(self, samples: np.ndarray, rate: int = SAMPLE_RATE) -> bool:
        """True when the frame that was just fed is the one that fired.

        rate is the sample rate of this buffer. The spotter resamples internally.
        Callers must not linearly interpolate before this.
        """
        x = np.asarray(samples)
        if x.dtype == np.int16:
            x = x.astype(np.float32) / 32768.0
        else:
            x = x.astype(np.float32)
        self._stream.accept_waveform(int(rate), x)
        fired = False
        while self._spotter.is_ready(self._stream):
            self._spotter.decode_stream(self._stream)
            result = self._spotter.get_result(self._stream)
            if result:
                fired = True
                self._spotter.reset_stream(self._stream)
        return fired

    def close(self) -> None:
        try:
            os.unlink(self._keywords_path)
        except OSError:
            pass
