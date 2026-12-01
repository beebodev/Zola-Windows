"""Three bursts. Prints when the tone energy peaks and when it falls. No floor is chosen here."""

from __future__ import annotations

import ctypes
import sys
import time

import comtypes
import numpy as np

from common.clock import now_ns
from harness.measure_clock_rerun import ISimpleAudioVolume, _goertzel, _tell, _zola_running
from wasapi import comdefs as C
from wasapi.capture import MicCapture
from wasapi.render import WasapiRenderer

RATE = 24000
CAPTURE_WAIT_S = 2.2


def main() -> int:
    _tell(
        "Three more short beeps, to see when the tone arrives and when it falls.\n\n"
        "Stay silent. Click OK when the room is quiet."
    )
    if _zola_running():
        _tell("Zola is running. Beeps will not start.")
        print("detector running", flush=True)
        return 5
    print("detector none", flush=True)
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
        time.sleep(0.3)
        win = max(1, int(0.010 * mic.native_rate))
        hop = max(1, int(0.005 * mic.native_rate))
        noise = np.concatenate([packet.pcm for packet in packets]) if packets else np.zeros(win, dtype=np.int16)
        powers = [_goertzel(noise[i:i + win], mic.native_rate) for i in range(0, max(0, noise.size - win), hop)]
        threshold = max((float(np.median(powers)) if powers else 1.0) * 8.0, 1.0)
        volume = C.get_service(renderer.client, ISimpleAudioVolume)
        volume.SetMasterVolume(0.25, ctypes.byref(comtypes.GUID()))
        print(f"threshold {threshold:.3e} rate {mic.native_rate}", flush=True)
        for index in range(3):
            cursor = len(packets)
            write_ns = now_ns()
            before = renderer.stream_frames_total
            tone_n = int(0.04 * RATE)
            tone = (np.sin(2 * np.pi * 1000 * np.arange(tone_n) / RATE) * 16000).astype(np.int16)
            renderer.write(tone.tobytes())
            target = before + tone_n
            renderer.write(np.zeros(int(1.6 * RATE), dtype=np.int16).tobytes())
            drain_ns = None
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                reading = renderer.read_clock()
                if reading.frames >= target:
                    late = int(reading.frames - target)
                    drain_ns = int(reading.qpc_ns) - late * 1_000_000_000 // RATE
                    break
                time.sleep(0.002)
            if drain_ns is None:
                print(f"burst {index} drain_timeout", flush=True)
                continue
            while now_ns() < write_ns + int(CAPTURE_WAIT_S * 1_000_000_000):
                time.sleep(0.01)
            selected = packets[cursor:]
            audio = np.concatenate([packet.pcm for packet in selected])
            origin = selected[0].t0_ns / 1_000_000_000
            times = []
            band = []
            for start in range(0, max(0, audio.size - win), hop):
                band.append(_goertzel(audio[start:start + win], mic.native_rate))
                times.append(origin + (start + win) / mic.native_rate)
            drain_s = drain_ns / 1_000_000_000
            peak_i = int(np.argmax(band)) if band else 0
            print(
                f"burst {index} drain_after_write_s {drain_s - write_ns / 1_000_000_000:.3f} "
                f"peak_after_drain_s {times[peak_i] - drain_s:.3f}",
                flush=True,
            )
            for mark in (0.0, 0.1, 0.2, 0.4, 0.8, 1.2):
                wanted = drain_s + mark
                nearest = min(range(len(times)), key=lambda i: abs(times[i] - wanted))
                print(f"burst {index} at_s {mark:.1f} ratio {band[nearest] / threshold:.2f}", flush=True)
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
