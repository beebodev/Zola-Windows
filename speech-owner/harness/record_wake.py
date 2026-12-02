"""Record the approved wake lines from the owner capture path.

The wav and the numeric mark file stay under %LOCALAPPDATA%\\ZolaSpeechFixtures.
Neither is committed. The mark file has times and section kinds, not the lines.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import threading
import time
import tkinter as tk
import wave
from pathlib import Path

import numpy as np

from wasapi.capture import MicCapture

OUT_DIR = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechFixtures"
WAV_PATH = OUT_DIR / "wake_brian_2026-12-01.wav"
MARK_PATH = OUT_DIR / "wake_brian_2026-12-01.marks.json"

PAUSED_FOLLOW = (
    "What time is it?",
    "What's the weather?",
    "Read my email.",
    "Monday works.",
    "Actually, never mind.",
)
CONTINUOUS = (
    "Hey Zola, what time is it?",
    "Hey Zola, what's the weather?",
    "Hey Zola, read my email.",
    "Hey Zola, Monday works.",
    "Hey Zola, actually, never mind.",
)


def _tell(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "Zola wake recording", 0x40)


def main() -> int:
    _tell(
        "Wake-line recording is next.\n\n"
        "A line will appear. Read it aloud, then wait for the next line.\n"
        "Ten with a pause after the name, then ten in one breath.\n\n"
        "Click OK to begin."
    )
    chunks: list[np.ndarray] = []
    origin = {"t0": None}
    lock = threading.Lock()

    def on_packet(packet) -> None:
        with lock:
            if origin["t0"] is None:
                origin["t0"] = int(packet.t0_ns)
            chunks.append(np.array(packet.pcm, dtype=np.int16, copy=True))

    mic = MicCapture(on_packet)
    mic.open()
    marks: list[dict] = []
    done = threading.Event()

    root = tk.Tk()
    root.title("Zola wake recording")
    root.attributes("-topmost", True)
    root.geometry("900x220+80+80")
    label = tk.Label(root, text="Stay quiet for a moment.", font=("Segoe UI", 28), wraplength=860)
    label.pack(expand=True, fill="both", padx=16, pady=16)

    def stamp(kind: str, index: int) -> None:
        with lock:
            if origin["t0"] is None or not chunks:
                t_s = 0.0
            else:
                frames = sum(int(chunk.size) for chunk in chunks)
                t_s = frames / mic.native_rate
        marks.append({"kind": kind, "index": index, "t_s": round(t_s, 3)})

    steps: list[tuple[str, str, int, int]] = [("ready", "Get ready.", 0, 1500)]
    for index in range(10):
        steps.append(("paused_phrase", "Hey Zola.", index, 1200))
        steps.append(("paused_follow", PAUSED_FOLLOW[index % 5], index, 3200))
    for index in range(10):
        steps.append(("continuous", CONTINUOUS[index % 5], index, 4000))
    steps.append(("done", "Done. You can stop.", 0, 800))

    cursor = {"i": 0}

    def advance() -> None:
        if cursor["i"] >= len(steps):
            done.set()
            root.destroy()
            return
        kind, text, index, wait_ms = steps[cursor["i"]]
        cursor["i"] += 1
        label.config(text=text)
        if kind != "ready" and kind != "done":
            stamp(kind, index)
        root.after(wait_ms, advance)

    try:
        mic.start()
        root.after(400, advance)
        root.mainloop()
        done.wait(timeout=5)
    finally:
        mic.close()

    audio = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.int16)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with wave.open(str(WAV_PATH), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(mic.native_rate)
        handle.writeframes(audio.tobytes())
    digest = hashlib.sha256(WAV_PATH.read_bytes()).hexdigest()
    duration = audio.size / max(1, mic.native_rate)
    MARK_PATH.write_text(
        json.dumps(
            {
                "rate": mic.native_rate,
                "raw_applied": bool(mic.raw_applied),
                "duration_s": round(duration, 3),
                "sha256": digest,
                "marks": marks,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"sha256 {digest}", flush=True)
    print(f"duration_s {duration:.3f}", flush=True)
    print(f"rate {mic.native_rate}", flush=True)
    print(f"raw_applied {int(bool(mic.raw_applied))}", flush=True)
    print(f"bytes {WAV_PATH.stat().st_size}", flush=True)
    print(f"marks {len(marks)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
