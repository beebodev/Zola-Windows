# Speaking rules ported from speech-spike-2/owner.py
# Source SHA-256: 60fc0638ec971937c72d94eb7368a425dd6fada44153c8abbb4cffcd9fc09ad5
# Kept: reply id on every chunk, 150 ms prebuffer, drain is device-clock frames >=
# frames written, 220 ms tail, 5 s of device-idle time with no final marker, late
# audio for a closed id is dropped. Not ported: mic, loopback, capture, wav dump,
# run-dir harness. The character cap and clarify/proactive rules are T1.
# The socket read is never paused. Audio already received stays in memory until the
# memory cap. High water only stops sending more text.
# Stop matches spike owner.py:725-736 and :738-757: abort the writer, read frames
# played, then Reset so the device buffer is empty for the next item.
# The spike tree is not modified.

from __future__ import annotations

import threading
from typing import Any, Callable, Optional

import numpy as np

from ipc import LISTEN_TYPES
from spoken import SpokenStream, speak_line_text

RATE = 24000
BYTES_PER_FRAME = 2
PREBUFFER_BYTES = RATE * 150 // 1000 * BYTES_PER_FRAME
TAIL_NS = 220_000_000
IDLE_NS = 5_000_000_000
# Cartesia closes a context 1 s after its last audio. Renew earlier so a send
# is not still in flight when that happens. The reply id stays.
CONTEXT_EXPIRE_NS = 1_000_000_000
CONTEXT_RENEW_NS = 700_000_000
HIGH_WATER_BYTES = 4 * RATE * BYTES_PER_FRAME
LOW_WATER_BYTES = 1 * RATE * BYTES_PER_FRAME
MEMORY_CAP_BYTES = (32000 // 8) * RATE * BYTES_PER_FRAME
TEXT_CAP = 32000
PIECE_BYTES = RATE // 10 * BYTES_PER_FRAME
MOUTH_NS = 33_000_000


class DeviceLost(Exception):
    pass


def played_frames(renderer: Any) -> int:
    if hasattr(renderer, "played_frames"):
        return int(renderer.played_frames())
    written = int(renderer.frames_written)
    clock = int(renderer.get_position_frames())
    base = int(renderer.reply_target_frames()) - written
    return max(0, min(written, clock - base))


class _Item:
    def __init__(self, item_id: str, kind: str):
        self.id = item_id
        self.kind = kind
        self.stream = SpokenStream()
        self.outq: list[str] = []
        self.text = ""
        self.chars_in = 0
        self.chars_sent = 0
        self.truncated = False
        self.end_called = False
        self.end_sent = False
        self.gen_done = False
        self.connected = False
        self.terminal: Optional[str] = None
        self.reason = ""
        self.frames_submitted = 0
        self.received = 0
        self.started = False
        self.audible_stamped = False
        self.mouth_offsets: list[float] = []
        self.drained = False
        self.drain_ns: Optional[int] = None
        self.last_audio_ns: Optional[int] = None
        self.renewals = 0
        self.audio_pending = False
        self.last_text = ""
        self.force_renew = False
        self.expiry_retry = False


class ReplyEngine:
    """One render stream. Tests drive `handle` and `pump` with fakes."""

    def __init__(self, *, generation: str, transport: Any, renderer: Any,
                 now_ns: Callable[[], int], memory_cap: int = MEMORY_CAP_BYTES,
                 text_cap: int = TEXT_CAP, listener: Optional[Callable[[dict], None]] = None):
        self.generation = generation
        self.transport = transport
        self.renderer = renderer
        self.now_ns = now_ns
        self.memory_cap = memory_cap
        self.text_cap = text_cap
        self.listener = listener
        self.events: list[dict] = []
        self.listen = None
        self.listen_inbox: list[dict] = []
        self.render_marks: list[int] = []
        self.playback_marks: list[int] = []
        self.on_render_submit = self._mark_render
        self.chars_total = 0
        self.item: Optional[_Item] = None
        self.queued: Optional[_Item] = None
        self.unwritten = bytearray()
        self.paused = False
        self.need_cancel_id: Optional[str] = None
        self._lock = threading.RLock()
        self._prev_ns: Optional[int] = None
        self._idle_ns = 0
        self._was_playing = False
        self._mouth_ns: Optional[int] = None
        self._mouth_q: list[tuple[int, str, float]] = []
        self._mouth_last_ns: Optional[int] = None
        self.stop_requested = False
        transport.engine = self

    def handle(self, msg: dict) -> None:
        with self._lock:
            if msg.get("generation") != self.generation:
                self._emit("stale_generation", id=_ident(msg))
                return
            kind = msg.get("type")
            if kind in LISTEN_TYPES:
                self.listen_inbox.append(msg)
                return
            if kind == "begin_reply":
                self._begin(str(msg["reply_id"]))
            elif kind == "text_delta":
                text = str(msg.get("text") or "")
                self._emit("text_in", id=str(msg["reply_id"]), bytes=len(text))
                self._delta(str(msg["reply_id"]), text)
            elif kind == "reply_complete":
                self._finish_input(str(msg["reply_id"]))
            elif kind == "flush":
                self._flush_held(str(msg["reply_id"]))
            elif kind == "speak_line":
                text = str(msg.get("text") or "")
                self._emit("text_in", id=str(msg["line_id"]), bytes=len(text))
                self._speak_line(str(msg["line_id"]), str(msg.get("purpose") or ""), text)
            elif kind == "stop":
                self._stop(str(msg.get("id") or ""))
            elif kind == "shutdown":
                self._stop("all")
                self.stop_requested = True

    def note_reject(self, fields: dict) -> None:
        with self._lock:
            self._emit("ipc_reject", id=fields.get("id"), kind=fields.get("kind"), bytes=fields.get("bytes"))

    def on_connected(self, reply_id: str) -> None:
        with self._lock:
            if self.item and self.item.id == reply_id and not self.item.terminal:
                self.item.connected = True

    def on_audio(self, reply_id: str, pcm: bytes) -> None:
        with self._lock:
            item = self.item
            if item is None or item.id != reply_id or item.terminal:
                self._emit("audio_dropped", id=reply_id, bytes=len(pcm))
                return
            if len(self.unwritten) + len(pcm) > self.memory_cap:
                self._fail_locked("backpressure")
                return
            self.unwritten.extend(pcm)
            item.received += len(pcm)
            item.last_audio_ns = self.now_ns()
            # High water stops further text. The socket read stays open so keepalive
            # and audio both keep arriving; the memory cap is the only byte bound.
            if len(self.unwritten) >= HIGH_WATER_BYTES:
                self.paused = True

    def on_generation_done(self, reply_id: str) -> None:
        with self._lock:
            if self.item and self.item.id == reply_id and not self.item.terminal:
                self.item.gen_done = True
                self.item.audio_pending = False
                self.item.expiry_retry = False

    def on_flushed(self, reply_id: str, flush_seq: int) -> None:
        return None

    def on_context_settled(self, reply_id: str) -> None:
        """Cartesia done for the open context. The reply continues if end() was not sent."""
        with self._lock:
            if self.item and self.item.id == reply_id and not self.item.terminal:
                self.item.audio_pending = False
                self.item.expiry_retry = False

    def on_socket_closed(self, reply_id: str) -> None:
        with self._lock:
            item = self.item
            if item is None or item.id != reply_id or item.terminal:
                return
            if item.audio_pending:
                self._fail_locked("connection_lost")

    def on_error(self, reply_id: str, reason: str, detail: str = "") -> None:
        del detail
        with self._lock:
            item = self.item
            if item is None or item.id != reply_id or item.terminal:
                return
            if reason == "context_expired" and item.last_text and not item.expiry_retry:
                item.expiry_retry = True
                item.audio_pending = False
                item.outq.insert(0, item.last_text)
                item.force_renew = True
                return
            if reason == "connection_lost":
                self._fail_locked("connection_lost")
                return
            self._fail_locked("cartesia")

    def pump(self) -> None:
        self._drain_listen()
        self._pull_idle()
        self._perform_sends()
        self._write_audio()
        self._stamp_first_audible()
        self._drain_mouth()
        with self._lock:
            self._timers_locked()

    def _pull_idle(self) -> None:
        with self._lock:
            item = self.item
            if item is None or item.terminal or item.kind != "reply" or item.end_called:
                return
            item.outq.extend(item.stream.idle(self.now_ns()))

    def _perform_sends(self) -> None:
        while True:
            with self._lock:
                action = self._next_send()
            if action is None:
                return
            kind, rid, text = action
            if kind == "connect":
                self.transport.connect(rid)
            elif kind == "renew":
                self.transport.renew(rid)
                with self._lock:
                    if self.item and self.item.id == rid and not self.item.terminal:
                        self.item.last_audio_ns = None
                        self.item.audio_pending = False
                        self.item.renewals += 1
                        self._emit("context_renewed", id=rid, count=self.item.renewals)
            elif kind == "text":
                self.transport.send_text(rid, text)
                with self._lock:
                    if self.item and self.item.id == rid and not self.item.terminal and not self.item.force_renew:
                        self.item.expiry_retry = False
            elif kind == "end":
                self.transport.end(rid)
            elif kind == "cancel":
                self.transport.cancel(rid)

    def _next_send(self) -> Optional[tuple]:
        if self.need_cancel_id:
            rid = self.need_cancel_id
            self.need_cancel_id = None
            return ("cancel", rid, None)
        item = self.item
        if item is None or item.terminal or self.paused:
            return None
        if not item.connected:
            if item.outq:
                return ("connect", item.id, None)
            if item.end_called and not item.gen_done:
                item.gen_done = True
            return None
        if item.force_renew:
            item.force_renew = False
            return ("renew", item.id, None)
        pending = bool(item.outq) or (item.end_called and not item.end_sent)
        if pending and self._context_expired(item):
            return ("renew", item.id, None)
        if item.outq:
            text = item.outq.pop(0)
            item.chars_sent += len(text)
            self.chars_total += len(text)
            item.last_text = text
            item.audio_pending = True
            return ("text", item.id, text)
        if item.end_called and not item.end_sent:
            item.end_sent = True
            item.audio_pending = True
            return ("end", item.id, None)
        return None

    def _context_expired(self, item: _Item) -> bool:
        if item.last_audio_ns is None:
            return False
        return self.now_ns() - item.last_audio_ns >= CONTEXT_RENEW_NS

    def _write_audio(self) -> None:
        while True:
            with self._lock:
                chunk = self._take_chunk()
                if chunk is None:
                    if self.paused and len(self.unwritten) <= LOW_WATER_BYTES:
                        self.paused = False
                    return
                item_id = self.item.id if self.item else None
                epoch = self.renderer.epoch() if hasattr(self.renderer, "epoch") else None
                start_frame = int(getattr(self.renderer, "stream_frames_total", 0) or 0)
            if chunk is None or item_id is None:
                return
            try:
                if hasattr(self.renderer, "rebase_if_clock_ahead"):
                    self.renderer.rebase_if_clock_ahead()
                written = int(self.renderer.write(chunk, epoch=epoch))
            except Exception:
                self._fail("device")
                return
            if written > 0:
                self._mark_render(self.now_ns())
            with self._lock:
                if self.item and self.item.id == item_id and not self.item.terminal:
                    frames = written
                    self.item.frames_submitted += frames
                    if not self.item.started and frames > 0:
                        self.item.started = True
                        self._emit("speaking_started", id=item_id)
                    if frames > 0:
                        self._mouth(item_id, chunk[: frames * BYTES_PER_FRAME], start_frame)
                if self.paused and len(self.unwritten) <= LOW_WATER_BYTES:
                    self.paused = False

    def _take_chunk(self) -> Optional[bytes]:
        item = self.item
        if item is None or item.terminal:
            self.unwritten.clear()
            return None
        if not item.gen_done and item.received < PREBUFFER_BYTES:
            return None
        if not self.unwritten:
            return None
        size = min(PIECE_BYTES, len(self.unwritten))
        size -= size % BYTES_PER_FRAME
        if size <= 0:
            return None
        chunk = bytes(self.unwritten[:size])
        del self.unwritten[:size]
        return chunk

    def _timers_locked(self) -> None:
        if self._note_idle():
            return
        item = self.item
        if item is None or item.terminal:
            return
        if not (item.gen_done and not self.unwritten and self._drained()):
            return
        if item.kind == "reply" and self.queued is not None:
            self._handoff()
            item = self.item
            if item is None or item.terminal or not item.gen_done:
                return
            if self.unwritten or not self._drained():
                return
        self._tail(item)

    def _note_idle(self) -> bool:
        now = self.now_ns()
        dt = 0 if self._prev_ns is None else now - self._prev_ns
        self._prev_ns = now
        item = self.item
        if item is None or item.terminal or not item.end_called or item.gen_done:
            self._was_playing = False
            self._idle_ns = 0
            return False
        playing = bool(self.unwritten) or not self._drained()
        if playing or self._was_playing:
            self._idle_ns = 0
        else:
            self._idle_ns += max(0, dt)
        self._was_playing = playing
        if not playing and self._idle_ns >= IDLE_NS:
            self._fail_locked("no_final_marker")
            return True
        return False

    def _tail(self, item: _Item) -> None:
        if not item.drained:
            item.drained = True
            item.drain_ns = self.now_ns()
            self.playback_marks.append(item.drain_ns)
            self._emit("playback_finished", id=item.id)
        if item.drain_ns is not None and self.now_ns() - item.drain_ns >= TAIL_NS:
            self._emit("safe_to_listen", id=item.id)
            self._close_locked(item, "completed", "truncated" if item.truncated else "")

    def _handoff(self) -> None:
        reply = self.item
        if reply is None:
            return
        submitted = reply.frames_submitted
        played = played_frames(self.renderer)
        reason = "truncated" if reply.truncated else ""
        reply.terminal = "completed"
        reply.reason = reason
        self._emit(
            "released", id=reply.id, outcome="completed", reason=reason,
            frames_submitted=submitted, frames_played=played, chars=reply.chars_sent,
        )
        line = self.queued
        self.queued = None
        self.renderer.reset_reply_counters()
        self.item = line
        self.paused = False
        self._was_playing = False
        self._idle_ns = 0
        if line is None:
            return
        cleaned = speak_line_text(line.text)
        line.text = ""
        line.end_called = True
        if cleaned:
            line.outq.append(cleaned)
        else:
            line.gen_done = True

    def _begin(self, reply_id: str) -> None:
        if self.item and not self.item.terminal:
            self._cancel_locked("stop")
        if self.queued:
            self._drop_queued("stop")
        self._open_item(reply_id, "reply")
        if self.item is not None and self.item.id == reply_id and not self.item.terminal:
            self._emit("accepted", id=reply_id)

    def _speak_line(self, line_id: str, purpose: str, text: str) -> None:
        if purpose not in ("clarify", "proactive"):
            self._emit("owner_error", id=line_id, kind="busy")
            return
        busy = self.item is not None and not self.item.terminal
        if purpose == "proactive" and busy:
            self._emit("owner_error", id=line_id, kind="busy")
            return
        if purpose == "clarify" and busy and self.item and self.item.kind == "reply":
            # Queue only behind a reply that is already speaking / has text.
            # A silent begin_reply (no chars yet) must not hold the card mute.
            if self._reply_holds_clarify(self.item):
                if self.queued is not None:
                    self._emit("owner_error", id=line_id, kind="busy")
                    return
                queued = _Item(line_id, "line")
                queued.text = text
                self.queued = queued
                self._emit("accepted", id=line_id)
                return
            self._cancel_locked("clarify")
            busy = self.item is not None and not self.item.terminal
        if busy:
            self._emit("owner_error", id=line_id, kind="busy")
            return
        self._open_item(line_id, "line")
        if self.item is None or self.item.id != line_id:
            return
        self._emit("accepted", id=line_id)
        cleaned = speak_line_text(text)
        self.item.end_called = True
        if cleaned:
            self.item.outq.append(cleaned)
        else:
            self.item.gen_done = True

    def _reply_holds_clarify(self, item: _Item) -> bool:
        """True when the open reply is already speaking or has text/audio in flight."""
        return bool(item.started or item.chars_in > 0 or item.outq or item.received > 0)

    def _delta(self, reply_id: str, text: str) -> None:
        item = self.item
        if item is None or item.id != reply_id or item.terminal or item.kind != "reply" or item.end_called:
            self._emit("text_dropped", id=reply_id, bytes=len(text), reason="dropped")
            return
        if item.chars_in >= self.text_cap:
            item.truncated = True
            self._emit("text_dropped", id=reply_id, bytes=len(text), reason="truncated")
            return
        if item.chars_in + len(text) > self.text_cap:
            keep = self.text_cap - item.chars_in
            self._emit("text_dropped", id=reply_id, bytes=len(text) - keep, reason="truncated")
            text = text[:keep]
            item.truncated = True
        item.chars_in += len(text)
        item.outq.extend(item.stream.feed(text, self.now_ns()))

    def _finish_input(self, reply_id: str) -> None:
        item = self.item
        if item is None or item.id != reply_id or item.terminal or item.end_called:
            return
        item.end_called = True
        item.outq.extend(item.stream.flush())

    def _flush_held(self, reply_id: str) -> None:
        """SP1-T4: speak buffered pre-tool text without ending the reply — SP-D05."""
        item = self.item
        if item is None or item.id != reply_id or item.terminal or item.kind != "reply" or item.end_called:
            return
        item.outq.extend(item.stream.flush())

    def _stop(self, ident: str) -> None:
        if self.item and not self.item.terminal and ident in ("all", self.item.id):
            self._cancel_locked("stop")
        if self.queued and ident in ("all", self.queued.id):
            self._drop_queued("stop")

    def _open_item(self, item_id: str, kind: str) -> None:
        clear = getattr(self.renderer, "clear_abort", None)
        if clear is not None:
            clear()
        try:
            if getattr(self.renderer, "closed", False):
                self.renderer.open()
            if hasattr(self.renderer, "start"):
                self.renderer.start()
            self.renderer.reset_reply_counters()
        except Exception:
            self.item = None
            self._emit("owner_error", id=item_id, kind="device")
            return
        self.item = _Item(item_id, kind)
        self.unwritten.clear()
        self._mouth_q.clear()
        self._mouth_last_ns = None
        self.paused = False
        self._was_playing = False
        self._idle_ns = 0
        self._mouth_ns = None

    def _cancel_locked(self, reason: str) -> None:
        item = self.item
        if item is None or item.terminal:
            return
        if item.connected:
            self.need_cancel_id = item.id
        self.paused = False
        self.unwritten.clear()
        self._mouth_q.clear()
        self._mouth_last_ns = None
        played = self._flush_unplayed(item)
        self._close_locked(item, "partial", reason, played)

    def _drop_queued(self, reason: str) -> None:
        queued = self.queued
        self.queued = None
        if queued is None:
            return
        self._emit(
            "released", id=queued.id, outcome="partial", reason=reason,
            frames_submitted=0, frames_played=0, chars=0,
        )

    def _fail(self, reason: str) -> None:
        with self._lock:
            self._fail_locked(reason)

    def _fail_locked(self, reason: str) -> None:
        item = self.item
        if item is None or item.terminal:
            return
        if item.connected:
            self.need_cancel_id = item.id
        self.paused = False
        self.unwritten.clear()
        self._mouth_q.clear()
        self._mouth_last_ns = None
        played = self._flush_unplayed(item)
        if reason == "device":
            close = getattr(self.renderer, "close", None)
            if close is not None:
                try:
                    close()
                except Exception:
                    pass
        self._close_locked(item, "failed", reason, played)
        if self.queued is not None:
            self._drop_queued(reason)

    def _flush_unplayed(self, item: _Item) -> int:
        """Abort a blocked write, then Stop+Reset if this id has reached the device.

        Spike `owner.py:738-757` sets the stop flag and waits until the writer returns.
        `owner.py:725-736` then reads the device position and calls `reset()`, which
        stops the client and discards audio still in the buffer. frames played is
        taken before that reset, because reset zeros the clock.
        """
        self._join_writer()
        try:
            device_frames = int(getattr(self.renderer, "frames_written", 0) or 0)
        except Exception:
            device_frames = 0
        if device_frames > item.frames_submitted:
            item.frames_submitted = device_frames
        try:
            played = played_frames(self.renderer) if item.frames_submitted or device_frames else 0
        except Exception:
            played = 0
        if item.frames_submitted > 0 or device_frames > 0:
            reset = getattr(self.renderer, "reset", None)
            if reset is not None:
                try:
                    reset()
                except Exception:
                    pass
        clear = getattr(self.renderer, "clear_abort", None)
        if clear is not None:
            clear()
        return played

    def _join_writer(self) -> None:
        abort = getattr(self.renderer, "abort_writes", None)
        if abort is not None:
            abort()
        lock = getattr(self.renderer, "_write_lock", None)
        if lock is None:
            return
        # write() holds this lock for the whole call, including its wait. Stop runs
        # on the pipe thread, so taking the lock waits until that call returns.
        if lock.acquire(blocking=False):
            lock.release()
            return
        lock.acquire()
        lock.release()

    def _close_locked(self, item: _Item, outcome: str, reason: str, played: Optional[int] = None) -> None:
        item.terminal = outcome
        item.reason = reason
        item.outq.clear()
        submitted = item.frames_submitted
        if played is None:
            try:
                played = played_frames(self.renderer)
            except Exception:
                played = 0
        offsets = item.mouth_offsets
        if offsets:
            ordered = sorted(offsets)
            median = ordered[(len(ordered) - 1) // 2]
            self._emit(
                "mouth_sync", id=item.id,
                median_ms=int(round(median)), worst_ms=int(round(max(offsets))),
            )
        self._emit(
            "released", id=item.id, outcome=outcome, reason=reason,
            frames_submitted=submitted, frames_played=played, chars=item.chars_sent,
        )

    def _drained(self) -> bool:
        try:
            return bool(self.renderer.playback_finished())
        except Exception:
            self._fail_locked("device")
            return False

    def _level(self, chunk: bytes) -> float:
        if not chunk:
            return 0.0
        samples = np.frombuffer(chunk, dtype="<i2").astype(np.float64)
        if samples.size == 0:
            return 0.0
        level = float(np.sqrt(np.mean(samples * samples)) / 32768.0)
        return max(0.0, min(1.0, level))

    def _mouth(self, item_id: str, chunk: bytes, start_frame: int) -> None:
        level = self._level(chunk)
        play_ns = self._frame_play_ns(start_frame)
        if play_ns is not None:
            # play_ns is the device-clock time of these frames, not a frame index.
            self._mouth_q.append((play_ns, item_id, level))
            return
        now = self.now_ns()
        if self._mouth_ns is not None and now - self._mouth_ns < MOUTH_NS:
            return
        self._mouth_ns = now
        self._emit("mouth", id=item_id, level=round(level, 4))

    def _frame_play_ns(self, start_frame: int) -> Optional[int]:
        pending = getattr(self.renderer, "pending_play_ns", None)
        if pending is not None:
            try:
                return int(pending())
            except Exception:
                return None
        read = getattr(self.renderer, "read_clock", None)
        if read is None:
            return None
        try:
            reading = read()
            qpc_ns = int(reading.qpc_ns)
            frames = int(reading.frames)
        except Exception:
            return None
        return qpc_ns + (int(start_frame) - frames) * 1_000_000_000 // RATE

    def _stamp_first_audible(self) -> None:
        with self._lock:
            item = self.item
            if item is None or item.terminal or not item.started or item.audible_stamped:
                return
            item_id = item.id
        read = getattr(self.renderer, "read_clock", None)
        base_fn = getattr(self.renderer, "reply_base_frames", None)
        if read is None or base_fn is None:
            return
        try:
            reading = read()
            base = int(base_fn())
            written = int(getattr(self.renderer, "frames_written", 0) or 0)
            frames = int(reading.frames)
            qpc_ns = int(reading.qpc_ns)
        except Exception:
            return
        if written <= 0 or frames < base:
            return
        with self._lock:
            if self.item is None or self.item.id != item_id or self.item.audible_stamped:
                return
            self.item.audible_stamped = True
        # The clock is already at the reply base when the first sample is submitted.
        # This is that submit time on the device clock, not speaker onset.
        self._emit("first_audible", stamp_ns=qpc_ns, id=item_id, basis="submit")

    def _drain_mouth(self) -> None:
        if not self._mouth_q:
            return
        now = self.now_ns()
        ready: list[tuple[int, str, float]] = []
        while self._mouth_q and self._mouth_q[0][0] <= now:
            ready.append(self._mouth_q.pop(0))
        for play_ns, item_id, level in ready:
            # Emit time minus the device-clock time of these frames.
            offset_ms = (now - play_ns) / 1_000_000.0
            with self._lock:
                if self.item is not None and self.item.id == item_id:
                    self.item.mouth_offsets.append(offset_ms)
            if self._mouth_last_ns is not None and play_ns - self._mouth_last_ns < MOUTH_NS:
                continue
            self._mouth_last_ns = play_ns
            self._emit("mouth", id=item_id, level=round(level, 4))

    def _mark_render(self, t_ns: int) -> None:
        with self._lock:
            self.render_marks.append(int(t_ns))

    def _drain_listen(self) -> None:
        with self._lock:
            batch = self.listen_inbox
            self.listen_inbox = []
            renders = self.render_marks
            self.render_marks = []
            ends = self.playback_marks
            self.playback_marks = []
            ctrl = self.listen
        if ctrl is None:
            for msg in batch:
                if msg.get("type") == "open_capture":
                    self._emit(
                        "capture_ack", id=msg.get("capture_id"), result="refused", reason="listening_down",
                    )
            return
        for t in ends:
            ctrl.note_playback_end(t)
        for t in renders:
            ctrl.note_render(t)
        now = self.now_ns()
        for msg in batch:
            stamped = dict(msg)
            if stamped.get("type") == "open_capture":
                stamped["request_ns"] = now
            ctrl.handle(stamped)
        for ev in ctrl.poll():
            event = ev.pop("event")
            self._emit(event, **ev)

    def _emit(self, event: str, stamp_ns: Optional[int] = None, **fields: Any) -> None:
        record = {
            "event": event,
            "t_ns": self.now_ns() if stamp_ns is None else stamp_ns,
            "generation": self.generation,
        }
        text = fields.get("text")
        for key, value in fields.items():
            if key == "text":
                continue
            record[key] = value
        self.events.append(record)
        if self.listener is not None:
            outgoing = dict(record)
            if isinstance(text, str):
                outgoing["text"] = text
            self.listener(outgoing)


def _ident(msg: dict) -> Optional[str]:
    for key in ("reply_id", "line_id", "id"):
        value = msg.get(key)
        if isinstance(value, str):
            return value
    return None
