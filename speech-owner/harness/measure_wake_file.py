"""Offsets and counts for the wake recording. Prints numbers only. No token text."""

from __future__ import annotations

import json
import os
import statistics
import sys
from pathlib import Path

import numpy as np

from harness.measure_recordings import read_wav
from listen_config import SAMPLE_RATE
from listener.kws import KeywordSpotter
from listener.stt import ParakeetFinal

OUT = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures"
WAV = OUT / "wake_brian_2026-12-01.wav"
MARKS = OUT / "wake_brian_2026-12-01.marks.json"
MODELS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels"
PHRASE = "zola"


def _pieces(tokens: list[str]) -> list[str]:
    return ["".join(ch for ch in token.lower().replace("▁", "") if ch.isalpha()) for token in tokens]


def _phrase_span(tokens: list[str], times: list[float]) -> tuple[int, float, float | None] | None:
    pieces = _pieces(tokens)
    for start in range(len(pieces)):
        joined = ""
        for end in range(start, min(start + 8, len(pieces))):
            joined += pieces[end]
            if PHRASE in joined and joined.endswith(PHRASE):
                nxt = times[end + 1] if end + 1 < len(times) else None
                return end, times[end], nxt
            if PHRASE not in joined and not PHRASE.startswith(joined) and not joined.startswith("hey"):
                break
    return None


def _stats(values: list[float]) -> str:
    if not values:
        return "n 0"
    worst = max(values, key=abs)
    return f"n {len(values)} median {statistics.median(values):.3f} worst {worst:.3f}"


def _item_windows(marks: list[dict], duration: float) -> list[tuple[str, int, float, float]]:
    windows = []
    for index, mark in enumerate(marks):
        if mark["kind"] not in ("paused_phrase", "continuous"):
            continue
        start = max(0.0, float(mark["t_s"]) - 0.25)
        end = duration
        for later in marks[index + 1:]:
            if later["kind"] in ("paused_phrase", "continuous"):
                end = float(later["t_s"]) - 0.05
                break
        windows.append((mark["kind"], int(mark["index"]), start, max(start + 0.2, end)))
    return windows


def main() -> int:
    pcm, rate = read_wav(WAV)
    if rate != SAMPLE_RATE:
        print(f"unexpected_rate {rate}", flush=True)
        return 1
    payload = json.loads(MARKS.read_text(encoding="utf-8"))
    windows = _item_windows(payload["marks"], pcm.size / rate)
    kws = KeywordSpotter(MODELS / "kws")
    stt = ParakeetFinal(MODELS / "parakeet")
    buckets = {
        "paused_phrase": {"det": 0, "items": 0, "to_phrase": [], "to_next": [], "leading": 0, "lost": 0, "scored": 0, "short_next": 0},
        "continuous": {"det": 0, "items": 0, "to_phrase": [], "to_next": [], "leading": 0, "lost": 0, "scored": 0, "short_next": 0},
    }
    for kind, index, start_s, end_s in windows:
        bucket = buckets[kind]
        bucket["items"] += 1
        a = int(start_s * rate)
        b = min(pcm.size, int(end_s * rate))
        audio = pcm[a:b]
        kws.reset()
        detector = None
        step = rate // 10
        for pos in range(0, audio.size, step):
            chunk = audio[pos:pos + step]
            if kws.accept(chunk, rate):
                detector = (a + pos + chunk.size) / rate
        if detector is not None:
            bucket["det"] += 1
        times, tokens = stt.token_times(audio)
        found = _phrase_span(tokens, times) if len(times) == len(tokens) and times else None
        if detector is None or found is None:
            continue
        _end_i, phrase_end, nxt = found
        phrase_abs = start_s + phrase_end
        bucket["to_phrase"].append(detector - phrase_abs)
        if nxt is not None:
            bucket["to_next"].append((start_s + nxt) - detector)
        bucket["scored"] += 1
        cut = int(detector * rate)
        _trim_times, trim_tokens = stt.token_times(pcm[cut:b])
        trim_letters = "".join(_pieces(trim_tokens))
        if trim_letters.startswith(PHRASE) or trim_letters.startswith("hey" + PHRASE):
            bucket["leading"] += 1
        following = ""
        if _end_i + 1 < len(tokens):
            for piece in _pieces(tokens)[_end_i + 1:_end_i + 4]:
                following += piece
                if len(following) >= 3:
                    break
        if len(following) < 3:
            bucket["short_next"] += 1
        elif not trim_letters.startswith(following):
            bucket["lost"] += 1
        del index
    for kind, bucket in buckets.items():
        label = "paused" if kind.startswith("paused") else "continuous"
        print(
            f"{label} items {bucket['items']} detections {bucket['det']} "
            f"scored {bucket['scored']} leading {bucket['leading']} lost_next {bucket['lost']} short_next {bucket['short_next']}",
            flush=True,
        )
        print(f"{label} detector_minus_phrase_end_s {_stats(bucket['to_phrase'])}", flush=True)
        print(f"{label} next_word_minus_detector_s {_stats(bucket['to_next'])}", flush=True)
    kws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
