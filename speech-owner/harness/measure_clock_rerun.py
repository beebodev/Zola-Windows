"""Clean tone rerun. Dialog first, then the one-build detector, then beeps.

Reports contiguous decay. Does not change the endpoint or the system volume.
"""

from __future__ import annotations

import ctypes
import statistics
import subprocess
import sys
import time
from ctypes import POINTER

import comtypes
import numpy as np

from common.clock import now_ns, perf_minus_qpc_offset_ns
from wasapi import comdefs as C
from wasapi.capture import MicCapture
from wasapi.render import WasapiRenderer

RATE = 24000
TONE_S = 0.04
GAP_S = 1.5
WINDOW_S = 0.010
HOP_S = 0.005
MERGE_GAP_S = 0.020
TAIL_LIMIT_S = 0.400


class ISimpleAudioVolume(comtypes.IUnknown):
    _iid_ = comtypes.GUID("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
    _methods_ = [
        comtypes.COMMETHOD(
            [], ctypes.HRESULT, "SetMasterVolume",
            (["in"], ctypes.c_float, "level"),
            (["in"], POINTER(comtypes.GUID), "context"),
        ),
    ]


def _tell(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "Zola tone measurement", 0x40)


def _zola_running() -> bool:
    script = (
        "Import-Module 'C:\\Users\\test\\Dev\\zola-windows-sp1-t2\\tools\\test-gate\\TestGate.Common.psm1' -Force; "
        "if (Test-ZolaRunningForGate) { exit 1 } else { exit 0 }"
    )
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=False,
    )
    return done.returncode != 0


def _goertzel(samples: np.ndarray, rate: int, freq: float = 1000.0) -> float:
    coeff = 2.0 * np.cos(2.0 * np.pi * freq / rate)
    s1 = 0.0
    s2 = 0.0
    for sample in samples.astype(np.float64):
        s0 = sample + coeff * s1 - s2
        s2 = s1
        s1 = s0
    return s1 * s1 + s2 * s2 - coeff * s1 * s2


def _sysfx(device) -> str:
    key = C.PROPERTYKEY(C.GUID("{1da5d803-d492-4edd-8c23-e0c0ffee7f0e}"), 5)
    try:
        store = device.OpenPropertyStore(0)  # STGM_READ
        pv = store.GetValue(ctypes.byref(key))
    except Exception:
        return "unreadable"
    if int(pv.vt) != 19:
        return f"vt={int(pv.vt)}"
    value = ctypes.cast(ctypes.byref(pv.u), POINTER(ctypes.c_uint)).contents.value
    # 0 means enhancements are not disabled. 1 means the endpoint enhancements are off.
    return "enhancements_disabled" if value == 1 else "enhancements_enabled"


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * pct))))
    return ordered[index]


def _decay(times: list[float], powers: list[float], threshold: float, burst_start: float) -> tuple[float | None, int]:
    above = [t for t, power in zip(times, powers) if power >= threshold and t >= burst_start]
    if not above:
        return None, 0
    run_end = above[0]
    isolated = 0
    in_run = True
    previous = above[0]
    for stamp in above[1:]:
        if stamp - previous < MERGE_GAP_S:
            if in_run:
                run_end = stamp
            previous = stamp
            continue
        if in_run:
            in_run = False
        isolated += 1
        previous = stamp
    return run_end, isolated


def _run_set(renderer, mic, packets, volume: float, count: int, threshold: float, capture_rate: int) -> dict:
    volume_ctl = C.get_service(renderer.client, ISimpleAudioVolume)
    volume_ctl.SetMasterVolume(volume, ctypes.byref(comtypes.GUID()))
    win = max(1, int(WINDOW_S * capture_rate))
    hop = max(1, int(HOP_S * capture_rate))
    gaps = []
    isolated_total = 0
    unheard = 0
    for _ in range(count):
        cursor = len(packets)
        write_ns = now_ns()
        before = renderer.stream_frames_total
        tone_n = int(TONE_S * RATE)
        phase = np.arange(tone_n)
        tone = (np.sin(2 * np.pi * 1000 * phase / RATE) * 16000).astype(np.int16)
        renderer.write(tone.tobytes())
        target = before + tone_n
        renderer.write(np.zeros(int(0.9 * RATE), dtype=np.int16).tobytes())
        deadline = time.monotonic() + 2.0
        drain_ns = None
        while time.monotonic() < deadline:
            reading = renderer.read_clock()
            if reading.frames >= target:
                late = int(reading.frames - target)
                drain_ns = int(reading.qpc_ns) - late * 1_000_000_000 // RATE
                break
            time.sleep(0.002)
        if drain_ns is None:
            raise RuntimeError("drain timeout")
        while now_ns() < write_ns + int(GAP_S * 1_000_000_000):
            time.sleep(0.01)
        selected = packets[cursor:]
        if not selected:
            unheard += 1
            continue
        audio = np.concatenate([packet.pcm for packet in selected])
        origin = selected[0].t0_ns / 1_000_000_000
        times = []
        powers = []
        for start in range(0, max(0, audio.size - win), hop):
            powers.append(_goertzel(audio[start:start + win], capture_rate))
            times.append(origin + (start + win) / capture_rate)
        burst_start = write_ns / 1_000_000_000 - 0.05
        end, isolated = _decay(times, powers, threshold, burst_start)
        isolated_total += isolated
        if end is None:
            unheard += 1
            continue
        gaps.append(end - drain_ns / 1_000_000_000)
    return {
        "volume": volume,
        "count": count,
        "heard": len(gaps),
        "unheard": unheard,
        "isolated": isolated_total,
        "gaps": gaps,
    }


def _report(row: dict) -> None:
    gaps = row["gaps"]
    print(
        f"volume {row['volume']:.2f} heard {row['heard']} unheard {row['unheard']} "
        f"isolated_events {row['isolated']}",
        flush=True,
    )
    if not gaps:
        return
    print(f"decay_median_s {statistics.median(gaps):.6f}", flush=True)
    print(f"decay_p90_s {_percentile(gaps, 0.90):.6f}", flush=True)
    print(f"decay_worst_s {max(gaps):.6f}", flush=True)


def main() -> int:
    _tell(
        "The tone measurement is starting.\n\n"
        "Close stable Zola if it is open, then stay silent.\n\n"
        "Click OK when the room is quiet.\n"
        "About 50 short beeps at 25% volume, then 20 at 40%.\n"
        "A few minutes. No speech."
    )
    if _zola_running():
        _tell("Zola is still running. The one-build detector said so. Beeps will not start.")
        print("detector running", flush=True)
        return 5
    print("detector none", flush=True)
    print("starting beeps, stay silent", flush=True)
    packets: list = []

    def on_packet(packet) -> None:
        packets.append(packet)

    mic = MicCapture(on_packet)
    renderer = WasapiRenderer(auto_open=False)
    try:
        mic.open()
        renderer.open()
        renderer.start()
        mic.start()
        time.sleep(0.05)
        print(f"stream_latency_hns {int(renderer.client.GetStreamLatency())}", flush=True)
        print(f"buffer_frames {int(renderer.buffer_frames)}", flush=True)
        default_period, minimum_period = renderer.client.GetDevicePeriod()
        print(f"device_period_hns {int(default_period)}", flush=True)
        print(f"device_period_min_hns {int(minimum_period)}", flush=True)
        print(f"render_sysfx {_sysfx(renderer.device)}", flush=True)
        offset = perf_minus_qpc_offset_ns(50)
        print(
            f"perf_qpc_offset_median_ns {offset['median_ns']} "
            f"min_ns {offset['min_ns']} max_ns {offset['max_ns']}",
            flush=True,
        )
        print(f"raw_applied {int(bool(mic.raw_applied))}", flush=True)
        time.sleep(0.4)
        noise = np.concatenate([packet.pcm for packet in packets]) if packets else np.zeros(160, dtype=np.int16)
        win = max(1, int(WINDOW_S * mic.native_rate))
        hop = max(1, int(HOP_S * mic.native_rate))
        powers = [_goertzel(noise[i:i + win], mic.native_rate) for i in range(0, max(0, noise.size - win), hop)]
        noise_level = float(np.median(powers)) if powers else 1.0
        threshold = max(noise_level * 8.0, 1.0)
        print(f"window_s {WINDOW_S} hop_s {HOP_S} merge_gap_s {MERGE_GAP_S}", flush=True)
        print(f"noise_band {noise_level:.3e} threshold {threshold:.3e} native_rate {mic.native_rate}", flush=True)
        quiet = _run_set(renderer, mic, packets, 0.25, 50, threshold, mic.native_rate)
        louder = _run_set(renderer, mic, packets, 0.40, 20, threshold, mic.native_rate)
        _report(quiet)
        _report(louder)
        worst = max(quiet["gaps"], default=0.0)
        print(f"worst_decay_s {worst:.6f}", flush=True)
        if worst > TAIL_LIMIT_S:
            print("STOP worst contiguous decay exceeds 400 ms", flush=True)
            return 2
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
