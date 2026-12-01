"""Counts only. Phrase-segment counts and keyword detections. No transcript text."""

from __future__ import annotations

import hashlib

from harness.measure_recordings import FILES, MODELS, SPIKE, read_wav, resample_bandlimited, segments
from listen_config import SAMPLE_RATE
from listener.kws import KeywordSpotter
from listener.stt import ParakeetFinal
from listener.vad import SileroVad

PHRASE = "zola"


def _letters(tokens: list[str]) -> str:
    parts = []
    for token in tokens:
        parts.append("".join(ch for ch in token.lower().replace("▁", "") if ch.isalpha()))
    return "".join(parts)


def main() -> int:
    vad = SileroVad(MODELS / "silero_vad.onnx")
    kws = KeywordSpotter(MODELS / "kws")
    stt = ParakeetFinal(MODELS / "parakeet")
    for rel, digest in FILES:
        path = SPIKE / rel
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            print(f"hash_mismatch {rel}", flush=True)
            return 1
        pcm, rate = read_wav(path)
        kws.reset()
        fires = 0
        step = max(1, rate // 10)
        for start in range(0, pcm.size, step):
            if kws.accept(pcm[start:start + step], rate):
                fires += 1
        heard = pcm if rate == SAMPLE_RATE else resample_bandlimited(pcm, rate, SAMPLE_RATE)
        hits = 0
        spans = segments(vad, heard)
        for begin, end in spans:
            _times, tokens = stt.token_times(heard[begin:end])
            if PHRASE in _letters(tokens):
                hits += 1
        print(
            f"file {rel} phrase_segments {hits} of {len(spans)} kws {fires} rate {rate}",
            flush=True,
        )
    kws.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
