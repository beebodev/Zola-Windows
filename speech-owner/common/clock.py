# Ported from speech-spike-2/common/clock.py
# Source SHA-256: 3444cbffe6c1e57770ba521246fef2d7e0bdeaf6af0eb2dad86e44e47df6e293
# Spike tree and hermes-agent are not modified.
"""Single monotonic clock for the spike: time.perf_counter_ns.

On Windows CPython, perf_counter is QueryPerformanceCounter (QPC) scaled to ns,
so it shares a timebase with the QPC values WASAPI hands back (IAudioClock::
GetPosition and IAudioCaptureClient::GetBuffer u64QPCPosition, both in 100 ns
units).  `qpc_now_ns()` reads QPC directly so that assumption can be measured
(see `perf_minus_qpc_offset_ns`).
"""
from __future__ import annotations

import ctypes
import statistics
import time
from ctypes import byref, c_longlong

__all__ = ["now_ns", "qpc_now_ns", "qpc_100ns_to_ns", "perf_minus_qpc_offset_ns"]


def now_ns() -> int:
    """Owner clock: monotonic nanoseconds (perf_counter_ns)."""
    return time.perf_counter_ns()


_kernel32 = ctypes.windll.kernel32
_QPF = c_longlong()
_kernel32.QueryPerformanceFrequency(byref(_QPF))
_QPF_HZ = int(_QPF.value)


def qpc_now_ns() -> int:
    """QueryPerformanceCounter converted to nanoseconds (direct Win32 read)."""
    c = c_longlong()
    _kernel32.QueryPerformanceCounter(byref(c))
    return int(c.value) * 1_000_000_000 // _QPF_HZ


def qpc_100ns_to_ns(qpc_100ns: int) -> int:
    """WASAPI reports QPC positions in 100 ns units -> nanoseconds."""
    return int(qpc_100ns) * 100


def perf_minus_qpc_offset_ns(samples: int = 25) -> dict:
    """Measure perf_counter_ns - QPC(ns).  ~0 (call jitter) if they share a base."""
    offs = []
    for _ in range(samples):
        a = now_ns()
        q = qpc_now_ns()
        b = now_ns()
        offs.append((a + b) // 2 - q)
    return {
        "median_ns": int(statistics.median(offs)),
        "min_ns": min(offs),
        "max_ns": max(offs),
        "qpc_freq_hz": _QPF_HZ,
    }
