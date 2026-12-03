"""Owner suite. Fakes only: no device, no network, no key file contents in logs."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from adapters.base import redact_key_like
from common.events import EventLog
from engine import (
    HIGH_WATER_BYTES,
    IDLE_NS,
    CONTEXT_EXPIRE_NS,
    CONTEXT_RENEW_NS,
    MEMORY_CAP_BYTES,
    RATE,
    TAIL_NS,
    TEXT_CAP,
    ReplyEngine,
)
from ipc import close_pipe, create_pipe, parse_message
from owner import main, read_key, startup_line
from spoken_text import prepare_spoken_text

GEN = "g1"
MARKER = "zephyr-marker"
SAMPLE = (
    "## Weather\n"
    "It is **11-17\u00b0C** and 12 km/h.\n"
    "See [the report](https://example.com/weather) and `code`.\n"
    "```\nprint(1)\n```\n"
    "Done \U0001F600\n"
)
HERMES_SAMPLE = (
    "Weather, It is 11 to 17 degrees Celsius and 12 kilometres per hour. "
    "See the report and code. Done."
)


class Clock:
    def __init__(self) -> None:
        self.t = 0

    def __call__(self) -> int:
        return self.t

    def advance(self, ns: int) -> None:
        self.t += ns


class FakeRenderer:
    """Device buffer: frames written and not yet played. reset() discards them."""

    def __init__(self) -> None:
        self.closed = True
        self.frames_written = 0
        self.stream_frames_total = 0
        self.base = 0
        self.clock_frames = 0
        self.opens = 0
        self.fail_writes = 0
        self.flushes = 0
        self.writes = 0
        self.pending = bytearray()
        self.block_writes = False
        self.write_entered = threading.Event()
        self._abort = threading.Event()
        self._write_lock = threading.Lock()
        self._running = False
        self._epoch = 0
        self.before_write = None

    def open(self) -> None:
        self.closed = False
        self.opens += 1

    def close(self) -> None:
        self.closed = True
        self._running = False

    def start(self) -> None:
        if self.closed:
            raise RuntimeError("device")
        self._running = True

    def stop(self) -> None:
        self._running = False

    def reset(self) -> None:
        self.stop()
        self.pending.clear()
        self.stream_frames_total = 0
        self.frames_written = 0
        self.base = 0
        self.clock_frames = 0
        self._epoch += 1
        self.flushes += 1

    def reset_reply_counters(self) -> None:
        self.base = self.stream_frames_total
        self.frames_written = 0

    def abort_writes(self) -> None:
        self._abort.set()

    def clear_abort(self) -> None:
        self._abort.clear()

    def epoch(self) -> int:
        return self._epoch

    def write(self, pcm: bytes, timeout_s: float = 30.0, epoch: int | None = None) -> int:
        hook = self.before_write
        if hook is not None:
            self.before_write = None
            hook()
        if epoch is not None and epoch != self._epoch:
            return 0
        with self._write_lock:
            if epoch is not None and epoch != self._epoch:
                return 0
            if self._abort.is_set():
                return 0
            if self.block_writes:
                self.write_entered.set()
                deadline = time.monotonic() + timeout_s
                while not self._abort.is_set():
                    if time.monotonic() > deadline:
                        raise TimeoutError("render buffer full")
                    time.sleep(0.01)
                return 0
            if self.fail_writes:
                self.fail_writes -= 1
                raise RuntimeError("device")
            if self.closed:
                raise RuntimeError("device")
            frames = len(pcm) // 2
            self.pending += pcm
            self.writes += 1
            self.frames_written += frames
            self.stream_frames_total += frames
            return frames

    def unplayed_frames(self) -> int:
        played = self.played_frames()
        return max(0, self.frames_written - played)

    def playback_finished(self) -> bool:
        return self.clock_frames >= self.base + self.frames_written

    def played_frames(self) -> int:
        return max(0, min(self.frames_written, self.clock_frames - self.base))


class FakeTransport:
    def __init__(self, pcm: bytes, fail: str | None = None, hold_done: bool = False):
        self.pcm = pcm
        self.fail = fail
        self.hold_done = hold_done
        self.connects = 0
        self.reconnects = 0
        self.renewals = 0
        self.ws_open = False
        self.race_expiry = False
        self.transcripts: list[str] = []
        self.cancels: list[str] = []
        self.engine = None
        self.paused = False
        self.pause_calls = 0
        self._id = None
        self._pending = bytearray()
        self._want_done = False
        self._done_sent = False

    def connect(self, reply_id: str) -> None:
        self.connects += 1
        self.ws_open = True
        self._id = reply_id
        self._done_sent = False
        self._want_done = False
        if self.fail == "connect":
            self.engine.on_error(reply_id, "connect_failed", "x")
            return
        self.engine.on_connected(reply_id)

    def send_text(self, reply_id: str, text: str) -> None:
        self.transcripts.append(text)
        if self.race_expiry:
            self.race_expiry = False
            self.engine.on_error(reply_id, "context_expired", "cartesia")
            return
        if self.fail == "service" or (self.fail == "renewed" and self.renewals > 0):
            self.engine.on_error(reply_id, "service_error", "x")
            return
        self._pending += self.pcm
        self._flush()

    def end(self, reply_id: str) -> None:
        if self.fail == "service":
            self.engine.on_error(reply_id, "service_error", "x")
            return
        if self.hold_done:
            return
        self._want_done = True
        self._flush()

    def renew(self, reply_id: str) -> None:
        self.renewals += 1
        if not self.ws_open:
            self.ws_open = True
            self.connects += 1
            self.reconnects += 1

    def cancel(self, reply_id: str) -> None:
        self.cancels.append(reply_id)
        self._pending.clear()
        self._want_done = False

    def pause_read(self) -> None:
        self.pause_calls += 1
        self.paused = True

    def resume_read(self) -> None:
        self.paused = False
        self._flush()

    def _flush(self) -> None:
        if self.paused or self.engine is None:
            return
        if self._pending:
            data = bytes(self._pending)
            self._pending.clear()
            self.engine.on_audio(self._id, data)
        if self._want_done and not self._done_sent and not self._pending:
            self._done_sent = True
            self._want_done = False
            self.engine.on_generation_done(self._id)


def _engine_with(pcm: bytes | None = None, fail: str | None = None, hold_done: bool = False,
                 memory_cap: int = MEMORY_CAP_BYTES):
    clock = Clock()
    renderer = FakeRenderer()
    transport = FakeTransport(pcm if pcm is not None else (b"\x10\x00" * 4000), fail=fail, hold_done=hold_done)
    engine = ReplyEngine(
        generation=GEN, transport=transport, renderer=renderer, now_ns=clock, memory_cap=memory_cap,
    )
    return engine, clock, transport, renderer


def _begin(reply_id: str) -> dict:
    return {"v": 1, "type": "begin_reply", "generation": GEN, "reply_id": reply_id}


def _delta(reply_id: str, text: str) -> dict:
    return {"v": 1, "type": "text_delta", "generation": GEN, "reply_id": reply_id, "text": text}


def _done(reply_id: str) -> dict:
    return {"v": 1, "type": "reply_complete", "generation": GEN, "reply_id": reply_id}


def _flush(reply_id: str, generation: str = GEN) -> dict:
    return {"v": 1, "type": "flush", "generation": generation, "reply_id": reply_id}


def _stop(item_id: str) -> dict:
    return {"v": 1, "type": "stop", "generation": GEN, "id": item_id}


def _line(line_id: str, purpose: str, text: str) -> dict:
    return {
        "v": 1, "type": "speak_line", "generation": GEN, "line_id": line_id,
        "purpose": purpose, "text": text,
    }


def _events(engine: ReplyEngine, name: str) -> list[dict]:
    return [row for row in engine.events if row["event"] == name]


def _release(engine: ReplyEngine, item_id: str) -> dict:
    rows = [row for row in _events(engine, "released") if row["id"] == item_id]
    if not rows:
        raise AssertionError(item_id)
    return rows[-1]


def _finish(engine, clock, renderer) -> None:
    for _ in range(6):
        engine.pump()
    renderer.clock_frames = renderer.base + renderer.frames_written
    engine.pump()
    clock.advance(TAIL_NS)
    engine.pump()


class OwnerTests(unittest.TestCase):
    def test_flush_sends_held_text_without_ending_reply(self) -> None:
        # SP1-T4: flush drains a short pre-tool line; reply stays open for later deltas.
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "Let me look that up"))
        engine.pump()
        self.assertEqual(transport.transcripts, [])
        engine.handle(_flush("r1"))
        engine.pump()
        self.assertEqual(transport.transcripts, ["Let me look that up"])
        engine.handle(_delta("r1", " Tomorrow looks clear overall."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertIn("Tomorrow looks clear overall.", transport.transcripts)
        self.assertEqual(_events(engine, "released"), [])

    def test_flush_wrong_id_or_stale_generation_is_ignored(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "Let me look that up"))
        engine.handle(_flush("other"))
        engine.pump()
        self.assertEqual(transport.transcripts, [])
        engine.handle(_flush("r1", generation="stale-gen"))
        engine.pump()
        self.assertEqual(transport.transcripts, [])
        self.assertEqual(len(_events(engine, "stale_generation")), 1)
        engine.handle(_flush("r1"))
        engine.pump()
        self.assertEqual(transport.transcripts, ["Let me look that up"])

    def test_flush_empty_buffer_synthesizes_nothing(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_flush("r1"))
        engine.pump()
        self.assertEqual(transport.transcripts, [])
        self.assertEqual(transport.connects, 0)

    def test_safe_to_listen_after_drain_and_tail(self) -> None:
        engine, clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertTrue(renderer.frames_written > 0)
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        renderer.clock_frames = renderer.base + renderer.frames_written
        engine.pump()
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        self.assertEqual(len(_events(engine, "playback_finished")), 1)
        clock.advance(TAIL_NS - 1)
        engine.pump()
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        clock.advance(1)
        engine.pump()
        self.assertEqual(_events(engine, "safe_to_listen")[0]["id"], "r1")
        self.assertEqual(_release(engine, "r1")["outcome"], "completed")

    def test_drain_idle_pauses_while_audio_playing(self) -> None:
        engine, clock, _transport, renderer = _engine_with(hold_done=True)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertGreater(renderer.frames_written, 0)
        clock.t = 10_000_000_000
        engine.pump()
        self.assertEqual(_events(engine, "released"), [])
        renderer.clock_frames = renderer.base + renderer.frames_written
        engine.pump()
        clock.t = 10_000_000_000 + IDLE_NS - 100_000_000
        engine.pump()
        self.assertEqual(_events(engine, "released"), [])
        clock.t = 10_000_000_000 + IDLE_NS + 100_000_000
        engine.pump()
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "failed")
        self.assertEqual(released["reason"], "no_final_marker")
        self.assertEqual(_events(engine, "safe_to_listen"), [])

    def test_stop_partial_frames_and_no_safe_to_listen(self) -> None:
        engine, _clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        half = renderer.frames_written // 2
        renderer.clock_frames = renderer.base + half
        self.assertGreater(renderer.unplayed_frames(), 0)
        engine.handle(_stop("r1"))
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "partial")
        self.assertGreater(released["frames_submitted"], 0)
        self.assertLess(released["frames_played"], released["frames_submitted"])
        self.assertEqual(released["frames_played"], half)
        self.assertEqual(renderer.unplayed_frames(), 0)
        self.assertEqual(renderer.flushes, 1)
        self.assertEqual(_events(engine, "safe_to_listen"), [])

    def test_late_text_and_audio_dropped(self) -> None:
        engine, _clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        engine.handle(_stop("r1"))
        submitted = _release(engine, "r1")["frames_submitted"]
        before = len(transport.transcripts)
        engine.on_audio("r1", b"\x10\x00" * 20)
        engine.handle(_delta("r1", "late " + MARKER))
        self.assertEqual(_release(engine, "r1")["frames_submitted"], submitted)
        self.assertEqual(len(transport.transcripts), before)
        self.assertTrue(_events(engine, "audio_dropped"))
        self.assertTrue(any(row["reason"] == "dropped" for row in _events(engine, "text_dropped")))
        self.assertNotIn(MARKER, json.dumps(engine.events))

    def test_device_loss_then_next_reply_opens(self) -> None:
        engine, clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        renderer.fail_writes = 1
        engine.pump()
        self.assertEqual(_release(engine, "r1")["reason"], "device")
        self.assertTrue(renderer.closed)
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        engine.handle(_begin("r2"))
        engine.handle(_delta("r2", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r2"))
        _finish(engine, clock, renderer)
        self.assertEqual(_release(engine, "r2")["outcome"], "completed")
        self.assertEqual(renderer.opens, 2)

    def test_cartesia_error_no_second_connect(self) -> None:
        engine, _clock, transport, _renderer = _engine_with(fail="connect")
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        for _ in range(4):
            engine.pump()
        self.assertEqual(transport.connects, 1)
        self.assertEqual(_release(engine, "r1")["outcome"], "failed")
        self.assertEqual(_release(engine, "r1")["reason"], "cartesia")
        self.assertEqual(_events(engine, "safe_to_listen"), [])

    def test_key_never_in_log(self) -> None:
        key = "fixture-cartesia-key-value"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ZolaClient-dev"
            (root / "secrets").mkdir(parents=True)
            (root / "secrets" / "cartesia_api_key.txt").write_bytes((key + "\n").encode("utf-8"))
            self.assertEqual(read_key(root), key)
            redacted = redact_key_like("authorization " + key + " end", [key])
            self.assertNotIn(key, redacted)
            log_path = root / "logs" / "events.jsonl"
            log = EventLog(log_path, redactor=lambda line: redact_key_like(line, [key]))
            log.log("note", reply_id="r1", detail=key)
            log.close()
            stored = log_path.read_text(encoding="utf-8")
            self.assertNotIn(key, stored)
            self.assertNotIn("cartesia_api_key", stored)
            missing = Path(tmp) / "ZolaClient-dev"
            # The file above exists. A second role folder without a key:
            empty_root = Path(tmp) / "nested"
            empty = empty_root / "ZolaClient-dev"
            empty.mkdir(parents=True)
            err = StringIO()
            with redirect_stderr(err):
                code = main(["owner.py", "--role", "dev", "--data-root", str(empty)])
            self.assertEqual(code, 1)
            text = err.getvalue()
            self.assertEqual(text.strip(), startup_line("key"))
            self.assertNotIn(key, text)
            self.assertNotIn("cartesia_api_key", text)
            self.assertNotIn(str(empty), text)
        engine, _clock, _transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "Hello " + MARKER + " from the reply."))
        blob = json.dumps(engine.events)
        self.assertNotIn(MARKER, blob)
        self.assertNotIn(key, blob)

    def test_audio_longer_than_two_seconds_completes(self) -> None:
        self.assertEqual(HIGH_WATER_BYTES, 4 * RATE * 2)
        pcm = b"\x10\x00" * (3 * RATE)
        engine, clock, _transport, renderer = _engine_with(pcm=pcm)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertGreater(renderer.frames_written, 2 * RATE)
        self.assertEqual(_events(engine, "released"), [])
        _finish(engine, clock, renderer)
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "completed")
        self.assertNotEqual(released["reason"], "backpressure")
        self.assertEqual(_events(engine, "safe_to_listen")[0]["id"], "r1")

    def test_memory_cap_backpressure_no_retry(self) -> None:
        self.assertEqual(MEMORY_CAP_BYTES, 192_000_000)
        engine, _clock, transport, _renderer = _engine_with(pcm=b"\x10\x00" * 2500, memory_cap=4096)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        for _ in range(4):
            engine.pump()
        self.assertEqual(transport.connects, 1)
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "failed")
        self.assertEqual(released["reason"], "backpressure")
        self.assertEqual(_events(engine, "safe_to_listen"), [])

    def test_text_past_cap_completes_truncated(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "a" * TEXT_CAP))
        engine.handle(_delta("r1", "MORE"))
        engine.handle(_done("r1"))
        _finish(engine, clock, renderer)
        self.assertEqual(transport.transcripts, ["a" * TEXT_CAP])
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "completed")
        self.assertEqual(released["reason"], "truncated")
        self.assertTrue(any(row["reason"] == "truncated" for row in _events(engine, "text_dropped")))
        self.assertEqual(_events(engine, "safe_to_listen")[0]["id"], "r1")

    def test_cleaning_matches_hermes(self) -> None:
        self.assertEqual(prepare_spoken_text(SAMPLE, max_chars=None), HERMES_SAMPLE)

    def test_empty_after_cleaning_releases(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "```\nprint(1)\n```"))
        engine.handle(_done("r1"))
        _finish(engine, clock, renderer)
        self.assertEqual(transport.connects, 0)
        self.assertEqual(transport.transcripts, [])
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "completed")
        self.assertEqual(released["frames_submitted"], 0)
        self.assertEqual(released["frames_played"], 0)
        self.assertEqual(_events(engine, "safe_to_listen")[0]["id"], "r1")

    def test_begin_and_queued_line_are_accepted(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        self.assertEqual([row["id"] for row in _events(engine, "accepted")], ["r1"])
        engine.handle(_line("p1", "proactive", "This proactive line is refused."))
        self.assertEqual(_events(engine, "owner_error")[-1]["kind"], "busy")
        self.assertEqual([row["id"] for row in _events(engine, "accepted")], ["r1"])
        # Silent pending reply does not hold clarify — preempt and speak now.
        engine.handle(_line("c1", "clarify", "Could you say that another way please?"))
        self.assertEqual(_release(engine, "r1")["outcome"], "partial")
        self.assertEqual([row["id"] for row in _events(engine, "accepted")], ["r1", "c1"])
        for _ in range(4):
            engine.pump()
        self.assertIn("Could you say that another way please?", transport.transcripts)

    def test_clarify_queues_only_behind_speaking_reply(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This reply is already speaking when the card opens."))
        engine.handle(_line("c1", "clarify", "Could you say that another way please?"))
        self.assertEqual([row["id"] for row in _events(engine, "accepted")], ["r1", "c1"])
        self.assertNotIn("Could you say that another way please?", transport.transcripts)

    def test_stop_drops_queued_clarify_before_it_plays(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This reply is still speaking when the card is answered."))
        engine.handle(_line("c1", "clarify", "Could you say that another way please?"))
        self.assertEqual([row["id"] for row in _events(engine, "accepted")], ["r1", "c1"])
        engine.handle({"v": 1, "type": "stop", "id": "c1", "generation": engine.generation})
        released = [row for row in _events(engine, "released") if row["id"] == "c1"]
        self.assertEqual(len(released), 1)
        self.assertEqual(released[0]["reason"], "stop")
        self.assertNotIn("Could you say that another way please?", transport.transcripts)

    def test_supersede_cancel_clarify_queue_proactive_busy(self) -> None:
        engine, _clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This is the reply that plays before the question."))
        engine.handle(_line("p1", "proactive", "Please say this proactive line now."))
        self.assertEqual(_events(engine, "owner_error")[-1]["kind"], "busy")
        self.assertNotIn("Please say this proactive line now.", transport.transcripts)
        engine.handle(_line("c1", "clarify", "Could you say that another way please?"))
        engine.handle(_done("r1"))
        for _ in range(4):
            engine.pump()
        renderer.clock_frames = renderer.base + renderer.frames_written
        engine.pump()
        engine.pump()
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], [])
        renderer.clock_frames = renderer.base + renderer.frames_written
        engine.pump()
        engine.now_ns.advance(TAIL_NS)
        engine.pump()
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], ["c1"])
        self.assertEqual(_release(engine, "r1")["outcome"], "completed")
        self.assertNotIn("r1", [row["id"] for row in _events(engine, "playback_finished")])
        self.assertEqual(transport.transcripts[0], "This is the reply that plays before the question.")
        self.assertIn("Could you say that another way please?", transport.transcripts[1])

        engine, clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This first reply is long enough to start."))
        engine.pump()
        engine.handle(_begin("r2"))
        self.assertEqual(_release(engine, "r1")["outcome"], "partial")
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        engine.handle(_delta("r2", "This second reply is long enough to finish."))
        engine.handle(_done("r2"))
        _finish(engine, clock, renderer)
        self.assertEqual(_events(engine, "safe_to_listen")[0]["id"], "r2")

    def test_stale_generation_and_wrong_id(self) -> None:
        engine, clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle({"v": 1, "type": "begin_reply", "generation": "stale", "reply_id": "r9"})
        engine.handle(_delta("other", "This wrong id must not be spoken aloud."))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        _finish(engine, clock, renderer)
        self.assertTrue(_events(engine, "stale_generation"))
        self.assertTrue(any(row["id"] == "other" for row in _events(engine, "text_dropped")))
        safes = _events(engine, "safe_to_listen")
        self.assertEqual([row["id"] for row in safes], ["r1"])

    def test_oversize_and_malformed_ipc(self) -> None:
        secret = "zephyr-marker-text"
        raw = (b'{"v":1,"type":"text_delta","text":"' + secret.encode("ascii") + b'"}') + (b"x" * 70000)
        msg, fields = parse_message(raw)
        self.assertIsNone(msg)
        self.assertEqual(fields["kind"], "oversize")
        self.assertEqual(fields["bytes"], len(raw))
        self.assertNotIn(secret, json.dumps(fields))
        bad = b"{not-json " + secret.encode("ascii")
        msg, fields = parse_message(bad)
        self.assertIsNone(msg)
        self.assertEqual(fields["kind"], "malformed")
        self.assertNotIn(secret, json.dumps(fields))
        name = rf"\\.\pipe\Zola.SpeechOwner.unittest.{os.getpid()}"
        handle = create_pipe(name)
        try:
            with self.assertRaises(OSError):
                create_pipe(name)
        finally:
            close_pipe(handle)

    def test_split_code_block_and_url_not_spoken(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        for piece in (
            "Hello there friend. ```python\nprint('secret-code')\n",
            "x = 1\n``` See ",
            "https://example.com/hidden",
            " for notes.",
        ):
            engine.handle(_delta("r1", piece))
        engine.handle(_done("r1"))
        _finish(engine, clock, renderer)
        spoken = " ".join(transport.transcripts)
        self.assertEqual(spoken, "Hello there friend. See for notes.")
        self.assertNotIn("secret-code", spoken)
        self.assertNotIn("example.com", spoken)
        self.assertNotIn("https://", spoken)
        self.assertNotIn("print", spoken)

    def test_stop_discards_buffered_frames(self) -> None:
        engine, _clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertGreater(renderer.unplayed_frames(), 0)
        self.assertGreater(len(renderer.pending), 0)
        writes = renderer.writes
        engine.handle(_stop("r1"))
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "partial")
        self.assertEqual(released["frames_played"], 0)
        self.assertGreater(released["frames_submitted"], 0)
        self.assertEqual(renderer.flushes, 1)
        self.assertEqual(renderer.unplayed_frames(), 0)
        self.assertEqual(bytes(renderer.pending), b"")
        engine.on_audio("r1", b"\x10\x00" * 80)
        engine.pump()
        self.assertEqual(renderer.writes, writes)
        self.assertEqual(bytes(renderer.pending), b"")

    def test_stop_while_write_blocked(self) -> None:
        engine, _clock, _transport, renderer = _engine_with()
        renderer.block_writes = True
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        errors: list[BaseException] = []

        def run() -> None:
            try:
                engine.pump()
            except BaseException as exc:
                errors.append(exc)

        thread = threading.Thread(target=run)
        thread.start()
        self.assertTrue(renderer.write_entered.wait(2))
        engine.handle(_stop("r1"))
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "partial")
        self.assertEqual(released["frames_submitted"], 0)
        self.assertEqual(renderer.writes, 0)
        self.assertEqual(bytes(renderer.pending), b"")
        engine.on_audio("r1", b"\x10\x00" * 80)
        engine.pump()
        self.assertEqual(renderer.writes, 0)

    def test_new_reply_after_stop_plays_no_old_audio(self) -> None:
        old = b"\x11\x00" * 4000
        new = b"\x22\x00" * 4000
        engine, _clock, transport, renderer = _engine_with(pcm=old)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertIn(0x11, renderer.pending)
        engine.handle(_stop("r1"))
        self.assertEqual(bytes(renderer.pending), b"")
        transport.pcm = new
        engine.handle(_begin("r2"))
        self.assertEqual(bytes(renderer.pending), b"")
        self.assertEqual(renderer.unplayed_frames(), 0)
        engine.handle(_delta("r2", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r2"))
        engine.pump()
        self.assertGreater(len(renderer.pending), 0)
        self.assertNotIn(0x11, renderer.pending)
        self.assertEqual(renderer.pending[0], 0x22)

    def test_supersede_and_device_fail_flush(self) -> None:
        old = b"\x11\x00" * 4000
        engine, _clock, transport, renderer = _engine_with(pcm=old)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This first reply is long enough to start."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertGreater(len(renderer.pending), 0)
        transport.pcm = b"\x22\x00" * 4000
        engine.handle(_begin("r2"))
        self.assertEqual(_release(engine, "r1")["outcome"], "partial")
        self.assertGreaterEqual(renderer.flushes, 1)
        self.assertEqual(bytes(renderer.pending), b"")
        engine.handle(_delta("r2", "This second reply is long enough to finish."))
        engine.handle(_done("r2"))
        engine.pump()
        self.assertGreater(len(renderer.pending), 0)
        self.assertNotIn(0x11, renderer.pending)

        engine, _clock, _transport, renderer = _engine_with(pcm=old)
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertGreater(renderer.unplayed_frames(), 0)
        renderer.fail_writes = 1
        engine.on_audio("r1", b"\x33\x00" * 100)
        engine.pump()
        released = _release(engine, "r1")
        self.assertEqual(released["reason"], "device")
        self.assertGreater(released["frames_submitted"], 0)
        self.assertEqual(renderer.flushes, 1)
        self.assertEqual(bytes(renderer.pending), b"")
        self.assertTrue(renderer.closed)
        engine.handle(_begin("r2"))
        self.assertEqual(bytes(renderer.pending), b"")
        self.assertFalse(renderer.closed)

    def test_context_renews_after_audio_gap_and_completes(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        first = renderer.frames_written
        self.assertGreater(first, 0)
        self.assertEqual(transport.connects, 1)
        clock.advance(CONTEXT_EXPIRE_NS + 1)
        engine.handle(_delta("r1", "Here is the rest of the spoken reply."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertEqual(transport.renewals, 1)
        self.assertEqual(transport.connects, 1)
        self.assertEqual(transport.reconnects, 0)
        renewed = _events(engine, "context_renewed")
        self.assertEqual([row["count"] for row in renewed], [1])
        self.assertNotIn("text", renewed[0])
        self.assertEqual(len(transport.transcripts), 2)
        self.assertEqual(renderer.frames_written, first * 2)
        _finish(engine, clock, renderer)
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], ["r1"])
        released = _events(engine, "released")
        self.assertEqual([row["id"] for row in released], ["r1"])
        self.assertEqual(released[0]["outcome"], "completed")

    def test_context_renew_reconnects_when_socket_closed(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        transport.ws_open = False
        clock.advance(CONTEXT_EXPIRE_NS + 1)
        engine.handle(_delta("r1", "Here is the rest of the spoken reply."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertEqual(transport.renewals, 1)
        self.assertEqual(transport.reconnects, 1)
        self.assertEqual(transport.connects, 2)
        _finish(engine, clock, renderer)
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], ["r1"])
        self.assertEqual(_release(engine, "r1")["outcome"], "completed")

    def test_renewed_context_error_fails_once(self) -> None:
        engine, clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        transport.fail = "renewed"
        clock.advance(CONTEXT_EXPIRE_NS + 1)
        engine.handle(_delta("r1", "Here is the rest of the spoken reply. "))
        engine.pump()
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "failed")
        self.assertEqual(released["reason"], "cartesia")
        self.assertEqual(transport.renewals, 1)
        self.assertEqual(_events(engine, "safe_to_listen"), [])
        engine.handle(_delta("r1", "This further text must not open another context."))
        engine.pump()
        self.assertEqual(transport.renewals, 1)
        self.assertEqual(transport.connects, 1)

    def test_stop_between_take_and_write_writes_nothing(self) -> None:
        engine, _clock, _transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        writes = renderer.writes
        epoch = renderer.epoch()
        self.assertGreater(writes, 0)
        engine.on_audio("r1", b"\x44\x00" * 200)
        renderer.before_write = lambda: engine.handle(_stop("r1"))
        engine.pump()
        self.assertGreater(renderer.epoch(), epoch)
        self.assertEqual(renderer.writes, writes)
        self.assertNotIn(0x44, renderer.pending)
        self.assertEqual(_release(engine, "r1")["outcome"], "partial")

    def test_expiry_race_renews_once_and_resends(self) -> None:
        self.assertEqual(CONTEXT_RENEW_NS, 700_000_000)
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        clock.advance(CONTEXT_RENEW_NS - 1)
        engine.handle(_delta("r1", "Still inside the renew margin for now. "))
        engine.pump()
        self.assertEqual(transport.renewals, 0)
        transport.race_expiry = True
        engine.handle(_delta("r1", "This send races the context expiry. "))
        engine.pump()
        raced = [row for row in transport.transcripts if "races the context expiry" in row]
        self.assertEqual(len(raced), 2)
        self.assertEqual(transport.renewals, 1)
        self.assertEqual(_events(engine, "released"), [])
        engine.handle(_done("r1"))
        _finish(engine, clock, renderer)
        self.assertEqual(_release(engine, "r1")["outcome"], "completed")
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], ["r1"])
        self.assertEqual(transport.renewals, 1)

    def test_socket_close_pending_fails_and_idle_renews(self) -> None:
        engine, _clock, _transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        engine.on_socket_closed("r1")
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "failed")
        self.assertEqual(released["reason"], "connection_lost")
        self.assertEqual(_events(engine, "safe_to_listen"), [])

        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak. "))
        engine.pump()
        engine.on_context_settled("r1")
        transport.ws_open = False
        engine.on_socket_closed("r1")
        self.assertEqual(_events(engine, "released"), [])
        clock.advance(CONTEXT_RENEW_NS + 1)
        engine.handle(_delta("r1", "Here is the rest of the spoken reply. "))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertEqual(transport.reconnects, 1)
        self.assertEqual(transport.connects, 2)
        _finish(engine, clock, renderer)
        self.assertEqual(_release(engine, "r1")["outcome"], "completed")
        self.assertEqual([row["id"] for row in _events(engine, "safe_to_listen")], ["r1"])

    def test_slow_device_never_pauses_the_socket_read(self) -> None:
        engine, _clock, transport, _renderer = _engine_with()
        engine.handle(_begin("r1"))
        chunk = b"\x01\x00" * (HIGH_WATER_BYTES // 2 + 100)
        engine.on_audio("r1", chunk)
        held = len(engine.unwritten)
        engine.on_audio("r1", chunk)
        self.assertGreater(len(engine.unwritten), held)
        self.assertGreater(len(engine.unwritten), HIGH_WATER_BYTES)
        self.assertEqual(transport.pause_calls, 0)
        self.assertFalse(transport.paused)

    def test_stop_during_buffer_then_next_reply_plays(self) -> None:
        engine, clock, transport, renderer = _engine_with()
        engine.handle(_begin("r1"))
        chunk = b"\x01\x00" * (HIGH_WATER_BYTES // 2 + 100)
        engine.on_audio("r1", chunk)
        engine.on_audio("r1", chunk)
        engine.handle(_stop("r1"))
        engine.pump()
        self.assertEqual(_release(engine, "r1")["outcome"], "partial")
        engine.handle(_begin("r2"))
        engine.handle(_delta("r2", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r2"))
        _finish(engine, clock, renderer)
        released = _release(engine, "r2")
        self.assertEqual(released["outcome"], "completed")
        self.assertGreater(released["frames_played"], 0)
        self.assertEqual(transport.pause_calls, 0)

    def test_first_audible_uses_the_device_clock(self) -> None:
        engine, _clock, _transport, renderer = _engine_with()
        renderer.clock_frames = -1
        qpc = {"n": 111}
        renderer.read_clock = lambda: type("Reading", (), {"frames": renderer.clock_frames, "qpc_ns": qpc["n"]})()
        renderer.reply_base_frames = lambda: renderer.base
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertEqual(_events(engine, "first_audible"), [])
        qpc["n"] = 999_000_000
        renderer.clock_frames = renderer.base
        engine.pump()
        stamped = _events(engine, "first_audible")
        self.assertEqual(len(stamped), 1)
        self.assertEqual(stamped[0]["t_ns"], 999_000_000)
        self.assertEqual(stamped[0]["id"], "r1")

    def test_mouth_sync_is_emit_time_minus_device_time(self) -> None:
        engine, clock, _transport, renderer = _engine_with()
        # Forty seconds of frame-counter disagreement used to become the logged offset.
        renderer.clock_frames = 24000 * 40
        renderer.play_ns = 5_000_000_000
        renderer.pending_play_ns = lambda: renderer.play_ns
        engine.handle(_begin("r1"))
        engine.handle(_delta("r1", "This sentence is definitely long enough to speak."))
        engine.handle(_done("r1"))
        engine.pump()
        self.assertEqual(_events(engine, "mouth"), [])
        clock.advance(renderer.play_ns)
        engine.pump()
        self.assertTrue(_events(engine, "mouth"))
        _finish(engine, clock, renderer)
        sync = _events(engine, "mouth_sync")
        self.assertEqual(len(sync), 1)
        self.assertLessEqual(sync[0]["median_ms"], 1)
        self.assertLessEqual(sync[0]["worst_ms"], 1)


if __name__ == "__main__":
    unittest.main()
