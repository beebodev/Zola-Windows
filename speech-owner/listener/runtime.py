"""Owner-side listen loop. The capture callback only queues. S3 runs on its own thread."""

from __future__ import annotations

import queue
import threading
from pathlib import Path

import numpy as np

from common.clock import now_ns
from listen_config import AUDIO_QUEUE_FRAMES, CLOCK_MARGIN_NS, MIC_REOPEN_S, SAMPLE_RATE
from listener.kws import KeywordSpotter
from listener.models import ModelManifestError, check_manifest, models_root
from listener.session import ListenSession
from listener.stt import ParakeetFinal, StreamingZipformer
from listener.vad import SileroVad
from wasapi.capture import CaptureOpenError, MicCapture


_MIC_REOPEN_NS = int(MIC_REOPEN_S * 1_000_000_000)


class _ThreadFinal:
    def __init__(self, stt: ParakeetFinal):
        self._stt = stt
        self._lock = threading.Lock()
        self._gen = 0
        self._done = None

    def start(self, gen: int, pcm: np.ndarray, start_ns: int) -> None:
        del start_ns
        with self._lock:
            self._gen = gen
            self._done = None

        def run() -> None:
            try:
                text, _seconds = self._stt.transcribe(pcm)
                result = (True, text)
            except Exception:
                result = (False, "")
            with self._lock:
                if self._gen == gen:
                    self._done = result

        threading.Thread(target=run, name="speech-owner-s3", daemon=True).start()

    def poll(self, gen: int):
        with self._lock:
            if self._gen == gen:
                return self._done
        return None

    def discard(self, gen: int) -> None:
        with self._lock:
            if self._gen == gen:
                self._gen = -1
                self._done = None


class _Resample:
    """Linear resample to 16 kHz when the endpoint did not open at 16 kHz."""

    def __init__(self, rate: int):
        self.rate = rate
        self._carry = np.zeros(0, dtype=np.int16)
        self._origin = 0

    def feed(self, pcm: np.ndarray, t0_ns: int) -> tuple[np.ndarray, int]:
        if self.rate == SAMPLE_RATE:
            return pcm, t0_ns
        audio = np.concatenate([self._carry, pcm]) if self._carry.size else pcm
        duration = audio.size / self.rate
        out_n = int(duration * SAMPLE_RATE)
        if out_n <= 0:
            self._carry = audio
            self._origin = t0_ns
            return np.zeros(0, dtype=np.int16), t0_ns
        positions = np.linspace(0, audio.size - 1, out_n)
        out = np.interp(positions, np.arange(audio.size), audio.astype(np.float32))
        self._carry = np.zeros(0, dtype=np.int16)
        return out.astype(np.int16), t0_ns


class ListenRuntime:
    def __init__(self, session: ListenSession, capture: MicCapture | None = None, *, mic_factory=None):
        self.session = session
        self.capture = capture
        self.queue: queue.Queue = queue.Queue(AUDIO_QUEUE_FRAMES)
        self.drops = 0
        self._device_ref = ""
        self._mic_factory = mic_factory or (lambda on_packet, on_fault: MicCapture(on_packet, on_fault=on_fault))
        self._lost = False
        self._last_reopen_ns = 0
        self._notify = None
        self._reopen_force = False

    def offer_packet(self, packet) -> None:
        try:
            self.queue.put_nowait(packet)
        except queue.Full:
            self.drops += 1
            try:
                self.queue.put_nowait(("overrun", self.drops))
            except queue.Full:
                pass

    def offer_fault(self, reason: str, detail: str) -> None:
        try:
            self.queue.put_nowait(("fault", reason, detail))
        except queue.Full:
            self.drops += 1

    def handle(self, msg: dict) -> None:
        self.session.command(msg)

    def note_playback_end(self, t_ns: int) -> None:
        self.session.note_playback_end(t_ns)

    def note_render(self, t_ns: int) -> None:
        self.session.note_render(t_ns)

    def attach_notifications(self) -> bool:
        try:
            from wasapi.notify import DeviceWatcher
        except Exception:
            return False
        watcher = DeviceWatcher(lambda kind, detail: self.offer_fault("device_available", f"{kind}:{detail}"))
        if not watcher.start():
            return False
        self._notify = watcher
        return True

    def close(self) -> None:
        if self._notify is not None:
            try:
                self._notify.stop()
            except Exception:
                pass
            self._notify = None
        self._close_mic()

    def poll(self) -> list[dict]:
        if self._lost:
            self._maybe_reopen()
        else:
            mic = self.capture
            if mic is not None:
                mic.poll_default()
        self._drain()
        return self.session.poll()

    def _drain(self) -> None:
        while True:
            try:
                item = self.queue.get_nowait()
            except queue.Empty:
                return
            if isinstance(item, tuple) and item and item[0] == "overrun":
                self.session.overrun()
                continue
            if isinstance(item, tuple) and item and item[0] == "fault":
                reason = item[1]
                if reason == "device_available":
                    self._reopen_force = True
                    self._maybe_reopen()
                    continue
                self._note_lost(reason)
                continue
            if hasattr(item, "to_captured"):
                item = item.to_captured()
            self.session.push(
                item.pcm,
                item.t0_ns,
                discontinuity=item.discontinuity,
                timestamp_error=item.timestamp_error,
                silent=item.silent,
                device_position=item.device_position,
                device_frames=item.n_frames,
                dropped=self.drops,
            )

    def _note_lost(self, reason: str) -> None:
        if reason == "device_change":
            self.session.device_changed()
        elif not self._lost:
            # Only the first transition logs mic_state lost. Later polls used to spam it.
            self.session.mic_lost()
        elif self.session.cap is not None and not self.session.cap.done:
            self.session.mic_lost()
        self._close_mic()
        self._lost = True
        self._last_reopen_ns = 0

    def _close_mic(self) -> None:
        mic = self.capture
        self.capture = None
        if mic is None:
            return
        try:
            mic.close()
        except Exception:
            pass

    def _default_available(self) -> bool:
        try:
            from wasapi import comdefs as C

            C.com_init_thread()
            enum = C.create_enumerator()
            device = C.get_default_endpoint(C.eCapture, C.eConsole, enum)
            current = C.device_id(device)
            return bool(current)
        except Exception:
            return False

    def _maybe_reopen(self) -> None:
        if not self._lost:
            return
        now = now_ns()
        if not self._reopen_force and self._last_reopen_ns and now - self._last_reopen_ns < _MIC_REOPEN_NS:
            return
        self._reopen_force = False
        self._last_reopen_ns = now
        if not self._default_available():
            return
        self._reopen()

    def _reopen(self) -> None:
        self._close_mic()

        def on_packet(packet) -> None:
            self.offer_packet(packet)

        def on_fault(reason: str, detail: str) -> None:
            self.offer_fault(reason, detail)

        try:
            mic = self._mic_factory(on_packet, on_fault)
            mic.open()
            mic.start()
        except Exception:
            return
        self.capture = mic
        self._device_ref = mic.device_id
        self._lost = False
        self.session.mic_open(mic.device_id, reopened=True)


def start_listening(root: Path | None = None) -> tuple[ListenRuntime | None, str]:
    """Load models and open the mic. Returns (runtime, reason). reason is empty on success.

    A failure leaves speaking up. The caller logs listening_down and keeps running.
    """
    try:
        checked = check_manifest(root)
    except ModelManifestError:
        return None, "model_manifest"
    try:
        vad = SileroVad(checked / "silero_vad.onnx")
        final = _ThreadFinal(ParakeetFinal(checked / "parakeet"))
        partial = StreamingZipformer(checked / "zipformer")
        kws = KeywordSpotter(checked / "kws")
    except Exception:
        return None, "model_manifest"
    session = ListenSession(vad, final, kws, clock_margin_ns=int(CLOCK_MARGIN_NS), partial=partial)
    runtime = ListenRuntime(session)

    def on_packet(packet) -> None:
        runtime.offer_packet(packet)

    def on_fault(reason: str, detail: str) -> None:
        runtime.offer_fault(reason, detail)

    mic = MicCapture(on_packet, on_fault=on_fault)
    try:
        mic.open()
        mic.start()
    except CaptureOpenError as exc:
        return None, exc.reason
    runtime.capture = mic
    runtime._device_ref = mic.device_id
    session.mic_open(mic.device_id)
    runtime.attach_notifications()
    return runtime, ""


def config_fields() -> dict:
    from listen_config import (
        CAPTURE_PRE_ROLL_S,
        ENDPOINT_ONSET_PAD_S,
        FIRST_HOLD_S,
        KEYWORDS_SCORE,
        KEYWORDS_THRESHOLD,
        MAX_ACTIVE_PATHS,
        NUM_TRAILING_BLANKS,
        MAX_CAPTURE_S,
        CAPTURE_BUFFER_S,
        MIC_REOPEN_S,
        NO_SPEECH_S,
        NOISE_FILTER_MODE,
        NOISE_MIN_PEAK_VAD,
        NOISE_MIN_VAD_SPEECH_S,
        NOISE_MAX_TOKENS_WEAK,
        NOISE_WEAK_SPEECH_S,
        PLAYBACK_TAIL_S,
        PREROLL_FLOOR_NS,
        PROVISIONAL_SILENCE_S,
        RESUME_HOLD_S,
        WAKE_HOLD_S,
        WAKE_START_BEFORE_NS,
    )

    return {
        "provisional_silence_s": PROVISIONAL_SILENCE_S,
        "first_hold_s": FIRST_HOLD_S,
        "resume_hold_s": RESUME_HOLD_S,
        "pre_roll_s": CAPTURE_PRE_ROLL_S,
        "onset_pad_s": ENDPOINT_ONSET_PAD_S,
        "tail_s": PLAYBACK_TAIL_S,
        "preroll_floor_ns": PREROLL_FLOOR_NS,
        "wake_start_before_ns": WAKE_START_BEFORE_NS,
        "keywords_threshold": KEYWORDS_THRESHOLD,
        "keywords_score": KEYWORDS_SCORE,
        "max_active_paths": MAX_ACTIVE_PATHS,
        "num_trailing_blanks": NUM_TRAILING_BLANKS,
        "max_capture_s": MAX_CAPTURE_S,
        "no_speech_s": NO_SPEECH_S,
        "wake_hold_s": WAKE_HOLD_S,
        "clock_margin_ns": int(CLOCK_MARGIN_NS),
        "capture_buffer_s": CAPTURE_BUFFER_S,
        "mic_reopen_s": MIC_REOPEN_S,
        "noise_filter_mode": NOISE_FILTER_MODE,
        "noise_min_peak_vad": NOISE_MIN_PEAK_VAD,
        "noise_min_vad_speech_s": NOISE_MIN_VAD_SPEECH_S,
        "noise_max_tokens_weak": NOISE_MAX_TOKENS_WEAK,
        "noise_weak_speech_s": NOISE_WEAK_SPEECH_S,
    }
