# Capture state machine.
# Starting points, not copied verbatim:
#   speech-spike-2/listener/boundary.py SHA-256 47fc070c625852d99cd9029d8434d2ac531febd6d7f4dd7ebab9a6e22a08bacf
#   speech-spike-2/listener/continuation.py SHA-256 d41bb1dec83ddff4b4d287a2594ad755c7aeacd77de06bb13aa100bac7bc2f21
# Hold timing is the Phase 2 verdict (c): provisional at 0.3 s, first hold 1.8 s,
# later holds 2.5 s after a resume. The spike's 2.5 s poll is not the commit rule.
"""One capture. At most one candidate, and only at commit."""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field

import numpy as np

from listen_config import (
    CAPTURE_PRE_ROLL_S,
    ENDPOINT_ONSET_PAD_S,
    ENDPOINT_POST_PAD_S,
    FIRST_HOLD_S,
    MAX_CANDIDATE_CHARS,
    MAX_CAPTURE_S,
    MIN_SPEECH_S,
    NO_SPEECH_S,
    NOISE_FILTER_MODE,
    NOISE_MIN_PEAK_VAD,
    PREROLL_FLOOR_NS,
    PROVISIONAL_SILENCE_S,
    RESUME_HOLD_S,
    SAMPLE_RATE,
    VAD_WINDOW,
    WAKE_HOLD_S,
    WAKE_START_BEFORE_NS,
)

_HEY_WORDS = frozenset({"hey", "hay", "heyy"})
_ZOLA_WORDS = frozenset({"zola", "zolah", "zolla", "sola"})

_NS = 1_000_000_000
_KINDS = {"Wake", "Manual", "FollowUp", "EchoReopen", "Clarify"}


def _sec(value: float) -> int:
    return int(round(value * _NS))


def _letters(word: str) -> str:
    return "".join(ch for ch in word.lower() if ch.isalpha())


def trim_leading_phrase(text: str) -> str:
    """Drop a leading hey/zola from a wake final. Only the very start."""
    words = text.split()
    index = 0
    if index < len(words) and _letters(words[index]) in _HEY_WORDS:
        index += 1
    if index < len(words) and _letters(words[index]) in _ZOLA_WORDS:
        index += 1
    return " ".join(words[index:]).strip()


@dataclass
class _Wake:
    wake_id: str
    end_ns: int
    expires_ns: int


@dataclass
class _Capture:
    capture_id: str
    kind: str
    request_ns: int
    first_kept_ns: int
    accept_ns: int
    buf: np.ndarray
    buf_t0: int
    vad_carry: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    vad_index: int = 0
    confirmed: bool = False
    onset_index: int = 0
    speech_run_index: int = 0
    last_speech_index: int = 0
    in_speech: bool = False
    provisional: bool = False
    resumed: bool = False
    gen: int = 0
    ready_text: str | None = None
    due_ns: int | None = None
    capped: bool = False
    done: bool = False
    silent_packets: int = 0
    dropped: int = 0
    last_device_end: int | None = None
    speech_seen: bool = False
    speech_samples: int = 0
    peak_vad: float = 0.0


class ListenSession:
    def __init__(self, vad, finalizer, kws=None, *, clock_margin_ns: int = 0, partial=None):
        self.vad = vad
        self.finalizer = finalizer
        self.kws = kws
        self.partial = partial
        self.clock_margin_ns = int(clock_margin_ns)
        self.playback_end_ns: int | None = None
        self.armed = False
        self.paused = False
        self.wake: _Wake | None = None
        self.cap: _Capture | None = None
        self.ring: list[tuple[int, np.ndarray]] = []
        self.events: list[dict] = []
        self.down_reason: str | None = None
        self._partial_text = ""

    def set_down(self, reason: str) -> None:
        self.down_reason = reason
        self.events.append({"event": "listening_down", "reason": reason})

    def note_playback_end(self, t_ns: int) -> None:
        self.playback_end_ns = int(t_ns)

    def note_render(self, t_ns: int) -> None:
        cap = self.cap
        if cap is not None and not cap.done and int(t_ns) >= cap.accept_ns:
            self._fail("playback_overlap")

    def command(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "wake_arm":
            self.armed = True
            self.paused = False
        elif kind == "wake_disarm":
            self.armed = False
            self.paused = False
            self.wake = None
        elif kind == "wake_pause":
            self.paused = True
        elif kind == "wake_resume":
            self.paused = False
        elif kind == "open_capture":
            self._open(msg)
        elif kind == "cancel_capture":
            self._cancel(str(msg.get("capture_id") or ""), str(msg.get("reason") or ""))

    def push(
        self,
        pcm: np.ndarray,
        t0_ns: int,
        *,
        discontinuity: bool = False,
        timestamp_error: bool = False,
        silent: bool = False,
        device_position: int | None = None,
        device_frames: int | None = None,
        dropped: int = 0,
    ) -> None:
        samples = np.asarray(pcm, dtype=np.int16).reshape(-1)
        if samples.size == 0:
            return
        t0 = int(t0_ns)
        dur = samples.size * _NS // SAMPLE_RATE
        self._remember(t0, samples)
        if self.cap is None:
            if discontinuity or timestamp_error:
                self.ring.clear()
            self._feed_kws(samples, t0, dur)
            return
        cap = self.cap
        if cap.done:
            return
        cap.dropped += int(dropped)
        if silent:
            cap.silent_packets += 1
        jumped = self._position_jump(device_position, device_frames)
        if timestamp_error or discontinuity or jumped:
            gap_len = int(device_frames or samples.size)
            if cap.speech_seen:
                self._fail("discontinuity", gap_start=str(t0), gap_len=gap_len)
                return
            if jumped and device_position is not None:
                cap.last_device_end = int(device_position) + int(device_frames or 0)
            self._note_gap_before_speech(t0, gap_len)
        kept = self._trim_to_kept(samples, t0)
        if kept is None:
            return
        t_kept, audio = kept
        self._append(audio, t_kept)
        self._classify_new(audio.size)
        if self.partial is not None and cap.confirmed and not cap.done:
            self._partial_text = self.partial.accept(audio) or self._partial_text
        self._advance()

    def poll(self, now_ns: int | None = None) -> list[dict]:
        if self.wake is not None and self.cap is None and now_ns is not None:
            if int(now_ns) >= self.wake.expires_ns:
                self.wake = None
        self._advance()
        out = self.events
        self.events = []
        return out

    def mic_lost(self) -> None:
        self.events.append({"event": "mic_state", "state": "lost", "device_ref": ""})
        if self.cap is not None and not self.cap.done:
            self._fail("mic_lost")

    def mic_open(self, device_ref: str, *, reopened: bool = False) -> None:
        state = "reopened" if reopened else "open"
        self.events.append({"event": "mic_state", "state": state, "device_ref": device_ref})

    def device_changed(self) -> None:
        if self.cap is not None and not self.cap.done:
            self._fail("device_change")
        self.ring.clear()

    def overrun(self) -> None:
        if self.cap is not None and not self.cap.done:
            self._fail("overrun")
        else:
            self.ring.clear()

    def _open(self, msg: dict) -> None:
        capture_id = str(msg.get("capture_id") or "")
        kind = str(msg.get("kind") or "")
        request_ns = int(msg.get("request_ns") or 0)
        if self.down_reason:
            self._ack(capture_id, "refused", self.down_reason)
            return
        if kind not in _KINDS:
            self._ack(capture_id, "refused", "kind")
            return
        if self.cap is not None and not self.cap.done:
            self._ack(capture_id, "busy", "capture")
            return
        wake_end = None
        if kind == "Wake":
            wake_id = str(msg.get("wake_id") or "")
            if self.wake is None or self.wake.wake_id != wake_id or request_ns > self.wake.expires_ns:
                self._ack(capture_id, "refused", "wake")
                return
            wake_end = self.wake.end_ns
            self.wake = None
        first = self._first_kept(request_ns, wake_end)
        buf, buf_t0 = self._pre_roll(first)
        self.cap = _Capture(
            capture_id=capture_id,
            kind=kind,
            request_ns=request_ns,
            first_kept_ns=first,
            accept_ns=request_ns,
            buf=buf,
            buf_t0=buf_t0,
        )
        self.vad.reset()
        if self.partial is not None:
            self.partial.reset()
            self._partial_text = ""
        self._ack(capture_id, "accepted", "")
        self.events.append({
            "event": "capture_accepting",
            "id": capture_id,
            "t_audio_start": str(first),
        })
        if buf.size:
            self._classify_new(buf.size)
            self._advance()

    def _cancel(self, capture_id: str, reason: str) -> None:
        cap = self.cap
        if cap is None or cap.done or cap.capture_id != capture_id:
            self.events.append({"event": "capture_ignored", "id": capture_id, "reason": "stale"})
            return
        self.finalizer.discard(cap.gen)
        cap.done = True
        self.events.append({
            "event": "capture_ended",
            "id": capture_id,
            "reason": reason or "cancel",
            "dropped": cap.dropped,
            "silent_packets": cap.silent_packets,
        })
        self.cap = None

    def _first_kept(self, request_ns: int, wake_end: int | None) -> int:
        start = request_ns - _sec(CAPTURE_PRE_ROLL_S)
        if self.playback_end_ns is not None:
            start = max(start, self.playback_end_ns + PREROLL_FLOOR_NS)
        if wake_end is not None:
            wake_start = wake_end - WAKE_START_BEFORE_NS
            if self.playback_end_ns is not None:
                wake_start = max(wake_start, self.playback_end_ns + PREROLL_FLOOR_NS)
            start = wake_start
        return start

    def _candidate_text(self, cap: _Capture) -> str:
        text = cap.ready_text or ""
        if cap.kind == "Wake":
            text = trim_leading_phrase(text)
        return text[:MAX_CANDIDATE_CHARS]

    def _pre_roll(self, first_kept: int) -> tuple[np.ndarray, int]:
        parts: list[np.ndarray] = []
        t0 = first_kept
        started = False
        for origin, pcm in self.ring:
            end = origin + pcm.size * _NS // SAMPLE_RATE
            if end <= first_kept:
                continue
            audio = pcm
            origin_kept = origin
            if origin < first_kept:
                skip = (first_kept - origin) * SAMPLE_RATE // _NS
                audio = pcm[skip:]
                origin_kept = first_kept
            if audio.size == 0:
                continue
            if not started:
                t0 = origin_kept
                started = True
            parts.append(audio)
        if not parts:
            return np.zeros(0, dtype=np.int16), first_kept
        return np.concatenate(parts), t0

    def _remember(self, t0: int, pcm: np.ndarray) -> None:
        self.ring.append((t0, pcm.copy()))
        horizon = t0 + pcm.size * _NS // SAMPLE_RATE - _NS
        while self.ring and self.ring[0][0] + self.ring[0][1].size * _NS // SAMPLE_RATE < horizon:
            self.ring.pop(0)

    def _trim_to_kept(self, pcm: np.ndarray, t0: int) -> tuple[int, np.ndarray] | None:
        cap = self.cap
        assert cap is not None
        end = t0 + pcm.size * _NS // SAMPLE_RATE
        if end <= cap.first_kept_ns:
            return None
        if t0 < cap.first_kept_ns:
            skip = (cap.first_kept_ns - t0) * SAMPLE_RATE // _NS
            pcm = pcm[skip:]
            t0 = cap.first_kept_ns
        return t0, pcm

    def _append(self, pcm: np.ndarray, t0: int) -> None:
        cap = self.cap
        assert cap is not None
        if cap.buf.size == 0:
            cap.buf = pcm.copy()
            cap.buf_t0 = t0
            return
        expected = cap.buf_t0 + cap.buf.size * _NS // SAMPLE_RATE
        if t0 > expected + _sec(0.02):
            gap_len = int((t0 - expected) * SAMPLE_RATE // _NS)
            if cap.speech_seen:
                self._fail("discontinuity", gap_start=str(expected), gap_len=gap_len)
                return
            self._note_gap_before_speech(t0, gap_len)
            cap.buf = pcm.copy()
            cap.buf_t0 = t0
            return
        cap.buf = np.concatenate([cap.buf, pcm])

    def _position_jump(self, position: int | None, frames: int | None) -> bool:
        cap = self.cap
        if cap is None or position is None:
            return False
        if cap.last_device_end is None:
            cap.last_device_end = int(position) + int(frames or 0)
            return False
        if int(position) != cap.last_device_end:
            return True
        cap.last_device_end = int(position) + int(frames or 0)
        return False

    def _classify_new(self, new_samples: int) -> None:
        cap = self.cap
        if cap is None or cap.done or new_samples <= 0:
            return
        start = cap.buf.size - new_samples
        fresh = cap.buf[start:].astype(np.float32) / 32768.0
        if cap.vad_carry.size:
            fresh = np.concatenate([cap.vad_carry, fresh])
        windows = fresh.size // VAD_WINDOW
        for i in range(windows):
            window = fresh[i * VAD_WINDOW:(i + 1) * VAD_WINDOW]
            index = cap.vad_index
            cap.vad_index = index + 1
            speech = bool(self.vad.is_speech(window))
            prob = float(getattr(self.vad, "speech_prob", lambda _w: 1.0 if speech else 0.0)(window))
            if prob > cap.peak_vad:
                cap.peak_vad = prob
            self._on_window(index, speech)
            if cap.done:
                break
        cap.vad_carry = fresh[windows * VAD_WINDOW:].copy()

    def _on_window(self, index: int, speech: bool) -> None:
        cap = self.cap
        if cap is None or cap.done:
            return
        if speech:
            cap.speech_seen = True
            cap.speech_samples += VAD_WINDOW
            if not cap.in_speech:
                cap.speech_run_index = index * VAD_WINDOW
                cap.in_speech = True
            cap.last_speech_index = (index + 1) * VAD_WINDOW
            if not cap.confirmed and (cap.last_speech_index - cap.speech_run_index) >= int(MIN_SPEECH_S * SAMPLE_RATE):
                cap.confirmed = True
                cap.onset_index = cap.speech_run_index
            if cap.provisional:
                self._cancel_provisional()
        else:
            cap.in_speech = False

    def _advance(self) -> None:
        cap = self.cap
        if cap is None or cap.done:
            return
        if cap.capped:
            self._finish_cap()
            return
        if cap.buf.size >= int(MAX_CAPTURE_S * SAMPLE_RATE):
            self._hit_cap()
            return
        end_ns = self._audio_end()
        if not cap.confirmed and end_ns - cap.first_kept_ns >= _sec(NO_SPEECH_S):
            self._end("no_speech")
            return
        if cap.confirmed and not cap.provisional and not cap.in_speech:
            silence = end_ns - self._index_ns(cap.last_speech_index)
            if silence >= _sec(PROVISIONAL_SILENCE_S):
                self._start_provisional()
        if cap.provisional:
            hold = RESUME_HOLD_S if cap.resumed else FIRST_HOLD_S
            silence = end_ns - self._index_ns(cap.last_speech_index)
            if silence >= _sec(hold):
                self._commit(end_ns)

    def _start_provisional(self) -> None:
        cap = self.cap
        assert cap is not None
        cap.provisional = True
        cap.gen += 1
        cap.ready_text = None
        cap.due_ns = None
        pcm, start_ns = self._slice()
        self.finalizer.start(cap.gen, pcm, start_ns)

    def _cancel_provisional(self) -> None:
        cap = self.cap
        assert cap is not None
        self.finalizer.discard(cap.gen)
        cap.provisional = False
        cap.ready_text = None
        cap.due_ns = None
        cap.resumed = True

    def _commit(self, now_ns: int) -> None:
        cap = self.cap
        assert cap is not None
        if cap.due_ns is None:
            cap.due_ns = now_ns
        if cap.ready_text is None:
            got = self.finalizer.poll(cap.gen)
            if got is None:
                return
            if not got[0]:
                self._fail("stt")
                return
            cap.ready_text = got[1]
        excess = now_ns - cap.due_ns
        text = self._candidate_text(cap)
        if self._drop_noise(cap, text):
            return
        self.events.append(self._candidate_event(cap, text, cap.due_ns, excess))
        self._end("endpoint")

    def _hit_cap(self) -> None:
        cap = self.cap
        assert cap is not None
        limit = int(MAX_CAPTURE_S * SAMPLE_RATE)
        cap.buf = cap.buf[:limit]
        cap.capped = True
        if cap.provisional:
            self.finalizer.discard(cap.gen)
            cap.provisional = False
        cap.gen += 1
        pcm, start_ns = self._slice(to_end=True)
        self.finalizer.start(cap.gen, pcm, start_ns)
        got = self.finalizer.poll(cap.gen)
        if got is None:
            cap.due_ns = self._audio_end()
            return
        if not got[0]:
            self._fail("stt")
            return
        cap.ready_text = got[1]
        text = self._candidate_text(cap)
        if self._drop_noise(cap, text):
            return
        self.events.append(self._candidate_event(cap, text, self._audio_end(), 0))
        self._end("max_length")

    def _slice(self, to_end: bool = False) -> tuple[np.ndarray, int]:
        cap = self.cap
        assert cap is not None
        onset_ns = self._index_ns(cap.onset_index)
        start_ns = max(onset_ns - _sec(ENDPOINT_ONSET_PAD_S), cap.first_kept_ns, cap.buf_t0)
        if to_end or not cap.confirmed:
            end_ns = self._audio_end()
        else:
            end_ns = min(self._index_ns(cap.last_speech_index) + _sec(ENDPOINT_POST_PAD_S), self._audio_end())
        i0 = max(0, (start_ns - cap.buf_t0) * SAMPLE_RATE // _NS)
        i1 = max(i0, min(cap.buf.size, (end_ns - cap.buf_t0) * SAMPLE_RATE // _NS))
        return cap.buf[i0:i1].copy(), cap.buf_t0 + i0 * _NS // SAMPLE_RATE

    def _finish_cap(self) -> None:
        cap = self.cap
        assert cap is not None
        if cap.due_ns is None:
            cap.due_ns = self._audio_end()
        got = self.finalizer.poll(cap.gen)
        if got is None:
            return
        if not got[0]:
            self._fail("stt")
            return
        cap.ready_text = got[1]
        text = self._candidate_text(cap)
        excess = self._audio_end() - cap.due_ns
        if self._drop_noise(cap, text):
            return
        self.events.append(self._candidate_event(cap, text, cap.due_ns, excess))
        self._end("max_length")

    def _end(self, reason: str) -> None:
        cap = self.cap
        assert cap is not None
        cap.done = True
        ended = {
            "event": "capture_ended",
            "id": cap.capture_id,
            "reason": reason,
            "dropped": cap.dropped,
            "silent_packets": cap.silent_packets,
            "vad_speech_ms": self._speech_ms(cap),
        }
        if cap.speech_seen:
            ended["t_speech_end"] = str(self._index_ns(cap.last_speech_index))
        self.events.append(ended)
        self.cap = None

    def _note_gap_before_speech(self, t0: int, gap_len: int) -> None:
        """A hole before the first speech window. Keep the packet after it. Do not stitch."""
        cap = self.cap
        assert cap is not None
        lost = int(cap.buf.size)
        cap.buf = np.zeros(0, dtype=np.int16)
        cap.buf_t0 = int(t0)
        cap.first_kept_ns = int(t0)
        cap.vad_carry = np.zeros(0, dtype=np.float32)
        cap.vad_index = 0
        cap.in_speech = False
        self.events.append({
            "event": "gap_before_speech",
            "id": cap.capture_id,
            "len": int(gap_len),
            "preroll_lost": lost,
        })

    def _fail(self, reason: str, **extra) -> None:
        cap = self.cap
        if cap is None or cap.done:
            return
        self.finalizer.discard(cap.gen)
        cap.done = True
        event = {
            "event": "capture_failed",
            "id": cap.capture_id,
            "reason": reason,
            "dropped": cap.dropped,
        }
        event.update(extra)
        self.events.append(event)
        self.cap = None

    def _ack(self, capture_id: str, result: str, reason: str) -> None:
        self.events.append({
            "event": "capture_ack",
            "id": capture_id,
            "result": result,
            "reason": reason,
        })

    def _feed_kws(self, pcm: np.ndarray, t0: int, dur: int) -> None:
        if self.kws is None or not self.armed or self.paused or self.wake is not None:
            return
        if self.kws.accept(pcm):
            end_ns = t0 + dur
            self.wake = _Wake(secrets.token_hex(8), end_ns, end_ns + _sec(WAKE_HOLD_S))
            self.events.append({
                "event": "wake_detected",
                "id": self.wake.wake_id,
                "t_keyword_end": str(end_ns),
            })

    def _speech_ms(self, cap: _Capture) -> int:
        return int(round(1000.0 * float(cap.speech_samples) / float(SAMPLE_RATE)))

    def _token_count(self, text: str) -> int:
        return len([part for part in text.strip().split() if part])

    def _noise_verdict(self, cap: _Capture, text: str) -> tuple[bool, str]:
        # Peak is the enforce gate. Duration constants stay named for config/logging;
        # they are not needed alongside peak for cough vs Yes/No/Bebo separation.
        _ = text
        peak = float(cap.peak_vad)
        if peak < float(NOISE_MIN_PEAK_VAD):
            return True, "peak"
        return False, "none"

    def _candidate_event(self, cap: _Capture, text: str, t_commit: int, excess: int) -> dict:
        speech_end = self._index_ns(cap.last_speech_index) if cap.speech_seen else int(t_commit)
        would_drop, rule = self._noise_verdict(cap, text)
        return {
            "event": "capture_candidate",
            "id": cap.capture_id,
            "text": text,
            "n_chars": len(text),
            "t_commit": str(t_commit),
            "t_speech_end": str(speech_end),
            "vad_speech_ms": self._speech_ms(cap),
            "peak_vad": round(float(cap.peak_vad), 4),
            "token_count": self._token_count(text),
            "would_drop": int(would_drop),
            "noise_rule": rule,
            "stt_excess_ticks": int(max(0, excess)),
        }

    def _drop_noise(self, cap: _Capture, text: str) -> bool:
        """Shadow or enforce the noise rule. Reject path ends the capture without a candidate."""
        would_drop, rule = self._noise_verdict(cap, text)
        if not would_drop:
            return False
        tokens = self._token_count(text)
        dur_ms = self._speech_ms(cap)
        peak = round(float(cap.peak_vad), 4)
        # noise_dropped dur=<ms> peak=<p> tokens=<n> capture=<id>
        self.events.append({
            "event": "noise_dropped",
            "id": cap.capture_id,
            "dur": dur_ms,
            "peak": peak,
            "tokens": tokens,
            "capture": cap.capture_id,
            "would_drop": 1,
            "noise_rule": rule,
            "mode": NOISE_FILTER_MODE,
        })
        if NOISE_FILTER_MODE != "enforce":
            return False
        self._end("noise")
        return True

    def _index_ns(self, index: int) -> int:
        cap = self.cap
        assert cap is not None
        return cap.buf_t0 + int(index) * _NS // SAMPLE_RATE

    def _audio_end(self) -> int:
        cap = self.cap
        assert cap is not None
        if cap.buf.size == 0:
            return cap.buf_t0
        return cap.buf_t0 + cap.buf.size * _NS // SAMPLE_RATE

    def inject_keyword(self, end_ns: int) -> None:
        """Test hook. A second fire during the hold does not open another hold."""
        if self.wake is not None or self.cap is not None:
            return
        self.wake = _Wake(secrets.token_hex(8), int(end_ns), int(end_ns) + _sec(WAKE_HOLD_S))
        self.events.append({
            "event": "wake_detected",
            "id": self.wake.wake_id,
            "t_keyword_end": str(self.wake.end_ns),
        })
