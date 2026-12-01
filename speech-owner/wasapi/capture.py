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
from . import comdefs as C
from .mmcss import enter_mmcss, exit_mmcss


class CaptureOpenError(Exception):
    def __init__(self, reason: str, detail: str = ""):
        self.reason = reason
        self.detail = detail
        super().__init__(reason)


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
            self._closed = False

    def start(self) -> None:
        with self._lock:
            if self._closed:
                raise CaptureOpenError("no_mic", "closed")
            if self._running:
                return
            self._stop.clear()
            self._client.Start()
            self._running = True
            self._thread = threading.Thread(target=self._pump, name="wasapi-mic", daemon=True)
            self._thread.start()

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

    def _init(self, autoconvert: bool):
        client = self._activate()
        hns = 10_000_000
        mix_ptr = client.GetMixFormat()
        try:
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
        enter_mmcss()
        last_check = 0.0
        try:
            while not self._stop.is_set():
                self._drain()
                now = now_ns()
                if now - last_check > _NS_CHECK:
                    last_check = now
                    self._check_default()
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
            try:
                pcm = self._to_int16(ptr, n, flags)
            finally:
                cc.ReleaseBuffer(n)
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
            silent = bool(flags & C.AUDCLNT_BUFFERFLAGS_SILENT)
            if discontinuity:
                self.discontinuities += 1
            if silent:
                self.silent_packets += 1
            packet = Captured(
                pcm=pcm, t0_ns=int(start), n_frames=int(n), flags=int(flags),
                device_position=int(dev_pos), arrival_ns=int(arrival), qpc_ns=int(qpc_ns),
                mapping_lag_ns=int(lag), silent=silent, discontinuity=discontinuity,
                timestamp_error=timestamp_error,
            )
            self._on_packet(packet)

    def _to_int16(self, ptr, n_frames: int, flags: int) -> np.ndarray:
        if flags & C.AUDCLNT_BUFFERFLAGS_SILENT:
            return np.zeros(n_frames, dtype=np.int16)
        fmt = self._format
        channels = int(fmt["channels"])
        bits = int(fmt["bits_per_sample"])
        block = int(fmt["block_align"])
        raw = ctypes.string_at(ctypes.cast(ptr, ctypes.c_void_p).value, n_frames * block)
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


_NS_CHECK = 1_000_000_000
