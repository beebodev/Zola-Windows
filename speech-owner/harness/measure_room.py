"""Ten minutes of live room audio into four spotters. Nothing is saved. Counts only."""

from __future__ import annotations

import queue
import sys
import time

from harness.measure_clock_rerun import _tell, _zola_running
from harness.measure_sweep import THRESHOLDS, Spotter
from wasapi.capture import MicCapture

SECONDS = 600.0


def main() -> int:
    _tell(
        "Ten minutes of normal room sound, for false-wake counts.\n\n"
        "The microphone audio is not saved. Click OK to start."
    )
    if _zola_running():
        _tell("Zola is running. The room count will not start.")
        print("detector running", flush=True)
        return 5
    print("detector none", flush=True)
    spotters = {threshold: Spotter(threshold) for threshold in THRESHOLDS}
    pending: queue.Queue = queue.Queue()

    def on_packet(packet) -> None:
        pending.put(packet.pcm.copy())

    mic = MicCapture(on_packet)
    try:
        mic.open()
        print(f"raw_applied {int(bool(mic.raw_applied))} rate {mic.native_rate}", flush=True)
        mic.start()
        started = time.perf_counter()
        decode_s = 0.0
        audio_samples = 0
        fires = {threshold: 0 for threshold in spotters}
        while time.perf_counter() - started < SECONDS:
            try:
                chunk = pending.get(timeout=0.05)
            except queue.Empty:
                continue
            audio_samples += int(chunk.size)
            t0 = time.perf_counter()
            for threshold, spotter in spotters.items():
                if spotter.accept(chunk, mic.native_rate):
                    fires[threshold] += 1
            decode_s += time.perf_counter() - t0
        wall = time.perf_counter() - started
        audio_s = audio_samples / max(1, mic.native_rate)
        for threshold in spotters:
            print(f"threshold {threshold:.2f} room_fires {fires[threshold]}", flush=True)
        print(
            f"wall_s {wall:.1f} audio_s {audio_s:.1f} decode_s {decode_s:.1f} "
            f"queued_left {pending.qsize()}",
            flush=True,
        )
        return 0
    finally:
        try:
            mic.close()
        except Exception:
            pass
        for spotter in spotters.values():
            spotter.close()


if __name__ == "__main__":
    sys.exit(main())
