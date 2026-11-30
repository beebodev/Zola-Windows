# Ported from speech-spike-2/wasapi/render.py
# Source SHA-256: 6bc35749ae62800b996be6b0151f7a2b84e084e63a26981911c16b3d3f72a233
# Spike tree and hermes-agent are not modified.
# T1: write() checks an abort flag in its wait loop so a cancel does not submit more audio.
# T1: reset() bumps a write epoch. write(epoch=) returns 0 when the epoch has moved.
"""WASAPI shared-mode renderer: 24 kHz mono PCM s16le, no app-side resampling.

The audio engine converts 24k/mono/s16 to the device mix format for us because we
pass AUTOCONVERTPCM | SRC_DEFAULT_QUALITY to Initialize.

DRAIN RULE (the point of this class)
------------------------------------
"Playback finished" == IAudioClock::GetPosition() (converted to client frames with
GetFrequency()) >= frames written for the reply.  GetCurrentPadding is exposed only as a
cross-check; GetStreamLatency is reported only as metadata - neither decides drain.

Clock position is cumulative since stream Start/Reset, while `frames_written` is
per-reply, so each reply gets a baseline: the cumulative frames written to the stream when
`reset_reply_counters()` was called.  Finished <=> clock_frames >= baseline + frames_written.
That is exactly "position >= frames_written" when replies are played back-to-back from a
reset stream.

Caveat: if the writer underruns, the engine plays silence and the clock keeps advancing,
so only ask "finished?" after the last write of a reply (wait_for_drain does).
"""
from __future__ import annotations

import ctypes
import threading
import time
from dataclasses import dataclass
from typing import Optional

import comtypes

from common.clock import now_ns, qpc_100ns_to_ns
from . import comdefs as C


@dataclass(frozen=True)
class ClockReading:
    """One IAudioClock::GetPosition result."""
    position_raw: int        # in units of `frequency`
    frequency: int           # GetFrequency()
    frames: int              # position converted to client frames (24 kHz)
    qpc_100ns: int           # QPC time of the reading, 100 ns units (as returned)
    qpc_ns: int              # same, in ns (== perf_counter_ns timebase on Windows)
    perf_ns_at_read: int     # owner clock just after the call returned


class WasapiRenderer:
    SAMPLE_RATE = 24000
    CHANNELS = 1
    BYTES_PER_FRAME = 2  # mono int16

    def __init__(self, buffer_duration_s: float = 2.0, audio_category: Optional[int] = None, auto_open: bool = True):
        self.buffer_duration_s = buffer_duration_s
        self.audio_category = audio_category  # None = leave Windows default (no SetClientProperties)
        self.category_applied = False          # True once SetClientProperties(category) succeeded
        self._com_lock = threading.RLock()     # guards COM calls + counters
        self._write_lock = threading.Lock()    # keeps whole write() calls ordered
        self._abort = threading.Event()        # T1: cancel unblocks write() without a further submit
        self._epoch = 0                        # T1: reset() bumps this; a stale write writes nothing
        self._closed = True
        self._running = False

        self.device = None
        self.client = None
        self.render_client = None
        self.clock = None
        self.device_info: dict = {}
        self.mix_format: dict = {}

        self.buffer_frames = 0
        self.clock_frequency = 0
        self.stream_start_perf_ns: Optional[int] = None           # perf ns immediately BEFORE Start()
        self.stream_start_returned_perf_ns: Optional[int] = None  # perf ns immediately AFTER Start() returned
        self.last_clock: Optional[ClockReading] = None

        self.stream_frames_total = 0     # cumulative frames written since Start/Reset of the stream
        self.frames_written = 0          # frames written for the current reply
        self._reply_base_frames = 0
        self.reply_first_write_perf_ns: Optional[int] = None
        self.underrun_suspects = 0       # writes that found padding==0 on a running stream after data had flowed

        if auto_open:
            self.open()

    @property
    def closed(self) -> bool:
        return self._closed

    # ------------------------------------------------------------------ open/close
    def open(self) -> None:
        with self._com_lock:
            if not self._closed:
                return
            enum = C.create_enumerator()
            self.device = C.get_default_endpoint(C.eRender, C.eConsole, enum)
            self.device_info = {"id": C.device_id(self.device), "name": C.device_friendly_name(self.device)}
            self.client = C.activate(self.device, C.IAudioClient)

            # Shared-mode mix format: metadata only (we do NOT render in it).
            mix_ptr = self.client.GetMixFormat()
            self.mix_format = C.waveformat_info(mix_ptr)
            C.co_task_mem_free(mix_ptr)

            if self.audio_category is not None:
                # Optional; changes only this stream's category, never system settings.
                c2 = self.client.QueryInterface(C.IAudioClient2)
                props = C.AudioClientProperties(ctypes.sizeof(C.AudioClientProperties), 0, self.audio_category, 0)
                c2.SetClientProperties(ctypes.byref(props))
                self.category_applied = True

            fmt = C.make_pcm16_format(self.SAMPLE_RATE, self.CHANNELS)
            flags = C.AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | C.AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY
            hns = int(self.buffer_duration_s * 10_000_000)
            # Shared mode: hnsPeriodicity must be 0.  No event callback -> we poll padding on write.
            self.client.Initialize(C.AUDCLNT_SHAREMODE_SHARED, flags, hns, 0, ctypes.byref(fmt), None)

            self.buffer_frames = self.client.GetBufferSize()
            self.stream_latency_hns = self.client.GetStreamLatency()
            self.render_client = C.get_service(self.client, C.IAudioRenderClient)
            self.clock = C.get_service(self.client, C.IAudioClock)
            self.clock_frequency = self.clock.GetFrequency()
            self._closed = False

    def close(self) -> None:
        with self._com_lock:
            if self._closed:
                return
            self._closed = True
            try:
                if self._running:
                    self.client.Stop()
            except comtypes.COMError:
                pass
            self._running = False
            # Drop references -> comtypes Releases them.
            self.render_client = self.clock = self.client = self.device = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("renderer is closed")

    # ------------------------------------------------------------------ transport
    def start(self) -> None:
        with self._com_lock:
            self._require_open()
            if self._running:
                return
            self.stream_start_perf_ns = now_ns()
            self.client.Start()
            self.stream_start_returned_perf_ns = now_ns()
            self._running = True

    def stop(self) -> None:
        """Pause: audio already queued stays queued; clock position freezes."""
        with self._com_lock:
            self._require_open()
            if self._running:
                self.client.Stop()
                self._running = False

    def reset(self) -> None:
        """Stop + flush unplayed audio + zero the clock position and all counters.

        IAudioClient::Reset fails with AUDCLNT_E_NOT_STOPPED while running, so we stop first.
        The caller must call start() again.
        """
        with self._com_lock:
            self._require_open()
            self.stop()
            self.client.Reset()
            self.stream_frames_total = 0
            self.last_clock = None
            self.stream_start_perf_ns = None
            self.stream_start_returned_perf_ns = None
            self._epoch += 1
            self.reset_reply_counters()

    def reset_reply_counters(self) -> None:
        """Begin a new reply: per-reply frames_written -> 0, drain baseline = frames sent so far."""
        with self._com_lock:
            self.frames_written = 0
            self._reply_base_frames = self.stream_frames_total
            self.reply_first_write_perf_ns = None

    def rebase_if_clock_ahead(self) -> bool:
        """If the clock ran past the reply target (underrun silence), slide the baseline forward.

        Keeps the drain rule as pure IAudioClock >= frames_written while ensuring post-underrun
        writes are not treated as already played. Returns True if a rebase happened.
        """
        with self._com_lock:
            self._require_open()
            rd = self.read_clock()
            target = self._reply_base_frames + self.frames_written
            if rd.frames > target:
                self._reply_base_frames = rd.frames - self.frames_written
                return True
            return False

    def epoch(self) -> int:
        return self._epoch

    def abort_writes(self) -> None:
        """Unblock write(). Frames not yet submitted stay out of the device."""
        self._abort.set()

    def clear_abort(self) -> None:
        self._abort.clear()

    # ------------------------------------------------------------------ write
    def write(self, pcm_bytes: bytes, timeout_s: float = 30.0, epoch: Optional[int] = None) -> int:
        """Write mono int16 LE PCM at 24 kHz.  Thread-safe; blocks while the engine buffer is full.

        Returns frames accepted. A set abort flag returns the count already submitted
        in this call and does not write the rest. TimeoutError only if the buffer stays
        full until the deadline with no abort.
        """
        if len(pcm_bytes) % self.BYTES_PER_FRAME:
            raise ValueError("pcm_bytes must hold whole int16 frames")
        total = len(pcm_bytes) // self.BYTES_PER_FRAME
        if total == 0:
            return 0
        view = memoryview(pcm_bytes)
        done = 0
        deadline = time.monotonic() + timeout_s
        with self._write_lock:  # ordering across threads
            while done < total:
                if epoch is not None and epoch != self._epoch:
                    return 0
                if self._abort.is_set():
                    return done
                with self._com_lock:
                    if epoch is not None and epoch != self._epoch:
                        return 0
                    if self._abort.is_set():
                        return done
                    self._require_open()
                    padding = self.client.GetCurrentPadding()
                    free = self.buffer_frames - padding
                    if self._running and padding == 0 and self.stream_frames_total > 0:
                        self.underrun_suspects += 1
                    n = min(free, total - done)
                    if n > 0:
                        # GetBuffer/ReleaseBuffer must be a consecutive pair on one thread at a time.
                        ptr = self.render_client.GetBuffer(n)
                        addr = ctypes.cast(ptr, ctypes.c_void_p).value
                        chunk = view[done * 2:(done + n) * 2].tobytes()
                        ctypes.memmove(addr, chunk, len(chunk))
                        self.render_client.ReleaseBuffer(n, 0)
                        if self.reply_first_write_perf_ns is None:
                            self.reply_first_write_perf_ns = now_ns()
                        done += n
                        self.frames_written += n
                        self.stream_frames_total += n
                        continue
                if self._abort.is_set():
                    return done
                if time.monotonic() > deadline:
                    raise TimeoutError(f"render buffer full; wrote {done}/{total} frames")
                time.sleep(0.005)  # engine period is ~10 ms
        return done

    # ------------------------------------------------------------------ clock / drain
    def read_clock(self) -> ClockReading:
        """IAudioClock::GetPosition -> ClockReading (also stored in `last_clock`)."""
        with self._com_lock:
            self._require_open()
            return self._read_clock_locked()

    def pending_play_ns(self) -> int:
        """Device-clock time at which the next frame written will reach the speaker.

        Padding is the frames already in the device. Adding that delay to the clock's
        own timestamp does not subtract the write counter from the clock position.
        """
        with self._com_lock:
            self._require_open()
            rd = self._read_clock_locked()
            padding = int(self.client.GetCurrentPadding())
            return int(rd.qpc_ns) + padding * 1_000_000_000 // self.SAMPLE_RATE

    def _read_clock_locked(self) -> ClockReading:
        pos, qpc = self.clock.GetPosition()
        perf = now_ns()
        frames = pos * self.SAMPLE_RATE // self.clock_frequency
        rd = ClockReading(pos, self.clock_frequency, frames, qpc, qpc_100ns_to_ns(qpc), perf)
        self.last_clock = rd
        return rd

    def get_position_frames(self) -> int:
        return self.read_clock().frames

    def reply_base_frames(self) -> int:
        return self._reply_base_frames

    def reply_target_frames(self) -> int:
        """Clock position (client frames) at which the current reply has fully played."""
        return self._reply_base_frames + self.frames_written

    def playback_finished(self) -> bool:
        """DRAIN RULE: IAudioClock position (frames) >= frames written for this reply."""
        return self.read_clock().frames >= self.reply_target_frames()

    def wait_for_drain(self, timeout_s: float = 30.0, poll_s: float = 0.002) -> dict:
        """Poll the audio clock until the reply has drained.  Returns an event-ready dict."""
        deadline = time.monotonic() + timeout_s
        while True:
            rd = self.read_clock()
            if rd.frames >= self.reply_target_frames():
                return {
                    "finished": True,
                    "perf_ns": rd.perf_ns_at_read,
                    "clock_qpc_ns": rd.qpc_ns,
                    "clock_frames": rd.frames,
                    "target_frames": self.reply_target_frames(),
                    "padding_frames": self.get_padding_frames(),  # cross-check only
                }
            if time.monotonic() > deadline:
                return {"finished": False, "perf_ns": now_ns(), "clock_frames": rd.frames,
                        "target_frames": self.reply_target_frames(), "padding_frames": self.get_padding_frames()}
            time.sleep(poll_s)

    # ------------------------------------------------------------------ cross-checks / metadata
    def get_padding_frames(self) -> int:
        """IAudioClient::GetCurrentPadding - cross-check ONLY, never used for the drain decision."""
        with self._com_lock:
            self._require_open()
            return self.client.GetCurrentPadding()

    def get_stream_latency_seconds(self) -> float:
        """IAudioClient::GetStreamLatency in seconds - reported, NOT used for drain."""
        with self._com_lock:
            self._require_open()
            self.stream_latency_hns = self.client.GetStreamLatency()
            return C.hns_to_s(self.stream_latency_hns)

    def get_buffer_frames(self) -> int:
        return self.buffer_frames

    def describe(self) -> dict:
        return {
            "device": self.device_info,
            "audio_category_requested": self.audio_category,
            "audio_category_applied": self.category_applied,
            "client_format": {"sample_rate": self.SAMPLE_RATE, "channels": 1, "bits": 16, "autoconvert": True},
            "engine_mix_format": self.mix_format,
            "buffer_frames": self.buffer_frames,
            "clock_frequency": self.clock_frequency,
            "stream_latency_s": self.get_stream_latency_seconds(),
        }
