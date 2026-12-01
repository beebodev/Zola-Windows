"""Live-rate keyword CPU, then stable serve CPU after Brian starts Zola."""

from __future__ import annotations

import ctypes
import subprocess
import sys
import time
from ctypes import byref, wintypes
from pathlib import Path

import numpy as np

from harness.measure_clock_rerun import _tell, _zola_running
from listener.kws import KeywordSpotter
from wasapi.capture import MicCapture

MODELS = Path(__import__("os").environ["LOCALAPPDATA"]) / "ZolaSpeechModels" / "kws"
LOG = Path(__import__("os").environ["LOCALAPPDATA"]) / "hermes" / "profiles" / "zola" / "logs" / "agent.log"


class _FileTime(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]


def _seconds(value: _FileTime) -> float:
    return ((int(value.hi) << 32) | int(value.lo)) / 10_000_000.0


def _process_cpu(pid: int) -> float:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        raise OSError(ctypes.get_last_error(), "OpenProcess")
    created, exited, kernel_t, user_t = _FileTime(), _FileTime(), _FileTime(), _FileTime()
    ok = kernel.GetProcessTimes(handle, byref(created), byref(exited), byref(kernel_t), byref(user_t))
    kernel.CloseHandle(handle)
    if not ok:
        raise OSError(ctypes.get_last_error(), "GetProcessTimes")
    return _seconds(kernel_t) + _seconds(user_t)


def _live(kws: KeywordSpotter, seconds: float) -> None:
    import queue

    pending: queue.Queue = queue.Queue()

    def on_packet(packet) -> None:
        pending.put(np.array(packet.pcm, dtype=np.int16, copy=True))

    mic = MicCapture(on_packet)
    mic.open()
    print(f"raw_applied {int(bool(mic.raw_applied))} rate {mic.native_rate}", flush=True)
    mic.start()
    try:
        rate = mic.native_rate
        buf = np.zeros(0, dtype=np.int16)
        fed = 0
        decode_s = 0.0
        cpu0 = time.process_time()
        started = time.perf_counter()
        while True:
            wall = time.perf_counter() - started
            if wall >= seconds:
                break
            try:
                buf = np.concatenate([buf, pending.get(timeout=0.02)])
            except queue.Empty:
                pass
            due = int(wall * rate) - fed
            if due <= 0 or buf.size == 0:
                continue
            take = min(due, int(buf.size))
            t0 = time.perf_counter()
            kws.accept(buf[:take], rate)
            decode_s += time.perf_counter() - t0
            buf = buf[take:]
            fed += take
        wall = time.perf_counter() - started
        audio_s = fed / rate
        cpu = (time.process_time() - cpu0) / wall
        rtf = decode_s / audio_s if audio_s else 0.0
        print(
            f"cpu {cpu:.3f} rtf {rtf:.3f} audio_s {audio_s:.1f} wall_s {wall:.1f} "
            f"queued_left {pending.qsize()}",
            flush=True,
        )
    finally:
        mic.close()


def _serve_pid() -> int | None:
    script = (
        "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'serve' } | "
        "ForEach-Object { '{0}`t{1}' -f $_.ProcessId, $_.CommandLine }"
    )
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    chosen = None
    for line in done.stdout.splitlines():
        if "\t" not in line:
            continue
        pid_text, command = line.split("\t", 1)
        if "-p zola-dev" in command:
            continue
        if "-p zola" not in command and "profiles\\zola" not in command and "profiles/zola" not in command:
            if "hermes" not in command.lower():
                continue
        if "serve" not in command:
            continue
        chosen = int(pid_text)
        print(f"serve_pid {chosen}", flush=True)
    return chosen


def _wake_tag() -> str:
    if not LOG.is_file():
        return "missing"
    raw = LOG.read_bytes()[-300_000:].decode("utf-8", "replace")
    for line in reversed(raw.splitlines()):
        if "wake word: listening" in line:
            return "listening " + line[:23]
        if "detector resumed=True" in line:
            return "resumed " + line[:23]
        if "detector paused=True" in line:
            return "paused " + line[:23]
        if "stream closed" in line:
            return "closed " + line[:23]
    return "none"


def _serve_cpu() -> None:
    _tell(
        "Start stable Zola yourself, and leave the wake word armed.\n\n"
        "Click OK when she is up and listening."
    )
    pid = _serve_pid()
    tag = _wake_tag()
    print(f"wake_tag {tag}", flush=True)
    if pid is None:
        print("serve_cpu missing", flush=True)
        return
    before = _process_cpu(pid)
    time.sleep(60.0)
    after = _process_cpu(pid)
    print(f"serve_cpu {(after - before) / 60.0:.3f}", flush=True)
    _tell("Close stable Zola.\n\nClick OK when it is closed.")
    still = _zola_running()
    print(f"detector_after_close {int(still)}", flush=True)


def main() -> int:
    print("s1_while_idle 0", flush=True)
    print("prior_room_cpu 0.886 source spin_when_queue_empty", flush=True)
    kws = KeywordSpotter(MODELS)
    try:
        _tell("Sixty seconds with the room quiet.\n\nClick OK to start. Stay silent.")
        if _zola_running():
            _tell("Zola is running. The owner CPU measurement will not start.")
            print("detector running", flush=True)
            return 5
        print("detector none", flush=True)
        print("phase quiet", flush=True)
        _live(kws, 60.0)
        _tell("Sixty seconds of normal room sound.\n\nClick OK to start.")
        print("phase room", flush=True)
        _live(kws, 60.0)
    finally:
        kws.close()
    _serve_cpu()
    return 0


if __name__ == "__main__":
    sys.exit(main())
