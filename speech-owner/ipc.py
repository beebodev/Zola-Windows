# Local pipe for the speech owner. ctypes only: pywin32 is not a dependency.
# ACL matches the phone pipe: current user, reject remote clients, first instance.

from __future__ import annotations

import ctypes
import json
from ctypes import wintypes
from typing import Optional

MAX_MESSAGE_BYTES = 65536
PIPE_NAMES = {
    "stable": r"\\.\pipe\Zola.SpeechOwner.stable",
    "dev": r"\\.\pipe\Zola.SpeechOwner.dev",
}

_TYPES = {
    "begin_reply": ("reply_id",),
    "text_delta": ("reply_id", "text"),
    "reply_complete": ("reply_id",),
    "flush": ("reply_id",),
    "speak_line": ("line_id", "purpose", "text"),
    "stop": ("id",),
    "shutdown": (),
    "open_capture": ("capture_id", "kind"),
    "cancel_capture": ("capture_id", "reason"),
    "wake_arm": (),
    "wake_disarm": (),
    "wake_pause": (),
    "wake_resume": (),
}
_OPTIONAL = {
    "open_capture": ("clarify_id", "wake_id", "reply_id"),
}
_CAPTURE_KINDS = {"Wake", "Manual", "FollowUp", "EchoReopen", "Clarify"}
_WIRE = {
    "accepted", "speaking_started", "playback_finished", "safe_to_listen", "released", "mouth", "owner_error",
    "capture_ack", "wake_detected", "capture_accepting", "capture_candidate",
    "capture_ended", "capture_failed", "mic_state", "listening_down", "noise_dropped",
}
LISTEN_TYPES = {"open_capture", "cancel_capture", "wake_arm", "wake_disarm", "wake_pause", "wake_resume"}

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)

_TOKEN_QUERY = 0x0008
_TOKEN_USER = 1
_PIPE_ACCESS_DUPLEX = 0x00000003
_FILE_FLAG_FIRST_PIPE_INSTANCE = 0x00080000
_PIPE_REJECT_REMOTE_CLIENTS = 0x00000008
_INVALID_HANDLE = ctypes.c_void_p(-1).value

_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_kernel32.CloseHandle.restype = wintypes.BOOL
_kernel32.LocalFree.argtypes = [ctypes.c_void_p]
_kernel32.LocalFree.restype = ctypes.c_void_p
_advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
_advapi32.OpenProcessToken.restype = wintypes.BOOL
_advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
_advapi32.GetTokenInformation.restype = wintypes.BOOL
_advapi32.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
_advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL
_advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.ULONG),
]
_advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
_kernel32.CreateNamedPipeW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
    wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
]
_kernel32.CreateNamedPipeW.restype = wintypes.HANDLE


class SECURITY_ATTRIBUTES(ctypes.Structure):
    _fields_ = (
        ("nLength", wintypes.DWORD),
        ("lpSecurityDescriptor", ctypes.c_void_p),
        ("bInheritHandle", wintypes.BOOL),
    )


def parse_message(raw: bytes) -> tuple[Optional[dict], Optional[dict]]:
    """Return (message, None) or (None, log fields). Log fields are kind, bytes, id."""
    size = len(raw)
    if size > MAX_MESSAGE_BYTES:
        return None, {"kind": "oversize", "bytes": size, "id": None}
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError, ValueError):
        return None, {"kind": "malformed", "bytes": size, "id": None}
    ident = _string_id(obj) if isinstance(obj, dict) else None
    if not isinstance(obj, dict) or obj.get("v") != 1:
        return None, {"kind": "malformed", "bytes": size, "id": ident}
    kind = obj.get("type")
    if kind not in _TYPES or not isinstance(obj.get("generation"), str):
        return None, {"kind": kind if isinstance(kind, str) else "malformed", "bytes": size, "id": ident}
    for field in _TYPES[kind]:
        if not isinstance(obj.get(field), str):
            return None, {"kind": kind, "bytes": size, "id": ident}
    for field in _OPTIONAL.get(kind, ()):
        if field in obj and not isinstance(obj.get(field), str):
            return None, {"kind": kind, "bytes": size, "id": ident}
    if kind == "speak_line" and obj.get("purpose") not in ("clarify", "proactive"):
        return None, {"kind": kind, "bytes": size, "id": ident}
    if kind == "open_capture" and obj.get("kind") not in _CAPTURE_KINDS:
        return None, {"kind": kind, "bytes": size, "id": ident}
    return obj, None


def wire_line(record: dict) -> Optional[str]:
    """Client message for an engine event, or None when the event stays in the timeline log."""
    event = record.get("event")
    if event not in _WIRE:
        return None
    body = {"v": 1, "generation": record.get("generation"), "type": event}
    if event == "owner_error":
        body["kind"] = record.get("kind")
        if record.get("id"):
            body["id"] = record["id"]
    elif event == "mouth":
        body["id"] = record.get("id")
        body["level"] = record.get("level")
    elif event == "released":
        body["id"] = record.get("id")
        body["outcome"] = record.get("outcome")
        body["frames_submitted"] = record.get("frames_submitted")
        body["frames_played"] = record.get("frames_played")
        body["reason"] = record.get("reason") or ""
    elif event == "capture_ack":
        body["capture_id"] = record.get("id")
        body["result"] = record.get("result")
        body["reason"] = record.get("reason") or ""
    elif event == "wake_detected":
        body["wake_id"] = record.get("id")
        body["t_keyword_end"] = record.get("t_keyword_end")
    elif event == "capture_accepting":
        body["capture_id"] = record.get("id")
        body["t_audio_start"] = record.get("t_audio_start")
    elif event == "capture_candidate":
        body["capture_id"] = record.get("id")
        body["text"] = record.get("text") or ""
        body["n_chars"] = record.get("n_chars")
        body["t_commit"] = record.get("t_commit")
    elif event in ("capture_ended", "capture_failed"):
        body["capture_id"] = record.get("id")
        body["reason"] = record.get("reason") or ""
    elif event == "mic_state":
        body["state"] = record.get("state")
        body["device_ref"] = record.get("device_ref") or ""
    elif event == "listening_down":
        body["reason"] = record.get("reason") or ""
    elif event == "noise_dropped":
        body["capture_id"] = record.get("id") or record.get("capture") or ""
        body["dur"] = record.get("dur")
        body["peak"] = record.get("peak")
        body["tokens"] = record.get("tokens")
    else:
        body["id"] = record.get("id")
    return json.dumps(body, ensure_ascii=True) + "\n"


def ready_line(generation: str, role: str, pid: int, listening_ready: bool = False) -> str:
    return json.dumps(
        {
            "v": 1,
            "type": "owner_ready",
            "generation": generation,
            "pid": pid,
            "role": role,
            "listening_ready": bool(listening_ready),
        },
        ensure_ascii=True,
    ) + "\n"


def current_user_sddl() -> str:
    token = wintypes.HANDLE()
    if not _advapi32.OpenProcessToken(_kernel32.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        needed = wintypes.DWORD(0)
        _advapi32.GetTokenInformation(token, _TOKEN_USER, None, 0, ctypes.byref(needed))
        buf = ctypes.create_string_buffer(needed.value)
        if not _advapi32.GetTokenInformation(token, _TOKEN_USER, buf, needed, ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
        text = ctypes.c_wchar_p()
        if not _advapi32.ConvertSidToStringSidW(sid, ctypes.byref(text)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            sid_text = text.value
        finally:
            _kernel32.LocalFree(ctypes.cast(text, ctypes.c_void_p))
    finally:
        _kernel32.CloseHandle(token)
    return f"O:{sid_text}D:P(A;;GA;;;{sid_text})"


def create_pipe(name: str):
    """First-instance duplex pipe, current user only, remote clients rejected."""
    sd = ctypes.c_void_p()
    if not _advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        current_user_sddl(), 1, ctypes.byref(sd), None,
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        sa = SECURITY_ATTRIBUTES()
        sa.nLength = ctypes.sizeof(SECURITY_ATTRIBUTES)
        sa.lpSecurityDescriptor = sd
        sa.bInheritHandle = False
        handle = _kernel32.CreateNamedPipeW(
            name,
            _PIPE_ACCESS_DUPLEX | _FILE_FLAG_FIRST_PIPE_INSTANCE,
            _PIPE_REJECT_REMOTE_CLIENTS,
            1,
            MAX_MESSAGE_BYTES,
            MAX_MESSAGE_BYTES,
            0,
            ctypes.byref(sa),
        )
    finally:
        _kernel32.LocalFree(sd)
    if handle is None or handle == _INVALID_HANDLE or int(handle) == -1:
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def close_pipe(handle) -> None:
    _kernel32.CloseHandle(handle)


def _string_id(obj: dict) -> Optional[str]:
    for key in ("reply_id", "line_id", "id", "capture_id", "wake_id"):
        value = obj.get(key)
        if isinstance(value, str):
            return value
    return None
