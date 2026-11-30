"""Owner suite. Fakes only: no device, no network, no key file contents in logs."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from adapters.base import redact_key_like
from common.events import EventLog
from engine import (
    HIGH_WATER_BYTES,
    IDLE_NS,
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
    def __init__(self) -> None:
        self.closed = True
        self.frames_written = 0
        self.stream_frames_total = 0
        self.base = 0
        self.clock_frames = 0
        self.opens = 0
        self.fail_writes = 0

    def open(self) -> None:
        self.closed = False
        self.opens += 1

    def close(self) -> None:
        self.closed = True

    def start(self) -> None:
        if self.closed:
            raise RuntimeError("device")

    def reset_reply_counters(self) -> None:
        self.base = self.stream_frames_total
        self.frames_written = 0

    def write(self, pcm: bytes, timeout_s: float = 30.0) -> int:
        del timeout_s
        if self.fail_writes:
            self.fail_writes -= 1
            raise RuntimeError("device")
        if self.closed:
            raise RuntimeError("device")
        frames = len(pcm) // 2
        self.frames_written += frames
        self.stream_frames_total += frames
        return frames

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
        self.transcripts: list[str] = []
        self.cancels: list[str] = []
        self.engine = None
        self.paused = False
        self._id = None
        self._pending = bytearray()
        self._want_done = False
        self._done_sent = False

    def connect(self, reply_id: str) -> None:
        self.connects += 1
        self._id = reply_id
        self._done_sent = False
        self._want_done = False
        if self.fail == "connect":
            self.engine.on_error(reply_id, "connect_failed", "x")
            return
        self.engine.on_connected(reply_id)

    def send_text(self, reply_id: str, text: str) -> None:
        self.transcripts.append(text)
        if self.fail == "service":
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

    def cancel(self, reply_id: str) -> None:
        self.cancels.append(reply_id)
        self._pending.clear()
        self._want_done = False

    def pause_read(self) -> None:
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
        renderer.clock_frames = renderer.base + (renderer.frames_written // 2)
        engine.handle(_stop("r1"))
        released = _release(engine, "r1")
        self.assertEqual(released["outcome"], "partial")
        self.assertGreater(released["frames_submitted"], 0)
        self.assertLess(released["frames_played"], released["frames_submitted"])
        self.assertEqual(released["frames_played"], renderer.frames_written // 2)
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


if __name__ == "__main__":
    unittest.main()
