"""Owner idle CPU with the keyword spotter fed at the live rate. Does not change threading."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

from listener.kws import KeywordSpotter

MODELS = Path(__import__("os").environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "kws"
RATE = 16000


def _run(kws: KeywordSpotter, seconds: float, source) -> float:
    started_cpu = time.process_time()
    started = time.perf_counter()
    fed = 0
    while True:
        elapsed = time.perf_counter() - started
        if elapsed >= seconds:
            break
        due = int(elapsed * RATE) - fed
        if due <= 0:
            time.sleep(0.004)
            continue
        chunk = source(due)
        if chunk.size:
            kws.accept(chunk, RATE)
            fed += int(chunk.size)
    wall = time.perf_counter() - started
    return (time.process_time() - started_cpu) / wall


def main() -> int:
    kws = KeywordSpotter(MODELS)
    silence_cpu = _run(kws, 60.0, lambda n: np.zeros(n, dtype=np.int16))
    print(f"silence_cpu {silence_cpu:.3f}", flush=True)
    import ctypes
    ctypes.windll.user32.MessageBoxW(
        None,
        "One quiet minute for the room-audio measurement.\n\nStay silent. Click OK to start.",
        "Zola idle measurement",
        0x40,
    )

    from wasapi.capture import MicCapture

    chunks: list[np.ndarray] = []

    def on_packet(packet) -> None:
        chunks.append(np.array(packet.pcm, dtype=np.int16, copy=True))

    mic = MicCapture(on_packet)
    mic.open()
    print(f"capture_rate {mic.native_rate} raw {int(bool(mic.raw_applied))}", flush=True)
    mic.start()
    try:
        cursor = {"n": 0}

        def take(due: int) -> np.ndarray:
            del due
            if cursor["n"] >= len(chunks):
                return np.zeros(0, dtype=np.int16)
            part = chunks[cursor["n"]]
            cursor["n"] += 1
            return part

        room_cpu = _run(kws, 60.0, take)
    finally:
        mic.close()
    print(f"room_cpu {room_cpu:.3f}", flush=True)
    kws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
