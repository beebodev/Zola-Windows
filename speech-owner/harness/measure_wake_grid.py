"""Offline wake-knob grid. Counts only. No room audio is saved."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from harness.measure_recordings import FILES, read_wav
from harness.measure_start_rule import _cut_tokens, _phrase, _residue, _trim, _windows
from listener.stt import ParakeetFinal

MODELS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "kws"
PARAKEET = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "parakeet"
WAV = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.wav"
MARKS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.marks.json"
RUNS = Path(r"C:\Users\test\Dev\zola-spikes\speech-spike-2\runs")
TODAY = "▁HE Y ▁ Z O LA @HEY_ZOLA"
LINES = {
    "today": TODAY,
    "boundary": "▁ HE Y ▁ Z O LA @HEY_ZOLA",
    "ol_a": "▁HE Y ▁ Z OL A @HEY_ZOLA",
    "l_a": "▁HE Y ▁ Z O L A @HEY_ZOLA",
    "all_four": "\n".join((
        TODAY,
        "▁ HE Y ▁ Z O LA @HEY_ZOLA",
        "▁HE Y ▁ Z OL A @HEY_ZOLA",
        "▁HE Y ▁ Z O L A @HEY_ZOLA",
    )),
}
BLANKS = (0, 1, 2)
SCORES = (1.0, 1.5, 2.0, 3.0)
PATHS = (4, 8)
BATCH = 4


def _model_file(part: str) -> str:
    hits = sorted(MODELS.glob(f"{part}-*[!8].onnx"))
    if not hits:
        raise FileNotFoundError(part)
    return str(hits[0])


class Spotter:
    def __init__(self, line: str, blanks: int, score: float, paths: int):
        import sherpa_onnx

        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", prefix="zola-grid-", delete=False, encoding="utf-8",
        )
        handle.write(line if line.endswith("\n") else line + "\n")
        handle.close()
        self._path = handle.name
        self._spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(MODELS / "tokens.txt"),
            encoder=_model_file("encoder"),
            decoder=_model_file("decoder"),
            joiner=_model_file("joiner"),
            keywords_file=self._path,
            keywords_threshold=0.29,
            keywords_score=float(score),
            num_trailing_blanks=int(blanks),
            max_active_paths=int(paths),
            num_threads=1,
            provider="cpu",
        )
        self._stream = self._spotter.create_stream()

    def reset(self) -> None:
        self._stream = self._spotter.create_stream()

    def accept(self, samples: np.ndarray, rate: int) -> bool:
        x = np.asarray(samples)
        if x.dtype == np.int16:
            x = x.astype(np.float32) / 32768.0
        else:
            x = x.astype(np.float32)
        self._stream.accept_waveform(int(rate), x)
        fired = False
        while self._spotter.is_ready(self._stream):
            self._spotter.decode_stream(self._stream)
            if self._spotter.get_result(self._stream):
                fired = True
                self._spotter.reset_stream(self._stream)
        return fired

    def close(self) -> None:
        try:
            os.unlink(self._path)
        except OSError:
            pass


def _rows():
    for name in LINES:
        for blanks in BLANKS:
            for score in SCORES:
                for paths in PATHS:
                    yield (name, blanks, score, paths)


def _key(row) -> str:
    name, blanks, score, paths = row
    return f"{name} blanks {blanks} score {score:.1f} paths {paths}"


def _wake(spotters: list[tuple[tuple, Spotter]], pcm: np.ndarray, rate: int, windows) -> dict:
    found = {row: [] for row, _spotter in spotters}
    for kind, index, start_s, end_s in windows:
        audio = pcm[int(start_s * rate):min(pcm.size, int(end_s * rate))]
        for _row, spotter in spotters:
            spotter.reset()
        hits = {row: [] for row, _spotter in spotters}
        for pos in range(0, audio.size, 1600):
            chunk = audio[pos:pos + 1600]
            if chunk.size == 0:
                continue
            end_t = start_s + (pos + chunk.size) / rate
            for row, spotter in spotters:
                if spotter.accept(chunk, rate):
                    hits[row].append(end_t)
        for row, times in hits.items():
            if times:
                found[row].append({
                    "kind": kind, "index": index, "detector_s": times[-1], "fires": len(times),
                })
    return found


def _counts(rows: list[dict]) -> tuple[int, int]:
    paused = sum(1 for row in rows if row["kind"] == "paused_phrase")
    continuous = sum(1 for row in rows if row["kind"] == "continuous")
    return paused, continuous


def _false_files(spotter: Spotter) -> int:
    total = 0
    for rel, _digest in FILES:
        pcm, rate = read_wav(RUNS / rel)
        spotter.reset()
        for pos in range(0, pcm.size, 1600):
            if spotter.accept(pcm[pos:pos + 1600], rate):
                total += 1
    return total


def _rule_a(pcm, rate, windows, detections) -> None:
    stt = ParakeetFinal(PARAKEET)
    cache: dict = {}
    buckets = {
        "paused_phrase": {"n": 0, "residue": 0, "prefix_miss": 0, "absent": 0, "scored": 0},
        "continuous": {"n": 0, "residue": 0, "prefix_miss": 0, "absent": 0, "scored": 0},
    }
    for row in detections:
        bucket = buckets.get(row["kind"])
        if bucket is None:
            continue
        bucket["n"] += 1
        window = windows.get((row["kind"], int(row["index"])))
        if window is None:
            continue
        start_s, end_s = window
        cut = max(start_s, float(row["detector_s"]) - 0.450)
        full = _cut_tokens(stt, pcm, rate, start_s, end_s, cache)
        found = _phrase(full)
        following = found[1] if found else ""
        tokens = _trim(_cut_tokens(stt, pcm, rate, cut, end_s, cache))
        result = "".join(
            "".join(ch for ch in token.lower().replace("▁", "") if ch.isalpha()) for token in tokens
        )
        if _residue(tokens):
            bucket["residue"] += 1
        if len(following) >= 3:
            bucket["scored"] += 1
            if not result.startswith(following):
                bucket["prefix_miss"] += 1
            if following not in result:
                bucket["absent"] += 1
    for kind, bucket in buckets.items():
        label = "paused" if kind == "paused_phrase" else "continuous"
        print(
            f"rule_a {label} n {bucket['n']} residue {bucket['residue']} "
            f"prefix_miss {bucket['prefix_miss']} of {bucket['scored']} absent {bucket['absent']}",
            flush=True,
        )


def main() -> int:
    pcm, rate = read_wav(WAV)
    marks = json.loads(MARKS.read_text(encoding="utf-8"))["marks"]
    windows = []
    for index, mark in enumerate(marks):
        if mark["kind"] not in ("paused_phrase", "continuous"):
            continue
        start = max(0.0, float(mark["t_s"]) - 0.25)
        end = pcm.size / rate
        for later in marks[index + 1:]:
            if later["kind"] in ("paused_phrase", "continuous"):
                end = float(later["t_s"]) - 0.05
                break
        windows.append((mark["kind"], int(mark["index"]), start, max(start + 0.2, end)))
    rows = list(_rows())
    found: dict = {}
    started = time.perf_counter()
    for offset in range(0, len(rows), BATCH):
        batch = rows[offset:offset + BATCH]
        spotters = []
        try:
            spotters = [(row, Spotter(LINES[row[0]], row[1], row[2], row[3])) for row in batch]
            found.update(_wake(spotters, pcm, rate, windows))
        finally:
            for _row, spotter in spotters:
                spotter.close()
        print(f"batch {offset // BATCH + 1} {(time.perf_counter() - started):.0f}s", flush=True)
    default = ("today", 1, 1.0, 4)
    beaters = []
    for row in rows:
        paused, continuous = _counts(found[row])
        if paused > 9 or continuous > 3 or row == default:
            beaters.append(row)
            print(f"candidate {_key(row)} paused {paused} of 10 continuous {continuous} of 10", flush=True)
    checked = []
    for row in beaters:
        spotter = Spotter(LINES[row[0]], row[1], row[2], row[3])
        try:
            false_n = _false_files(spotter)
        finally:
            spotter.close()
        paused, continuous = _counts(found[row])
        beats = paused > 9 or continuous > 3
        print(
            f"row {_key(row)} paused {paused} of 10 continuous {continuous} of 10 false {false_n}",
            flush=True,
        )
        if row == default or (beats and false_n == 0):
            checked.append((continuous, paused, false_n, row))
    checked.sort(reverse=True)
    best = checked[0][3] if checked else default
    print(f"best {_key(best)}", flush=True)
    _rule_a(pcm, rate, _windows(marks, pcm.size / rate), found[best])
    print(f"wall_s {time.perf_counter() - started:.0f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
