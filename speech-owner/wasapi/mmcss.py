# Ported from speech-spike-2/wasapi/mmcss.py
# Source SHA-256: c3ec1dd4c4b1c65a6481a129958f9dd93ee050052bf79ffd7d86837ce671b3b7
# Spike tree and hermes-agent are not modified.
"""MMCSS thread priority for WASAPI capture / playback pumps.

Brian Wave3: raise CAPTURE and playback threads via MMCSS ("Pro Audio" / "Audio").
Do NOT raise the S3 decode worker above capture.

Uses AvSetMmThreadCharacteristicsW / AvRevertMmThreadCharacteristics from avrt.dll.
Falls back silently if MMCSS is unavailable (offline / non-Windows).
"""
from __future__ import annotations

import ctypes
import threading
from contextlib import contextmanager
from typing import Iterator, Optional

_tls = threading.local()

# Task names tried in order (Brian: "Pro Audio" / "Audio").
_TASK_NAMES = ("Pro Audio", "Audio")


def _avrt():
    try:
        return ctypes.WinDLL("avrt")
    except OSError:
        return None


def enter_mmcss(task_names: tuple[str, ...] = _TASK_NAMES) -> dict:
    """Join MMCSS on the calling thread. Returns a handle dict for exit_mmcss."""
    info: dict = {"ok": False, "task": None, "handle": None, "error": None}
    if getattr(_tls, "mmcss_depth", 0) > 0:
        _tls.mmcss_depth += 1
        info["ok"] = True
        info["task"] = getattr(_tls, "mmcss_task", None)
        info["handle"] = getattr(_tls, "mmcss_handle", None)
        info["nested"] = True
        return info
    dll = _avrt()
    if dll is None:
        info["error"] = "avrt.dll_unavailable"
        return info
    AvSet = dll.AvSetMmThreadCharacteristicsW
    AvSet.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint)]
    AvSet.restype = ctypes.c_void_p
    idx = ctypes.c_uint(0)
    last_err = None
    for name in task_names:
        handle = AvSet(name, ctypes.byref(idx))
        if handle:
            _tls.mmcss_depth = 1
            _tls.mmcss_handle = handle
            _tls.mmcss_task = name
            info.update(ok=True, task=name, handle=int(handle) if handle else None, index=int(idx.value))
            return info
        last_err = ctypes.get_last_error()
    info["error"] = f"AvSetMmThreadCharacteristicsW_failed last_error={last_err}"
    return info


def exit_mmcss() -> None:
    depth = getattr(_tls, "mmcss_depth", 0)
    if depth <= 0:
        return
    if depth > 1:
        _tls.mmcss_depth = depth - 1
        return
    handle = getattr(_tls, "mmcss_handle", None)
    dll = _avrt()
    if dll is not None and handle:
        try:
            dll.AvRevertMmThreadCharacteristics(ctypes.c_void_p(handle))
        except Exception:  # noqa: BLE001
            pass
    _tls.mmcss_depth = 0
    _tls.mmcss_handle = None
    _tls.mmcss_task = None


@contextmanager
def mmcss_section(task_names: tuple[str, ...] = _TASK_NAMES) -> Iterator[dict]:
    info = enter_mmcss(task_names)
    try:
        yield info
    finally:
        exit_mmcss()
