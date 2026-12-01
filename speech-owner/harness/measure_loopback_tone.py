"""Loopback and mic together, ten 1 kHz bursts. Numbers only. No floor is chosen here."""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import POINTER
from pathlib import Path

import comtypes
import numpy as np

from common.clock import now_ns, qpc_100ns_to_ns
from harness.measure_clock_rerun import ISimpleAudioVolume, _tell, _zola_running
from wasapi import comdefs as C
from wasapi.capture import Captured, MicCapture
from wasapi.render import WasapiRenderer

RATE = 24000
TONE_S = 0.040
ANALYSIS_BEFORE_S = 0.15
ANALYSIS_AFTER_S = 1.55
SERIES = range(-100, 1501, 10)
OUT = Path(r"C:\Users\test\Dev\zola-spikes\sp1-t2-measure\loopback_levels.txt")


class LoopbackCapture:
    """Render-endpoint loopback. RAW is not requested on this stream."""

    def __init__(self, on_packet):
        self._on_packet = on_packet
        self.native_rate = 16000
        self.raw_applied = False
        self._client = None
        self._capture = None
        self._format = None
        self._stop = threading.Event()
        self._thread = None

    def open(self) -> None:
        C.com_init_thread()
        enum = C.create_enumerator()
        device = C.get_default_endpoint(C.eRender, C.eConsole, enum)
        client = C.activate(device, C.IAudioClient)
        mix_ptr = client.GetMixFormat()
        try:
            fmt = C.make_pcm16_format(16000, 1)
            flags = (
                C.AUDCLNT_STREAMFLAGS_LOOPBACK
                | C.AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM
                | C.AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY
            )
            client.Initialize(
                C.AUDCLNT_SHAREMODE_SHARED, flags, 10_000_000, 0, ctypes.byref(fmt), None,
            )
        finally:
            C.co_task_mem_free(mix_ptr)
        self._format = {
            "sample_rate": 16000, "channels": 1, "bits_per_sample": 16,
            "is_float": False, "block_align": 2,
        }
        self._client = client
        self._capture = C.get_service(client, C.IAudioCaptureClient)
        self.native_rate = 16000

    def start(self) -> None:
        self._stop.clear()
        self._client.Start()
        self._thread = threading.Thread(target=self._pump, name="wasapi-loopback", daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._client is not None:
            try:
                self._client.Stop()
            except comtypes.COMError:
                pass
        self._capture = None
        self._client = None

    def _pump(self) -> None:
        C.com_init_thread()
        while not self._stop.is_set():
            self._drain()
            self._stop.wait(0.005)

    def _drain(self) -> None:
        cc = self._capture
        if cc is None:
            return
        while cc.GetNextPacketSize() > 0:
            ptr, n, flags, dev_pos, qpc = cc.GetBuffer()
            arrival = now_ns()
            if n == 0:
                break
            try:
                pcm = self._to_int16(ptr, n, flags)
            finally:
                cc.ReleaseBuffer(n)
            qpc_ns = qpc_100ns_to_ns(qpc)
            duration = int(n) * 1_000_000_000 // max(1, self.native_rate)
            timestamp_error = bool(flags & C.AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR)
            if timestamp_error:
                start = arrival - duration
                lag = 0
            else:
                start = qpc_ns
                lag = arrival - qpc_ns - duration
            packet = Captured(
                pcm=pcm, t0_ns=int(start), n_frames=int(n), flags=int(flags),
                device_position=int(dev_pos), arrival_ns=int(arrival), qpc_ns=int(qpc_ns),
                mapping_lag_ns=int(lag),
                silent=bool(flags & C.AUDCLNT_BUFFERFLAGS_SILENT),
                discontinuity=bool(flags & C.AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY),
                timestamp_error=timestamp_error,
            )
            self._on_packet(packet)

    def _to_int16(self, ptr, n_frames: int, flags: int) -> np.ndarray:
        if flags & C.AUDCLNT_BUFFERFLAGS_SILENT:
            return np.zeros(n_frames, dtype=np.int16)
        block = int(self._format["block_align"])
        raw = ctypes.string_at(ctypes.cast(ptr, ctypes.c_void_p).value, n_frames * block)
        audio = np.frombuffer(raw, dtype="<i2")
        return np.array(audio, dtype=np.int16, copy=True)


def _band_power(samples: np.ndarray, rate: int, freq: float = 1000.0) -> float:
    if samples.size == 0:
        return 0.0
    n = np.arange(samples.size, dtype=np.float64)
    kernel = np.exp(-2j * np.pi * freq * n / rate)
    return float(np.abs(np.dot(samples.astype(np.float64), kernel)) ** 2)


def _place(packets: list, rate: int, t0_ns: int, t1_ns: int) -> np.ndarray:
    n = max(1, int((t1_ns - t0_ns) * rate / 1_000_000_000))
    buf = np.zeros(n, dtype=np.float64)
    for packet in packets:
        start = int((packet.t0_ns - t0_ns) * rate / 1_000_000_000)
        pcm = packet.pcm.astype(np.float64)
        a = max(0, start)
        b = min(n, start + pcm.size)
        if b > a:
            src = a - start
            buf[a:b] = pcm[src:src + (b - a)]
    return buf


def _median_power(packets: list, rate: int, t0_ns: int, t1_ns: int) -> float:
    buf = _place(packets, rate, t0_ns, t1_ns)
    win = int(round(0.050 * rate))
    hop = int(round(0.010 * rate))
    powers = []
    for start in range(0, max(0, buf.size - win), hop):
        powers.append(_band_power(buf[start:start + win], rate))
    if not powers:
        return 0.0
    return float(np.median(powers))


def _series(buf: np.ndarray, rate: int, origin_ns: int, drain_ns: int) -> list[float | None]:
    win = int(round(0.050 * rate))
    out: list[float | None] = []
    for ms in SERIES:
        end_s = (drain_ns - origin_ns) / 1_000_000_000 + ms / 1000.0
        end_i = int(round(end_s * rate))
        start_i = end_i - win
        if start_i < 0 or end_i > buf.size:
            out.append(None)
            continue
        out.append(_band_power(buf[start_i:end_i], rate))
    return out


def _runs(levels: list[float | None], threshold: float) -> list[tuple[int, int]]:
    times = list(SERIES)
    hot = [i for i, value in enumerate(levels) if value is not None and value >= threshold]
    if not hot:
        return []
    groups = [[hot[0]]]
    for index in hot[1:]:
        if times[index] - times[groups[-1][-1]] <= 20:
            groups[-1].append(index)
        else:
            groups.append([index])
    return [(group[0], group[-1]) for group in groups]


def _db(power: float, peak: float) -> float:
    if power <= 0.0 or peak <= 0.0:
        return -120.0
    return float(10.0 * np.log10(power / peak))


def _drain_until(renderer: WasapiRenderer, target: int) -> int | None:
    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        reading = renderer.read_clock()
        if reading.frames >= target:
            late = int(reading.frames - target)
            return int(reading.qpc_ns) - late * 1_000_000_000 // RATE
        time.sleep(0.002)
    return None


def main() -> int:
    _tell(
        "Ten short beeps, with the render loopback and the mic recorded together.\n\n"
        "Stay silent. Click OK when the room is quiet."
    )
    if _zola_running():
        _tell("Zola is running. Beeps will not start.")
        print("detector running", flush=True)
        return 5
    print("detector none", flush=True)
    mic_packets: list = []
    loop_packets: list = []
    lock = threading.Lock()

    def on_mic(packet) -> None:
        with lock:
            mic_packets.append(packet)

    def on_loop(packet) -> None:
        with lock:
            loop_packets.append(packet)

    mic = MicCapture(on_mic)
    loop = LoopbackCapture(on_loop)
    renderer = WasapiRenderer(auto_open=False)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        mic.open()
        loop.open()
        renderer.open()
        renderer.start()
        loop.start()
        mic.start()
        print(
            f"raw_applied {int(bool(mic.raw_applied))} mic_rate {mic.native_rate} "
            f"loop_rate {loop.native_rate}",
            flush=True,
        )
        volume = C.get_service(renderer.client, ISimpleAudioVolume)
        volume.SetMasterVolume(0.25, ctypes.byref(comtypes.GUID()))
        time.sleep(0.2)
        noise_mark = now_ns()
        renderer.write(np.zeros(int(1.5 * RATE), dtype=np.int16).tobytes())
        time.sleep(1.2)
        noise_end = now_ns() - int(0.15 * 1_000_000_000)
        noise_start = noise_mark + int(0.25 * 1_000_000_000)
        with lock:
            mic_noise = _median_power(mic_packets, mic.native_rate, noise_start, noise_end)
            loop_noise = _median_power(loop_packets, loop.native_rate, noise_start, noise_end)
        print(f"noise_power mic {mic_noise:.6e} loopback {loop_noise:.6e}", flush=True)
        tone_n = int(TONE_S * RATE)
        tone = (np.sin(2 * np.pi * 1000 * np.arange(tone_n) / RATE) * 16000).astype(np.int16)
        rows = []
        summaries = []
        for index in range(10):
            before = renderer.stream_frames_total
            renderer.write(tone.tobytes())
            target = before + tone_n
            renderer.write(np.zeros(int(2.0 * RATE), dtype=np.int16).tobytes())
            drain_ns = _drain_until(renderer, target)
            if drain_ns is None:
                print(f"burst {index} drain_timeout", flush=True)
                continue
            while now_ns() < drain_ns + int(ANALYSIS_AFTER_S * 1_000_000_000):
                time.sleep(0.01)
            origin = drain_ns - int(ANALYSIS_BEFORE_S * 1_000_000_000)
            end = drain_ns + int(ANALYSIS_AFTER_S * 1_000_000_000)
            with lock:
                mic_buf = _place(mic_packets, mic.native_rate, origin, end)
                loop_buf = _place(loop_packets, loop.native_rate, origin, end)
            mic_power = _series(mic_buf, mic.native_rate, origin, drain_ns)
            loop_power = _series(loop_buf, loop.native_rate, origin, drain_ns)
            mic_peak = max((p for p in mic_power if p is not None), default=0.0)
            loop_peak = max((p for p in loop_power if p is not None), default=0.0)
            mic_db = [None if p is None else _db(p, mic_peak) for p in mic_power]
            loop_db = [None if p is None else _db(p, mic_peak) for p in loop_power]
            mic_own = mic_db
            loop_own = [None if p is None else _db(p, loop_peak) for p in loop_power]
            mic_thr = max(_db(mic_noise, mic_peak) + 10.0, -40.0)
            loop_thr = max(_db(loop_noise, loop_peak) + 10.0, -40.0)
            mic_run = _runs(mic_own, mic_thr)
            loop_run = _runs(loop_own, loop_thr)
            mic_beep, mic_returns, mic_held = _split(mic_run, mic_db)
            loop_beep, loop_returns, loop_held = _split(loop_run, loop_db)
            print(
                f"burst {index} mic_peak_power {mic_peak:.6e} loop_peak_power {loop_peak:.6e} "
                f"mic_thr_db {mic_thr:.1f} loop_thr_db {loop_thr:.1f} "
                f"mic_beep {mic_beep} mic_returns {len(mic_returns)} mic_held {mic_held} "
                f"loop_beep {loop_beep} loop_returns {len(loop_returns)} loop_held {loop_held}",
                flush=True,
            )
            if mic_returns:
                print("burst %d mic_return_ms %s" % (index, ",".join(str(v) for v in mic_returns)), flush=True)
            if loop_returns:
                print("burst %d loop_return_ms %s" % (index, ",".join(str(v) for v in loop_returns)), flush=True)
            for ms, ldb, mdb in zip(SERIES, loop_db, mic_db):
                rows.append(
                    f"burst {index} t_ms {ms} lb {ldb if ldb is None else f'{ldb:.1f}'} "
                    f"mic {mdb if mdb is None else f'{mdb:.1f}'}"
                )
            summaries.append((mic_returns, loop_returns, mic_beep, loop_beep, mic_db, loop_db))
        OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")
        any_loop = any(item[1] for item in summaries)
        any_mic = any(item[0] for item in summaries)
        beep_loop = sum(item[3] for item in summaries)
        if any_loop:
            verdict = "loopback"
        elif any_mic:
            verdict = "mic"
        elif beep_loop < 8:
            verdict = "loopback_deaf"
        else:
            verdict = "neither"
        print(f"bursts {len(summaries)} loop_beep {beep_loop} verdict {verdict}", flush=True)
        for ms in (0, 100, 200, 400, 800, 1200):
            slot = list(SERIES).index(ms)
            mic_vals = [item[4][slot] for item in summaries if item[4][slot] is not None]
            loop_vals = [item[5][slot] for item in summaries if item[5][slot] is not None]
            mic_med = float(np.median(mic_vals)) if mic_vals else float("nan")
            loop_med = float(np.median(loop_vals)) if loop_vals else float("nan")
            print(f"profile t_ms {ms} loop_median_db {loop_med:.1f} mic_median_db {mic_med:.1f}", flush=True)
        return 3 if verdict == "loopback" else 0
    finally:
        try:
            mic.close()
        except Exception:
            pass
        try:
            loop.close()
        except Exception:
            pass
        try:
            renderer.close()
        except Exception:
            pass


def _split(runs: list[tuple[int, int]], levels: list[float | None]) -> tuple[int, list[int], int]:
    times = list(SERIES)
    if not runs:
        return 0, [], 0
    peak_i = max(range(len(levels)), key=lambda i: -1e9 if levels[i] is None else levels[i])
    beep = None
    for run in runs:
        if run[0] <= peak_i <= run[1]:
            beep = run
            break
    if beep is None:
        beep = runs[0]
    later = [times[start] for start, _end in runs if start > beep[1] and times[start] - times[beep[1]] > 20]
    held = 1 if times[beep[1]] >= 1400 else 0
    return 1, later, held


if __name__ == "__main__":
    sys.exit(main())
