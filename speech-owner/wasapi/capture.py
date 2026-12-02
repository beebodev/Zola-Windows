# Ported from speech-spike-2/wasapi/capture.py
# Source SHA-256: f6010bd9307d2ea674382ed4a33968cb476a36a673d79b88ada82c715e11ae9c
# Mic only. Loopback and gap-filling are not ported. The callback must not wait on STT.
"""WASAPI shared-mode microphone. One callback per packet. No stored recording."""

from __future__ import annotations

import ctypes
import threading
from dataclasses import dataclass

import comtypes
import numpy as np

from common.clock import now_ns, qpc_100ns_to_ns
from listen_config import CAPTURE_BUFFER_S
from . import comdefs as C
from .mmcss import enter_mmcss, exit_mmcss


def client_position(device_position: int, stream_rate: int, position_rate: int) -> int:
    """Device position is in mix-rate frames. The session counts stream frames."""
    rate = int(position_rate)
    stream = int(stream_rate)
    if rate <= 0 or rate == stream:
        return int(device_position)
    return int(device_position) * stream // rate


class CaptureOpenError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        self.reason = reason
        self.detail = detail
        super().__init__(reason)


def pcm_from_raw(raw: bytes | None, n_frames: int, silent: bool, fmt: dict) -> np.ndarray:
    if silent or raw is None:
        return np.zeros(n_frames, dtype=np.int16)
    channels = int(fmt["channels"])
    bits = int(fmt["bits_per_sample"])
    if fmt["is_float"] and bits == 32:
        audio = np.frombuffer(raw, dtype="<f4").reshape(n_frames, channels).mean(axis=1)
        return np.clip(np.rint(audio * 32768.0), -32768, 32767).astype(np.int16)
    if bits == 16:
        audio = np.frombuffer(raw, dtype="<i2").reshape(n_frames, channels)
        mono = audio[:, 0] if channels == 1 else audio.astype(np.int32).mean(axis=1)
        return np.asarray(mono, dtype=np.int16).copy()
    if bits == 32:
        audio = np.frombuffer(raw, dtype="<i4").reshape(n_frames, channels).astype(np.int64).mean(axis=1)
        return (audio / 65536.0).astype(np.int16)
    return np.zeros(n_frames, dtype=np.int16)


@dataclass(frozen=True)
class PendingCapture:
    """Raw device copy. The consumer turns it into samples. The read thread does not."""

    raw: bytes | None
    n_frames: int
    flags: int
    device_position: int
    arrival_ns: int
    qpc_ns: int
    mapping_lag_ns: int
    t0_ns: int
    silent: bool
    discontinuity: bool
    timestamp_error: bool
    format: dict

    def to_captured(self) -> "Captured":
        return Captured(
            pcm=pcm_from_raw(self.raw, self.n_frames, self.silent, self.format),
            t0_ns=self.t0_ns,
            n_frames=self.n_frames,
            flags=self.flags,
            device_position=self.device_position,
            arrival_ns=self.arrival_ns,
            qpc_ns=self.qpc_ns,
            mapping_lag_ns=self.mapping_lag_ns,
            silent=self.silent,
            discontinuity=self.discontinuity,
            timestamp_error=self.timestamp_error,
        )


@dataclass(frozen=True)
class Captured:
    pcm: np.ndarray
    t0_ns: int
    n_frames: int
    flags: int
    device_position: int
    arrival_ns: int
    qpc_ns: int
    mapping_lag_ns: int
    silent: bool
    discontinuity: bool
    timestamp_error: bool


class MicCapture:
    """Default capture endpoint, shared mode, RAW when the driver accepts it."""

    def __init__(self, on_packet, *, prefer_rate: int = 16000, on_fault=None):
        self._on_packet = on_packet
        self._on_fault = on_fault
        self.prefer_rate = prefer_rate
        self.raw_applied = False
        self.raw_error = ""
        self.device_id = ""
        self.native_rate = prefer_rate
        self._client = None
        self._capture = None
        self._device = None
        self._format = None
        self._running = False
        self._closed = True
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        self.timestamp_errors = 0
        self.discontinuities = 0
        self.silent_packets = 0
        self.lags_ns: list[int] = []
        self.buffer_frames = 0
        self.buffer_hns_requested = int(round(CAPTURE_BUFFER_S * 10_000_000))
        self.position_rate = prefer_rate
        self.mmcss_task = ""
        self._ready = threading.Event()
        self._last_check = 0
        self._com_ready = False

    def open(self) -> None:
        with self._lock:
            if not self._closed:
                return
            C.com_init_thread()
            enum = C.create_enumerator()
            try:
                self._device = C.get_default_endpoint(C.eCapture, C.eConsole, enum)
            except comtypes.COMError as exc:
                raise CaptureOpenError("no_mic", f"{C.hresult_of(exc)}") from exc
            self.device_id = C.device_id(self._device)
            try:
                self._client, self._format = self._init(True)
            except CaptureOpenError:
                raise
            except comtypes.COMError as exc:
                if self.raw_error:
                    raise CaptureOpenError("raw", self.raw_error) from exc
                self._client, self._format = self._init(False)
            self._capture = C.get_service(self._client, C.IAudioCaptureClient)
            self.native_rate = int(self._format["sample_rate"])
            self.buffer_frames = int(self._client.GetBufferSize())
            self._closed = False

    def start(self) -> None:
        with self._lock:
            if self._closed:
                raise CaptureOpenError("no_mic", "closed")
            if self._running:
                return
            self._stop.clear()
            self._ready.clear()
            self._client.Start()
            self._running = True
            self._thread = threading.Thread(target=self._pump, name="wasapi-mic", daemon=True)
            self._thread.start()
            self._ready.wait(1.0)

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=2.0)
        with self._lock:
            if self._client is not None and self._running:
                try:
                    self._client.Stop()
                except comtypes.COMError:
                    pass
            self._running = False

    def close(self) -> None:
        self.stop()
        with self._lock:
            self._closed = True
            self._capture = None
            self._client = None
            self._device = None

    def _activate(self):
        client2 = C.activate(self._device, C.IAudioClient2)
        props = C.AudioClientProperties()
        props.cbSize = ctypes.sizeof(C.AudioClientProperties)
        props.bIsOffload = 0
        props.eCategory = C.AudioCategory_Other
        props.Options = C.AUDCLNT_STREAMOPTIONS_RAW
        try:
            client2.SetClientProperties(ctypes.byref(props))
            self.raw_applied = True
        except comtypes.COMError as exc:
            self.raw_applied = False
            self.raw_error = f"SetClientProperties RAW failed: {C.hresult_of(exc)}"
            raise
        return client2

    def poll_default(self) -> None:
        """Default-device check. Runs off the read thread."""
        if self._closed:
            return
        now = now_ns()
        if now - self._last_check < _NS_CHECK:
            return
        self._last_check = now
        if not self._com_ready:
            C.com_init_thread()
            self._com_ready = True
        self._check_default()

    def _init(self, autoconvert: bool):
        client = self._activate()
        hns = self.buffer_hns_requested
        mix_ptr = client.GetMixFormat()
        try:
            mix = C.waveformat_info(mix_ptr)
            self.position_rate = int(mix["sample_rate"])
            if autoconvert:
                fmt = C.make_pcm16_format(self.prefer_rate, 1)
                flags = C.AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | C.AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY
                client.Initialize(C.AUDCLNT_SHAREMODE_SHARED, flags, hns, 0, ctypes.byref(fmt), None)
                opened = {"sample_rate": self.prefer_rate, "channels": 1, "bits_per_sample": 16,
                          "is_float": False, "block_align": 2}
            else:
                client.Initialize(C.AUDCLNT_SHAREMODE_SHARED, 0, hns, 0, mix_ptr, None)
                opened = dict(C.waveformat_info(mix_ptr))
        finally:
            C.co_task_mem_free(mix_ptr)
        return client, opened

    def _pump(self) -> None:
        C.com_init_thread()
        info = enter_mmcss()
        self.mmcss_task = str(info.get("task") or "")
        self._ready.set()
        try:
            while not self._stop.is_set():
                self._drain()
                self._stop.wait(0.005)
        except Exception as exc:
            if self._on_fault is not None:
                self._on_fault("mic_lost", type(exc).__name__)
        finally:
            exit_mmcss()

    def _check_default(self) -> None:
        try:
            enum = C.create_enumerator()
            device = C.get_default_endpoint(C.eCapture, C.eConsole, enum)
            current = C.device_id(device)
        except comtypes.COMError:
            if self._on_fault is not None:
                self._on_fault("mic_lost", "endpoint")
            return
        if current != self.device_id and self._on_fault is not None:
            self._on_fault("device_change", current)

    def _drain(self) -> None:
        cc = self._capture
        if cc is None:
            return
        while cc.GetNextPacketSize() > 0:
            ptr, n, flags, dev_pos, qpc = cc.GetBuffer()
            arrival = now_ns()
            if n == 0:
                break
            silent = bool(flags & C.AUDCLNT_BUFFERFLAGS_SILENT)
            raw = None
            if not silent:
                block = int(self._format["block_align"])
                raw = ctypes.string_at(ctypes.cast(ptr, ctypes.c_void_p).value, int(n) * block)
            cc.ReleaseBuffer(int(n))
            qpc_ns = qpc_100ns_to_ns(qpc)
            duration = int(n) * 1_000_000_000 // max(1, self.native_rate)
            timestamp_error = bool(flags & C.AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR)
            if timestamp_error:
                self.timestamp_errors += 1
                start = arrival - duration
                lag = 0
            else:
                start = qpc_ns
                lag = arrival - qpc_ns - duration
                self.lags_ns.append(int(lag))
            discontinuity = bool(flags & C.AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY)
            if discontinuity:
                self.discontinuities += 1
            if silent:
                self.silent_packets += 1
            self._on_packet(PendingCapture(
                raw=raw,
                n_frames=int(n),
                flags=int(flags),
                device_position=client_position(int(dev_pos), self.native_rate, self.position_rate),
                arrival_ns=int(arrival),
                qpc_ns=int(qpc_ns),
                mapping_lag_ns=int(lag),
                t0_ns=int(start),
                silent=silent,
                discontinuity=discontinuity,
                timestamp_error=timestamp_error,
                format=dict(self._format),
            ))


_NS_CHECK = 1_000_000_000
