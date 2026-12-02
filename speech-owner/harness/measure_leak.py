"""Zira lines on the owner render stream. VAD and S3 on the mic after drain. Counts only."""

from __future__ import annotations

import ctypes
import math
import os
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import comtypes
import numpy as np

from common.clock import now_ns
from harness.measure_clock_rerun import ISimpleAudioVolume, _tell, _zola_running
from harness.measure_recordings import read_wav, resample_bandlimited
from listen_config import SAMPLE_RATE, VAD_WINDOW
from listener.stt import ParakeetFinal
from listener.vad import SileroVad
from wasapi import comdefs as C
from wasapi.capture import MicCapture
from wasapi.render import WasapiRenderer

RATE = 24000
TAIL_S = 0.220
WINDOW_S = 1.5
FLOOR_LIMIT_S = 0.400
MARGIN_S = 10.4e-6
MODELS = Path(os.environ["LOCALAPPDATA"]) / "ZolaSpeechModels"

# Synthetic prompts. Not a transcript of anyone, and not written to the progress doc.
LINES = [
    "The red cup is on the table.",
    "Please open the window.",
    "Lunch is soup and bread.",
    "The keys are by the door.",
    "Turn the lamp off.",
    "A blue pen is in the drawer.",
    "The meeting is at noon.",
    "Water the plant today.",
    "The book is on the chair.",
    "Set the alarm for seven.",
    "The cat is on the mat.",
    "Bring a coat for later.",
    "The road is clear today.",
    "Leave the note on the desk.",
    "The soup needs more salt.",
    "Close the gate behind you.",
    "The bus leaves at four.",
    "Put the box on the shelf.",
    "The light is too bright.",
    "Dinner is ready now.",
]


def _synthesize(text: str, dest: Path) -> None:
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.SelectVoice('Microsoft Zira Desktop'); "
        "$line = [Console]::In.ReadToEnd(); "
        "$synth.SetOutputToWaveFile($env:ZOLA_LEAK_WAV); "
        "$synth.Speak($line); "
        "$synth.Dispose()"
    )
    env = os.environ.copy()
    env["ZOLA_LEAK_WAV"] = str(dest)
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        input=text, text=True, encoding="utf-8", capture_output=True, env=env, check=False,
    )
    if done.returncode != 0 or not dest.is_file():
        raise RuntimeError(f"zira_exit {done.returncode}")


def _trim_silence(pcm: np.ndarray) -> np.ndarray:
    hot = np.flatnonzero(np.abs(pcm.astype(np.int32)) > 400)
    if hot.size == 0:
        return pcm[:1]
    return pcm[:int(hot[-1]) + 1]


def _place(packets: list, rate: int, t0_ns: int, n: int) -> np.ndarray:
    buf = np.zeros(n, dtype=np.int16)
    for packet in packets:
        start = int((packet.t0_ns - t0_ns) * rate / 1_000_000_000)
        pcm = packet.pcm
        a = max(0, start)
        b = min(n, start + pcm.size)
        if b > a:
            src = a - start
            buf[a:b] = pcm[src:src + (b - a)]
    return buf


def _drain(renderer: WasapiRenderer, target: int) -> int | None:
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        reading = renderer.read_clock()
        if reading.frames >= target:
            late = int(reading.frames - target)
            return int(reading.qpc_ns) - late * 1_000_000_000 // RATE
        time.sleep(0.002)
    return None


def _speech(vad: SileroVad, pcm: np.ndarray, origin_s: float) -> tuple[float | None, list[tuple[int, int]]]:
    """VAD across playback and the tail. Times are seconds after drain."""
    vad.reset()
    last = None
    spans = []
    run = None
    for index in range(0, pcm.size - VAD_WINDOW + 1, VAD_WINDOW):
        window = pcm[index:index + VAD_WINDOW].astype(np.float32) / 32768.0
        speech = bool(vad.is_speech(window))
        end = index + VAD_WINDOW
        end_s = origin_s + end / SAMPLE_RATE
        if speech:
            if end_s > 0.0:
                last = end_s
            if run is None:
                run = index
        elif run is not None:
            spans.append((run, index))
            run = None
    if run is not None:
        spans.append((run, pcm.size))
    return last, spans


def _p90(values: list[float]) -> float:
    ordered = sorted(values)
    rank = max(1, math.ceil(0.9 * len(ordered))) - 1
    return ordered[rank]


def main() -> int:
    _tell(
        "Twenty short synthetic sentences will play from this PC.\n\n"
        "The detector stays on through each line. Stay silent. Click OK when the room is quiet."
    )
    if _zola_running():
        _tell("Zola is running. The lines will not start.")
        print("detector running", flush=True)
        return 5
    print("detector none", flush=True)
    packets: list = []
    lock = threading.Lock()

    def on_packet(packet) -> None:
        with lock:
            packets.append(packet)

    mic = MicCapture(on_packet)
    renderer = WasapiRenderer(auto_open=False)
    vad = SileroVad(MODELS / "silero_vad.onnx")
    stt = ParakeetFinal(MODELS / "parakeet")
    ends: list[float] = []
    try:
        mic.open()
        renderer.open()
        renderer.start()
        mic.start()
        print(f"raw_applied {int(bool(mic.raw_applied))} mic_rate {mic.native_rate}", flush=True)
        volume = C.get_service(renderer.client, ISimpleAudioVolume)
        volume.SetMasterVolume(0.25, ctypes.byref(comtypes.GUID()))
        time.sleep(0.2)
        for index, line in enumerate(LINES):
            with tempfile.TemporaryDirectory() as folder:
                wav = Path(folder) / "line.wav"
                _synthesize(line, wav)
                pcm, src_rate = read_wav(wav)
            pcm = _trim_silence(pcm)
            if src_rate != RATE:
                pcm = resample_bandlimited(pcm, src_rate, RATE)
            before = renderer.stream_frames_total
            play_s = pcm.size / RATE
            renderer.write(pcm.tobytes())
            target = before + pcm.size
            renderer.write(np.zeros(int(1.8 * RATE), dtype=np.int16).tobytes())
            drain_ns = _drain(renderer, target)
            if drain_ns is None:
                print(f"line {index} drain_timeout", flush=True)
                ends.append(WINDOW_S)
                continue
            while now_ns() < drain_ns + int((WINDOW_S + 0.05) * 1_000_000_000):
                time.sleep(0.01)
            pre_s = play_s + 0.40
            origin_ns = drain_ns - int(pre_s * 1_000_000_000)
            n = int((pre_s + WINDOW_S) * mic.native_rate)
            with lock:
                audio = _place(packets, mic.native_rate, origin_ns, n)
            if mic.native_rate != SAMPLE_RATE:
                audio = resample_bandlimited(audio, mic.native_rate, SAMPLE_RATE)
            origin_s = -pre_s
            pre_n = int(round(pre_s * SAMPLE_RATE))
            pre_peak = int(np.max(np.abs(audio[:max(1, pre_n)]))) if audio.size else 0
            post = audio[max(0, pre_n):]
            post_peak = int(np.max(np.abs(post))) if post.size else 0
            last, spans = _speech(vad, audio, origin_s)
            token_count = 0
            for start, end in spans:
                times, tokens = stt.token_times(audio[start:end])
                segment_s = origin_s + start / SAMPLE_RATE
                for stamp, _token in zip(times, tokens):
                    if segment_s + stamp > TAIL_S:
                        token_count += 1
                del tokens
            mark = 0.0 if last is None else float(last)
            ends.append(mark)
            print(
                f"line {index} play_s {play_s:.2f} pre_peak {pre_peak} post_peak {post_peak} "
                f"vad_end_s {mark:.3f} vad_speech {int(last is not None)} "
                f"tokens_after_220 {token_count}",
                flush=True,
            )
        median = statistics.median(ends)
        worst = max(ends)
        print(
            f"n {len(ends)} median {median:.3f} p90 {_p90(ends):.3f} worst {worst:.3f}",
            flush=True,
        )
        if worst > FLOOR_LIMIT_S:
            print("PREROLL_FLOOR none reason worst_gt_400", flush=True)
            return 2
        floor = max(TAIL_S, worst) + MARGIN_S
        print(f"PREROLL_FLOOR_s {floor:.9f}", flush=True)
        return 0
    finally:
        try:
            mic.close()
        except Exception:
            pass
        try:
            renderer.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
