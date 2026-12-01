"""Threshold sweep. Counts only. Live room audio is not saved."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from harness.measure_recordings import FILES, read_wav
from listener.kws import _KEYWORD_LINE

MODELS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "kws"
WAV = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.wav"
MARKS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "wake_brian_2026-12-01.marks.json"
OUT = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures" / "sweep_det.json"
RUNS = Path(r"C:\Users\test\Dev\zola-spikes\speech-spike-2\runs")
THRESHOLDS = (0.29, 0.25, 0.20, 0.15)


def _model_file(part: str) -> str:
    hits = sorted(MODELS.glob(f"{part}-*[!8].onnx"))
    if not hits:
        raise FileNotFoundError(part)
    return str(hits[0])


class Spotter:
    def __init__(self, threshold: float):
        import sherpa_onnx

        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", prefix="zola-sweep-", delete=False, encoding="utf-8",
        )
        handle.write(_KEYWORD_LINE)
        handle.close()
        self._path = handle.name
        self._spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(MODELS / "tokens.txt"),
            encoder=_model_file("encoder"),
            decoder=_model_file("decoder"),
            joiner=_model_file("joiner"),
            keywords_file=self._path,
            keywords_threshold=float(threshold),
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


def _windows(marks: list[dict], duration: float):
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


def _wake(spotters: dict[float, Spotter], frame: int) -> dict:
    pcm, rate = read_wav(WAV)
    payload = json.loads(MARKS.read_text(encoding="utf-8"))
    windows = _windows(payload["marks"], pcm.size / rate)
    found = {threshold: [] for threshold in spotters}
    for kind, index, start_s, end_s in windows:
        a = int(start_s * rate)
        b = min(pcm.size, int(end_s * rate))
        audio = pcm[a:b]
        for spotter in spotters.values():
            spotter.reset()
        hits = {threshold: [] for threshold in spotters}
        for pos in range(0, audio.size, frame):
            chunk = audio[pos:pos + frame]
            if chunk.size == 0:
                continue
            end_t = start_s + (pos + chunk.size) / rate
            for threshold, spotter in spotters.items():
                if spotter.accept(chunk, rate):
                    hits[threshold].append(end_t)
        for threshold, times in hits.items():
            if times:
                found[threshold].append({
                    "kind": kind, "index": index, "detector_s": times[-1], "fires": len(times),
                })
    return found


def _false_files(spotters: dict[float, Spotter]) -> dict[float, dict[str, int]]:
    counts = {threshold: {} for threshold in spotters}
    for rel, _digest in FILES:
        pcm, rate = read_wav(RUNS / rel)
        for spotter in spotters.values():
            spotter.reset()
        fires = {threshold: 0 for threshold in spotters}
        step = 1600
        for pos in range(0, pcm.size, step):
            chunk = pcm[pos:pos + step]
            for threshold, spotter in spotters.items():
                if spotter.accept(chunk, rate):
                    fires[threshold] += 1
        for threshold, count in fires.items():
            counts[threshold][rel] = count
        print("file_done " + rel.replace("\\", "/"), flush=True)
    return counts


def main() -> int:
    spotters = {threshold: Spotter(threshold) for threshold in THRESHOLDS}
    try:
        started = time.perf_counter()
        found = _wake(spotters, 1600)
        print(f"wake_s {time.perf_counter() - started:.1f}", flush=True)
        for threshold, rows in found.items():
            paused = sum(1 for row in rows if row["kind"] == "paused_phrase")
            continuous = sum(1 for row in rows if row["kind"] == "continuous")
            print(f"threshold {threshold:.2f} paused {paused} of 10 continuous {continuous} of 10", flush=True)
        false_counts = _false_files(spotters)
        print(f"files_s {time.perf_counter() - started:.1f}", flush=True)
        payload = {}
        for threshold in THRESHOLDS:
            per_file = false_counts[threshold]
            payload[f"{threshold:.2f}"] = {
                "detections": found[threshold],
                "false_files": per_file,
                "false_total": int(sum(per_file.values())),
            }
            print(f"threshold {threshold:.2f} false_files {sum(per_file.values())}", flush=True)
        OUT.write_text(json.dumps(payload), encoding="utf-8")
        print(f"wrote {OUT}", flush=True)
        return 0
    finally:
        for spotter in spotters.values():
            spotter.close()


if __name__ == "__main__":
    sys.exit(main())
