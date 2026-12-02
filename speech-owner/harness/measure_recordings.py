"""Phase 3 measurements on the approved local recordings.

Prints counts, durations, and times. Does not print transcript text or token text.
"""

from __future__ import annotations

import ctypes
import hashlib
import statistics
import time
import wave
from pathlib import Path

import numpy as np

from listener.kws import KeywordSpotter
from listener.stt import ParakeetFinal
from listener.vad import SileroVad
from listen_config import SAMPLE_RATE, VAD_WINDOW

SPIKE = Path(r"C:\Users\test\Dev\zola-spikes\speech-spike-2\runs")
MODELS = Path(__import__("os").environ["LOCALAPPDATA"]) / "ZolaSpeechModels"
PHRASE = "heyzola"
PAUSED_GAP_S = 0.4

FILES = (
    ("LINES-1/mic_raw.wav", "78895a803f9dafafeaf67a87e4dd1abb6080964d8d2fa5bf8471a0a507c27240"),
    ("LINES-1/mic.wav", "1262b5047e428b0e87ffa47ccba8408f804d7be4e6b5d77b43df9c5885a4e354"),
    ("LINES-2/mic_raw.wav", "bafdf9f6bbcad54378a6c9c0ca915b268b46794e715c00fab138b0e32334f51a"),
    ("LINES-2/mic.wav", "0c8663785e639162eec72eaacc5df2dd89e7123ec77a9c866becc385666070b1"),
    ("PHASE3-1/mic_raw.wav", "ca513bdc6210ff343ee02bf99b0d382383023fcf7d0cefb3582e1bcb6217b744"),
    ("PHASE3-2/mic_raw.wav", "09c555969f87e481c51456d31e1b394c5dbc8354a67d1c9ec87be1d8c951246f"),
    ("PHASE3-3/mic_raw.wav", "534553098bf6740ae48e022d47d44aa42265ca2c8b809520b279b28fe56c5e47"),
)


def rss_bytes() -> int:
    class Counters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_int
    ok = psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb)
    if not ok:
        raise OSError(ctypes.get_last_error(), "memory counters unavailable")
    return int(counters.WorkingSetSize)


def resample_bandlimited(pcm: np.ndarray, src: int, dst: int) -> np.ndarray:
    """FFT resample. Used only when a file is not already at the model rate."""
    if src == dst:
        return np.ascontiguousarray(pcm)
    n_out = max(1, int(round(pcm.size * dst / src)))
    spec = np.fft.rfft(pcm.astype(np.float64))
    n_spec = n_out // 2 + 1
    if n_spec < spec.size:
        spec = spec[:n_spec]
    else:
        spec = np.pad(spec, (0, n_spec - spec.size))
    out = np.fft.irfft(spec, n=n_out)
    out *= n_out / max(1, pcm.size)
    return np.ascontiguousarray(np.clip(np.rint(out), -32768, 32767).astype(np.int16))


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Native samples and rate. No resampling. Callers that need 16 kHz band-limit first."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
    if channels > 1:
        pcm = pcm.reshape(-1, channels)[:, 0]
    return np.ascontiguousarray(pcm), int(rate)


def segments(vad: SileroVad, pcm: np.ndarray) -> list[tuple[int, int]]:
    vad.reset()
    speech = False
    start = 0
    last = 0
    out = []
    silence_need = int(0.3 * SAMPLE_RATE)
    min_speech = int(0.16 * SAMPLE_RATE)
    run = 0
    for index in range(0, pcm.size - VAD_WINDOW, VAD_WINDOW):
        window = pcm[index:index + VAD_WINDOW].astype(np.float32) / 32768.0
        is_speech = vad.is_speech(window)
        if is_speech:
            if not speech:
                start = index
                run = 0
            run += VAD_WINDOW
            last = index + VAD_WINDOW
            speech = True
        elif speech and index + VAD_WINDOW - last >= silence_need:
            if run >= min_speech:
                pad = int(0.2 * SAMPLE_RATE)
                out.append((max(0, start - int(0.3 * SAMPLE_RATE)), min(pcm.size, last + pad)))
            speech = False
    if speech and run >= min_speech:
        out.append((max(0, start - int(0.3 * SAMPLE_RATE)), pcm.size))
    return out


def phrase_times(tokens: list[str], times: list[float]) -> tuple[float, float | None] | None:
    pieces = []
    for token in tokens:
        pieces.append("".join(ch for ch in token.lower().replace("▁", "") if ch.isalpha()))
    for start in range(len(pieces)):
        joined = ""
        for end in range(start, min(start + 8, len(pieces))):
            joined += pieces[end]
            if joined == PHRASE:
                nxt = times[end + 1] if end + 1 < len(times) else None
                return times[end], nxt
            if not PHRASE.startswith(joined):
                break
    return None


def main() -> int:
    for rel, digest in FILES:
        path = SPIKE / rel
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != digest:
            print(f"hash_mismatch {rel}")
            return 1
        print(f"hash_ok {rel} bytes {path.stat().st_size}", flush=True)
    vad = SileroVad(MODELS / "silero_vad.onnx")
    kws = KeywordSpotter(MODELS / "kws")
    stt = ParakeetFinal(MODELS / "parakeet")
    print(f"rss_idle_bytes {rss_bytes()}", flush=True)
    started = time.process_time()
    wall = time.perf_counter()
    silence = np.zeros(SAMPLE_RATE * 2, dtype=np.int16)
    kws.accept(silence)
    cpu = (time.process_time() - started) / max(1e-6, time.perf_counter() - wall)
    print(f"kws_idle_cpu {cpu:.3f}", flush=True)
    peak = rss_bytes()
    paused = []
    continuous = []
    no_follow = []
    unmatched = 0
    for rel, _digest in FILES:
        pcm, rate = read_wav(SPIKE / rel)
        kws.reset()
        fires = []
        for start in range(0, pcm.size, 1600):
            chunk = pcm[start:start + 1600]
            if kws.accept(chunk, rate):
                fires.append((start + chunk.size) / rate)
        heard = resample_bandlimited(pcm, rate, SAMPLE_RATE) if rate != SAMPLE_RATE else pcm
        file_paused = 0
        file_continuous = 0
        file_none = 0
        file_unmatched = 0
        for detector_s in fires:
            a = max(0, int((detector_s - 1.5) * SAMPLE_RATE))
            b = min(heard.size, int((detector_s + 1.0) * SAMPLE_RATE))
            times, tokens = stt.token_times(heard[a:b])
            peak = max(peak, rss_bytes())
            found = phrase_times(tokens, times) if len(times) == len(tokens) and times else None
            if found is None:
                file_unmatched += 1
                unmatched += 1
                continue
            phrase_end, nxt = found
            phrase_end_s = a / SAMPLE_RATE + phrase_end
            offset = detector_s - phrase_end_s
            if nxt is None:
                file_none += 1
                no_follow.append(offset)
            else:
                gap = nxt - phrase_end
                if gap >= PAUSED_GAP_S:
                    file_paused += 1
                    paused.append((offset, gap))
                else:
                    file_continuous += 1
                    continuous.append((offset, gap))
        spans = segments(vad, heard)
        compute = []
        for start, end in spans:
            _text, seconds = stt.transcribe(heard[start:end])
            compute.append(seconds)
            peak = max(peak, rss_bytes())
        med = statistics.median(compute) if compute else 0.0
        worst = max(compute) if compute else 0.0
        print(
            f"file {rel} seconds {heard.size / SAMPLE_RATE:.3f} rate {rate} wakes {len(fires)} "
            f"paused {file_paused} continuous {file_continuous} no_following {file_none} "
            f"unmatched {file_unmatched} finals {len(compute)} "
            f"s3_median_s {med:.3f} s3_worst_s {worst:.3f} s3_sum_s {sum(compute):.3f}",
            flush=True,
        )
    def _median(rows, index):
        return statistics.median([row[index] for row in rows]) if rows else None

    print(f"paused_n {len(paused)} continuous_n {len(continuous)} no_following_n {len(no_follow)} unmatched {unmatched}")
    print(f"paused_gap_s {PAUSED_GAP_S}")
    if paused:
        print(f"paused_offset_median_s {_median(paused, 0):.3f} paused_offset_worst_s {max(row[0] for row in paused):.3f}")
    if continuous:
        print(f"continuous_offset_median_s {_median(continuous, 0):.3f} continuous_offset_worst_s {max(row[0] for row in continuous):.3f}")
    if no_follow:
        print(f"no_following_offset_median_s {statistics.median(no_follow):.3f}")
    print(f"rss_peak_bytes {peak}")
    print(f"rss_after_bytes {rss_bytes()}")
    kws.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
