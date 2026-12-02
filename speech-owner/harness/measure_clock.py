"""Acoustic clock-margin measurement. Tone only. No Cartesia.

Plays short bursts on the owner render stream at session volume 0.25 and captures
them on the default mic. Prints numbers only.
"""

from __future__ import annotations

import ctypes
import statistics
import sys
import time
from ctypes import POINTER

import comtypes
import numpy as np

from common.clock import now_ns
from wasapi import comdefs as C
from wasapi.capture import MicCapture
from wasapi.render import WasapiRenderer

BURSTS = 24
TONE_S = 0.04
TAIL_S = 0.220
VOLUME = 0.25
RATE = 24000


class ISimpleAudioVolume(comtypes.IUnknown):
    _iid_ = comtypes.GUID("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
    _methods_ = [
        comtypes.COMMETHOD(
            [], ctypes.HRESULT, "SetMasterVolume",
            (["in"], ctypes.c_float, "level"),
            (["in"], POINTER(comtypes.GUID), "context"),
        ),
        comtypes.COMMETHOD(
            [], ctypes.HRESULT, "GetMasterVolume",
            (["out"], POINTER(ctypes.c_float), "level"),
        ),
    ]


def _goertzel(samples: np.ndarray, rate: int, freq: float = 1000.0) -> float:
    if samples.size == 0:
        return 0.0
    coeff = 2.0 * np.cos(2.0 * np.pi * freq / rate)
    s1 = 0.0
    s2 = 0.0
    for sample in samples.astype(np.float64):
        s0 = sample + coeff * s1 - s2
        s2 = s1
        s1 = s0
    return s1 * s1 + s2 * s2 - coeff * s1 * s2


def main() -> int:
    print("Tone bursts starting in 12 seconds.", flush=True)
    print("Short 1 kHz beeps, owner render stream, session volume 0.25.", flush=True)
    print("System master volume is not changed. No speech.", flush=True)
    time.sleep(12)
    packets: list = []

    def on_packet(packet) -> None:
        packets.append(packet)

    mic = MicCapture(on_packet)
    renderer = WasapiRenderer(auto_open=False)
    try:
        try:
            mic.open()
        except Exception as exc:
            print(f"capture_open_failed reason={getattr(exc, 'reason', type(exc).__name__)}", flush=True)
            return 4
        renderer.open()
        volume = C.get_service(renderer.client, ISimpleAudioVolume)
        volume.SetMasterVolume(VOLUME, ctypes.byref(comtypes.GUID()))
        print(f"session_volume {VOLUME:.3f}", flush=True)
        renderer.start()
        mic.start()
        time.sleep(0.3)
        silence = np.zeros(int(0.3 * RATE), dtype=np.int16).tobytes()
        renderer.write(silence)
        time.sleep(0.4)
        noise_packets = list(packets)
        print(f"preamble_packets {len(noise_packets)} native_rate {mic.native_rate}", flush=True)
        if not noise_packets:
            print("capture_delivered_nothing", flush=True)
            return 4
        noise = np.concatenate([packet.pcm for packet in noise_packets])
        win = max(1, int(0.02 * mic.native_rate))
        noise_powers = [
            _goertzel(noise[start:start + win], mic.native_rate)
            for start in range(0, max(0, noise.size - win), win)
        ]
        noise_level = float(np.median(noise_powers)) if noise_powers else 1.0
        threshold = max(noise_level * 8.0, 1.0)
        print(f"noise_band {noise_level:.3e} threshold {threshold:.3e}", flush=True)

        overshoots = []
        gaps = []
        unheard = 0
        render_pair = []
        for index in range(BURSTS):
            write_ns = now_ns()
            before = renderer.stream_frames_total
            tone_n = int(TONE_S * RATE)
            t = np.arange(tone_n)
            tone = (np.sin(2 * np.pi * 1000 * t / RATE) * 16000).astype(np.int16)
            renderer.write(tone.tobytes())
            target = before + tone_n
            renderer.write(np.zeros(int(0.70 * RATE), dtype=np.int16).tobytes())
            deadline = time.monotonic() + 2.0
            drain_ns = None
            while time.monotonic() < deadline:
                reading = renderer.read_clock()
                render_pair.append(int(reading.perf_ns_at_read) - int(reading.qpc_ns))
                if reading.frames >= target:
                    late = int(reading.frames - target)
                    drain_ns = int(reading.qpc_ns) - late * 1_000_000_000 // RATE
                    break
                time.sleep(0.002)
            if drain_ns is None:
                print(f"burst {index} drain_timeout", flush=True)
                return 4
            watch_until = write_ns + int(1.2 * 1_000_000_000)
            deadline = time.monotonic() + 1.2
            while time.monotonic() < deadline and now_ns() < watch_until:
                time.sleep(0.01)
            selected = [packet for packet in packets if write_ns <= packet.arrival_ns <= watch_until]
            last = None
            if selected:
                audio = np.concatenate([packet.pcm for packet in selected])
                origin = selected[0].t0_ns
                for start in range(0, max(0, audio.size - win), win // 2):
                    power = _goertzel(audio[start:start + win], mic.native_rate)
                    if power < threshold:
                        continue
                    stamp = origin + (start + win) * 1_000_000_000 // max(1, mic.native_rate)
                    if last is None or stamp > last:
                        last = stamp
            if last is None:
                unheard += 1
                print(f"burst {index} unheard", flush=True)
                continue
            overshoot = last - (drain_ns + int(TAIL_S * 1_000_000_000))
            overshoots.append(int(overshoot))
            gaps.append(int(last - drain_ns))
            time.sleep(0.08)

        if unheard:
            print(f"unheard {unheard} of {BURSTS}", flush=True)
            return 3
        capture_lags = list(mic.lags_ns)
        capture_spread = (max(capture_lags) - min(capture_lags)) if capture_lags else 0
        render_spread = (max(render_pair) - min(render_pair)) if render_pair else 0
        positive = [value for value in overshoots if value > 0]
        print(f"bursts {len(overshoots)}", flush=True)
        print(f"overshoot_median_ns {int(statistics.median(overshoots))}", flush=True)
        print(f"overshoot_worst_ns {max(overshoots)}", flush=True)
        print(f"audible_past_tail {len(positive)}", flush=True)
        print(f"gap_median_ns {int(statistics.median(gaps))}", flush=True)
        print(f"gap_worst_ns {max(gaps)}", flush=True)
        print(f"capture_pair_spread_ns {capture_spread}", flush=True)
        print(f"capture_pair_n {len(capture_lags)}", flush=True)
        print(f"render_pair_spread_ns {render_spread}", flush=True)
        print(f"render_pair_n {len(render_pair)}", flush=True)
        print(f"raw_applied {int(bool(mic.raw_applied))}", flush=True)
        if mic.raw_error:
            print("raw_error set", flush=True)
        if positive:
            print("STOP tail still audible past drain plus 220 ms", flush=True)
            return 2
        margin = capture_spread + render_spread
        print(f"clock_margin_ns {margin}", flush=True)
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
