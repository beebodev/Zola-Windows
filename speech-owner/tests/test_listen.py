"""Listening suite. Fakes for the state machine. One model-backed wake test.

A missing or mismatched model folder fails that test. It does not skip.
"""

from __future__ import annotations

import json
import os
import socket
import unittest
import wave
from pathlib import Path

import numpy as np

from engine import ReplyEngine
from ipc import parse_message, wire_line
from listen_config import (
    FIRST_HOLD_S,
    MAX_CAPTURE_S,
    PREROLL_FLOOR_NS,
    PROVISIONAL_SILENCE_S,
    RESUME_HOLD_S,
    SAMPLE_RATE,
    VAD_WINDOW,
    WAKE_START_BEFORE_NS,
)
from listener.models import ModelManifestError, check_manifest, manifest_message, models_root
from listener.session import ListenSession

NS = 1_000_000_000
ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "wake"


class AmpVad:
    def reset(self) -> None:
        return None

    def is_speech(self, window: np.ndarray) -> bool:
        return float(np.max(np.abs(window))) > 0.02

    def speech_prob(self, window: np.ndarray) -> float:
        # Above NOISE_MIN_PEAK_VAD (0.95) so enforce mode keeps ordinary fixtures.
        return 0.99 if self.is_speech(window) else 0.05


class PeakVad:
    """Scripted peak for noise-filter checks. Speech windows report a fixed peak."""

    def __init__(self, peak: float) -> None:
        self._peak = float(peak)

    def reset(self) -> None:
        return None

    def is_speech(self, window: np.ndarray) -> bool:
        return float(np.max(np.abs(window))) > 0.02

    def speech_prob(self, window: np.ndarray) -> float:
        return self._peak if self.is_speech(window) else 0.05


class ScriptFinal:
    def __init__(self, text: str | None = None):
        self.calls = 0
        self.pending = None
        self.starts: list[int] = []
        self.last_pcm = np.zeros(0, dtype=np.int16)
        self._text = text

    def start(self, gen: int, pcm: np.ndarray, start_ns: int) -> None:
        self.calls += 1
        self.starts.append(start_ns)
        self.last_pcm = pcm
        label = self._text if self._text is not None else f"take-{self.calls}"
        self.pending = (gen, (True, label))

    def poll(self, gen: int):
        if self.pending and self.pending[0] == gen:
            return self.pending[1]
        return None

    def discard(self, gen: int) -> None:
        if self.pending and self.pending[0] == gen:
            self.pending = None


class GateFinal(ScriptFinal):
    def start(self, gen: int, pcm: np.ndarray, start_ns: int) -> None:
        self.calls += 1
        self.starts.append(start_ns)
        self.last_pcm = pcm
        self.pending = (gen, None)

    def poll(self, gen: int):
        if self.pending and self.pending[0] == gen:
            return self.pending[1]
        return None

    def release(self) -> None:
        if self.pending is not None:
            self.pending = (self.pending[0], (True, "late-result"))


class Partial:
    def reset(self) -> None:
        return None

    def accept(self, pcm: np.ndarray) -> str:
        del pcm
        return "partial-secret-qx"


def _samples(windows: int, amplitude: int) -> np.ndarray:
    return np.full(windows * VAD_WINDOW, amplitude, dtype=np.int16)


def _feed(session: ListenSession, windows: int, amplitude: int, t_ns: int) -> int:
    pcm = _samples(windows, amplitude)
    session.push(pcm, t_ns)
    return t_ns + pcm.size * NS // SAMPLE_RATE


def _open(session: ListenSession, t_ns: int, kind: str = "Manual", capture_id: str = "c1", **extra) -> None:
    msg = {"type": "open_capture", "capture_id": capture_id, "kind": kind, "request_ns": t_ns}
    msg.update(extra)
    session.command(msg)


def _kinds(events: list[dict]) -> list[str]:
    return [event["event"] for event in events]


class ListenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.final = ScriptFinal()
        self.session = ListenSession(AmpVad(), self.final, partial=Partial())

    def _silence_until_commit(self, t_ns: int, windows: int) -> list[dict]:
        before = _feed(self.session, windows - 1, 0, t_ns)
        self.assertNotIn("capture_candidate", _kinds(self.session.poll()))
        _feed(self.session, 1, 0, before)
        return self.session.poll()

    def test_clean_stop_commits_at_first_hold_and_not_before(self) -> None:
        t = _feed(self.session, 0, 0, 0)
        _open(self.session, 0)
        t = _feed(self.session, 16, 8000, t)
        t = _feed(self.session, 10, 0, t)
        early = self.session.poll()
        self.assertEqual(self.final.calls, 1)
        self.assertNotIn("capture_candidate", _kinds(early))
        t = _feed(self.session, 46, 0, t)
        self.assertNotIn("capture_candidate", _kinds(self.session.poll()))
        _feed(self.session, 2, 0, t)
        done = self.session.poll()
        candidates = [event for event in done if event["event"] == "capture_candidate"]
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["text"], "take-1")
        self.assertEqual(self.final.calls, 1)
        self.assertIn("capture_ended", _kinds(done))
        self.assertEqual(FIRST_HOLD_S, 1.8)
        self.assertEqual(PROVISIONAL_SILENCE_S, 0.3)

    def test_resume_inside_first_hold_uses_second_hold(self) -> None:
        _open(self.session, 0)
        t = _feed(self.session, 16, 8000, 0)
        t = _feed(self.session, 20, 0, t)
        self.assertEqual(self.final.calls, 1)
        self.assertNotIn("capture_candidate", _kinds(self.session.poll()))
        t = _feed(self.session, 16, 8000, t)
        t = _feed(self.session, 70, 0, t)
        mid = self.session.poll()
        self.assertNotIn("capture_candidate", _kinds(mid))
        t = _feed(self.session, 12, 0, t)
        done = self.session.poll()
        candidates = [event for event in done if event["event"] == "capture_candidate"]
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["text"], "take-2")
        self.assertEqual(self.final.calls, 2)
        self.assertEqual(RESUME_HOLD_S, 2.5)
        self.assertNotIn("partial-secret-qx", json.dumps(done))

    def test_pad_is_clamped_to_first_kept_sample(self) -> None:
        playback_end = 0
        self.session.note_playback_end(playback_end)
        first_kept = PREROLL_FLOOR_NS
        marker = _samples(3520 // VAD_WINDOW, 7000)
        # 3520 samples is the 220 ms tail, which ends before the floor.
        self.assertLess(3520 * NS // SAMPLE_RATE, first_kept)
        self.session.push(np.full(3520, 7000, dtype=np.int16), playback_end)
        speech_at = first_kept
        self.session.push(_samples(16, 8000), speech_at)
        _open(self.session, first_kept + 500_000_000)
        t = speech_at + 16 * VAD_WINDOW * NS // SAMPLE_RATE
        t = _feed(self.session, 60, 0, t)
        done = self.session.poll()
        self.assertTrue(any(event["event"] == "capture_candidate" for event in done))
        self.assertEqual(self.final.starts[0], first_kept)
        self.assertNotIn(7000, self.final.last_pcm.tolist())
        del marker

    def test_pre_roll_keeps_nothing_before_the_floor(self) -> None:
        playback_end = 2_000_000_000
        self.session.note_playback_end(playback_end)
        floor = playback_end + PREROLL_FLOOR_NS
        request = playback_end + 720_000_000
        self.session.push(np.full(16000, 7000, dtype=np.int16), playback_end - 200_000_000)
        _open(self.session, request)
        accepting = [event for event in self.session.poll() if event["event"] == "capture_accepting"]
        self.assertEqual(int(accepting[0]["t_audio_start"]), floor)
        self.assertGreaterEqual(floor, playback_end + 220_000_000)

    def test_wake_start_is_before_the_detector_end(self) -> None:
        end = 5_000_000_000
        self.session.inject_keyword(end)
        wake = self.session.poll()[0]
        start = end - WAKE_START_BEFORE_NS
        self.session.push(np.full(8000, 7000, dtype=np.int16), start - 8000 * NS // SAMPLE_RATE)
        _open(self.session, end + 100_000_000, kind="Wake", wake_id=wake["id"])
        events = self.session.poll()
        self.assertEqual(events[0]["result"], "accepted")
        self.assertEqual(int(events[1]["t_audio_start"]), start)
        self.session.push(_samples(16, 8000), start)
        t = start + 16 * VAD_WINDOW * NS // SAMPLE_RATE
        _feed(self.session, 60, 0, t)
        self.session.poll()
        self.assertEqual(self.final.starts[0], start)
        self.assertNotIn(7000, self.final.last_pcm.tolist())

    def test_wake_candidate_drops_a_leading_phrase(self) -> None:
        self.final._text = "Hey Zola what time is it"
        end = 5_000_000_000
        self.session.inject_keyword(end)
        wake = self.session.poll()[0]
        start = end - WAKE_START_BEFORE_NS
        _open(self.session, end, kind="Wake", wake_id=wake["id"])
        t = _feed(self.session, 16, 8000, start)
        t = _feed(self.session, 60, 0, t)
        done = self.session.poll()
        candidates = [event for event in done if event["event"] == "capture_candidate"]
        self.assertEqual(candidates[0]["text"], "what time is it")
        manual = ListenSession(AmpVad(), ScriptFinal("Hey Zola what time is it"), partial=Partial())
        _open(manual, 0)
        t = _feed(manual, 16, 8000, 0)
        _feed(manual, 60, 0, t)
        kept = [event for event in manual.poll() if event["event"] == "capture_candidate"]
        self.assertEqual(kept[0]["text"], "Hey Zola what time is it")

    def test_second_keyword_during_hold_does_not_open_another(self) -> None:
        self.session.inject_keyword(1_000_000)
        self.session.inject_keyword(1_100_000)
        events = self.session.poll()
        self.assertEqual(_kinds(events).count("wake_detected"), 1)

    def test_cancel_sends_no_candidate(self) -> None:
        _open(self.session, 0)
        _feed(self.session, 16, 8000, 0)
        self.session.command({"type": "cancel_capture", "capture_id": "c1", "reason": "cancel"})
        events = self.session.poll()
        self.assertNotIn("capture_candidate", _kinds(events))
        self.assertEqual(events[-1]["reason"], "cancel")

    def test_second_open_is_busy(self) -> None:
        _open(self.session, 0)
        _open(self.session, 10, capture_id="c2")
        events = self.session.poll()
        self.assertEqual(events[-1]["result"], "busy")

    def test_playback_overlap_discards_the_capture(self) -> None:
        _open(self.session, 1_000)
        self.session.poll()
        self.session.note_render(1_001)
        events = self.session.poll()
        self.assertEqual(events[-1]["event"], "capture_failed")
        self.assertEqual(events[-1]["reason"], "playback_overlap")
        self.assertNotIn("capture_candidate", _kinds(events))

    def test_discontinuity_is_not_filled(self) -> None:
        _open(self.session, 0)
        t = _feed(self.session, 4, 8000, 0)
        self.session.push(_samples(4, 8000), t, discontinuity=True, device_frames=4 * VAD_WINDOW)
        events = self.session.poll()
        failed = events[-1]
        self.assertEqual(failed["reason"], "discontinuity")
        self.assertIn("gap_start", failed)
        self.assertNotIn("capture_candidate", _kinds(events))

    def test_gap_before_speech_is_not_a_failed_capture(self) -> None:
        """A flag before VAD speech start keeps the capture. A later one still fails it."""
        pre = _samples(4, 0)
        self.session.push(pre, 0)
        opened_at = pre.size * NS // SAMPLE_RATE
        _open(self.session, opened_at)
        silent = _samples(2, 0)
        self.session.push(silent, opened_at, timestamp_error=True, device_frames=silent.size)
        events = self.session.poll()
        gaps = [event for event in events if event["event"] == "gap_before_speech"]
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["len"], silent.size)
        self.assertEqual(gaps[0]["preroll_lost"], pre.size)
        self.assertNotIn("capture_failed", _kinds(events))
        t = opened_at + silent.size * NS // SAMPLE_RATE
        t = _feed(self.session, 8, 8000, t)
        speech = _samples(2, 8000)
        self.session.push(speech, t, discontinuity=True, device_frames=speech.size)
        failed = self.session.poll()
        self.assertEqual(failed[-1]["event"], "capture_failed")
        self.assertEqual(failed[-1]["reason"], "discontinuity")
        self.assertNotIn("capture_candidate", _kinds(failed))

    def test_position_jump_fails_the_capture(self) -> None:
        _open(self.session, 0)
        pcm = _samples(4, 8000)
        self.session.push(pcm, 0, device_position=0, device_frames=pcm.size)
        t = pcm.size * NS // SAMPLE_RATE
        self.session.push(pcm, t, device_position=99999, device_frames=pcm.size)
        events = self.session.poll()
        self.assertEqual(events[-1]["reason"], "discontinuity")

    def test_mix_rate_position_step_is_contiguous(self) -> None:
        from wasapi.capture import client_position

        self.assertEqual(client_position(47520, SAMPLE_RATE, 48000), 15840)
        self.assertEqual(client_position(48000, SAMPLE_RATE, 48000) - 15840, 160)
        _open(self.session, 0)
        pcm = _samples(1, 8000)
        # 512 client frames are 1536 frames at the 48 kHz mix rate.
        pos = 0
        t = 0
        for i in range(4):
            scaled = client_position(pos, SAMPLE_RATE, 48000)
            self.assertEqual(scaled, i * pcm.size)
            self.session.push(pcm, t, device_position=scaled, device_frames=pcm.size)
            t += pcm.size * NS // SAMPLE_RATE
            pos += pcm.size * 3
        self.assertNotIn("capture_failed", _kinds(self.session.poll()))
        skipped = client_position(pos + pcm.size * 3, SAMPLE_RATE, 48000)
        self.session.push(pcm, t, device_position=skipped, device_frames=pcm.size)
        self.assertEqual(self.session.poll()[-1]["reason"], "discontinuity")

    def test_silent_flag_is_not_a_gap(self) -> None:
        _open(self.session, 0)
        self.session.push(_samples(4, 0), 0, silent=True)
        t = _feed(self.session, 16, 8000, 4 * VAD_WINDOW * NS // SAMPLE_RATE)
        _feed(self.session, 60, 0, t)
        events = self.session.poll()
        self.assertTrue(any(event["event"] == "capture_candidate" for event in events))
        ended = [event for event in events if event["event"] == "capture_ended"][0]
        self.assertGreaterEqual(ended["silent_packets"], 1)
        self.assertNotIn("capture_failed", _kinds(events))

    def test_mic_loss_and_overrun_and_max_length(self) -> None:
        _open(self.session, 0)
        self.session.mic_lost()
        lost = self.session.poll()
        self.assertEqual(lost[-1]["reason"], "mic_lost")
        _open(self.session, 0, capture_id="c2")
        self.session.overrun()
        self.assertEqual(self.session.poll()[-1]["reason"], "overrun")
        _open(self.session, 0, capture_id="c3")
        frames = int(MAX_CAPTURE_S * SAMPLE_RATE)
        self.session.push(np.full(frames, 8000, dtype=np.int16), 0)
        events = self.session.poll()
        candidates = [event for event in events if event["event"] == "capture_candidate"]
        self.assertEqual(len(candidates), 1)
        self.assertEqual([event["reason"] for event in events if event["event"] == "capture_ended"], ["max_length"])

    def test_no_speech_ends_without_a_candidate(self) -> None:
        _open(self.session, 0)
        windows = int(15.1 * SAMPLE_RATE // VAD_WINDOW) + 1
        _feed(self.session, windows, 0, 0)
        events = self.session.poll()
        self.assertEqual(events[-1]["reason"], "no_speech")
        self.assertNotIn("capture_candidate", _kinds(events))

    def test_stale_cancel_is_ignored(self) -> None:
        _open(self.session, 0)
        self.session.command({"type": "cancel_capture", "capture_id": "other", "reason": "cancel"})
        events = self.session.poll()
        self.assertEqual(events[-1]["event"], "capture_ignored")
        self.assertIsNotNone(self.session.cap)

    def test_late_final_logs_excess_ticks(self) -> None:
        gate = GateFinal()
        session = ListenSession(AmpVad(), gate)
        _open(session, 0)
        t = _feed(session, 16, 8000, 0)
        _feed(session, 60, 0, t)
        self.assertNotIn("capture_candidate", _kinds(session.poll()))
        gate.release()
        _feed(session, 1, 0, t + 60 * VAD_WINDOW * NS // SAMPLE_RATE)
        done = session.poll()
        candidate = [event for event in done if event["event"] == "capture_candidate"]
        self.assertEqual(len(candidate), 1)
        self.assertGreater(candidate[0]["stt_excess_ticks"], 0)

    def test_candidate_text_is_on_the_wire_and_not_in_the_log(self) -> None:
        marker = "qx-listen-marker"
        session = ListenSession(AmpVad(), ScriptFinal(marker))
        logged: list[str] = []

        class Adapter:
            def handle(self, msg):
                session.command(msg)

            def note_playback_end(self, t_ns):
                session.note_playback_end(t_ns)

            def note_render(self, t_ns):
                session.note_render(t_ns)

            def poll(self):
                return session.poll()

        def listener(record: dict) -> None:
            fields = {key: value for key, value in record.items() if key not in ("event", "id", "t_ns", "text")}
            logged.append(json.dumps({"event": record["event"], **fields}))
            line = wire_line(record)
            if line is not None:
                logged.append("wire " + line)

        class Transport:
            engine = None

            def ensure_context(self, reply_id):
                return None

            def send_text(self, text):
                return None

            def finish_context(self, reply_id):
                return None

            def cancel_context(self, reply_id):
                return None

            def close(self):
                return None

        class Renderer:
            frames_written = 0
            stream_frames_total = 0

            def epoch(self):
                return 0

            def write(self, chunk, epoch=None):
                return 0

            def playback_finished(self):
                return True

            def reset_reply_counters(self):
                return None

        engine = ReplyEngine(generation="g1", transport=Transport(), renderer=Renderer(), now_ns=lambda: 0, listener=listener)
        engine.listen = Adapter()
        engine.handle({"v": 1, "generation": "g1", "type": "open_capture", "capture_id": "c1", "kind": "Manual"})
        engine.pump()
        _feed(session, 16, 8000, 0)
        _feed(session, 60, 0, 16 * VAD_WINDOW * NS // SAMPLE_RATE)
        engine.pump()
        blob = "\n".join(logged)
        log_lines = [line for line in logged if not line.startswith("wire ")]
        wire_lines = [line for line in logged if line.startswith("wire ")]
        self.assertNotIn(marker, "\n".join(log_lines))
        self.assertTrue(any(marker in line for line in wire_lines))
        self.assertNotIn(marker, json.dumps(engine.events))
        self.assertNotIn(marker, blob.split("wire ")[0])

    def test_stale_generation_does_not_open(self) -> None:
        class Transport:
            engine = None

        engine = ReplyEngine(generation="g1", transport=Transport(), renderer=object(), now_ns=lambda: 0)
        engine.listen = self.session
        engine.handle({"v": 1, "generation": "nope", "type": "open_capture", "capture_id": "c1", "kind": "Manual"})
        engine.pump()
        self.assertTrue(any(event["event"] == "stale_generation" for event in engine.events))
        self.assertIsNone(self.session.cap)

    def test_ipc_rejects_bad_capture_messages(self) -> None:
        good = json.dumps({
            "v": 1, "generation": "g", "type": "open_capture", "capture_id": "c", "kind": "Clarify",
            "reply_id": "r",
        }).encode()
        msg, err = parse_message(good)
        self.assertIsNone(err)
        self.assertEqual(msg["kind"], "Clarify")
        bad_kind = json.dumps({
            "v": 1, "generation": "g", "type": "open_capture", "capture_id": "c", "kind": "Other",
        }).encode()
        _msg, err = parse_message(bad_kind)
        self.assertEqual(err["kind"], "open_capture")
        _msg, err = parse_message(b"x" * 65537)
        self.assertEqual(err["kind"], "oversize")
        _msg, err = parse_message(b"{")
        self.assertEqual(err["kind"], "malformed")
        self.assertNotIn("text", err)

    def test_manifest_mismatch_message_and_real_folder(self) -> None:
        missing = Path(os.environ["TEMP"]) / "zola-models-missing"
        with self.assertRaises(ModelManifestError) as caught:
            check_manifest(missing)
        self.assertEqual(str(caught.exception), manifest_message(missing))
        real = models_root()
        self.assertEqual(
            manifest_message(real),
            "model manifest mismatch or missing: " + str(real),
        )
        check_manifest(real)

    def test_listener_sources_do_not_import_sockets(self) -> None:
        files = list((ROOT / "listener").glob("*.py"))
        files.append(ROOT / "wasapi" / "capture.py")
        banned = ("import socket", "import websockets", "import urllib", "import http", "from socket ", "requests")
        for path in files:
            text = path.read_text(encoding="utf-8")
            for token in banned:
                self.assertNotIn(token, text, path.name)

    def test_building_a_session_does_not_open_a_socket(self) -> None:
        real = socket.socket

        def blocked(*_args, **_kwargs):
            raise AssertionError("socket opened")

        socket.socket = blocked
        try:
            ListenSession(AmpVad(), ScriptFinal())
        finally:
            socket.socket = real

    def test_consumer_stall_at_open_is_not_a_discontinuity(self) -> None:
        import threading
        import time
        from types import SimpleNamespace

        from listener.runtime import ListenRuntime

        session = ListenSession(AmpVad(), ScriptFinal(), partial=Partial())
        runtime = ListenRuntime(session)
        stop = threading.Event()
        offered = {"n": 0}

        def produce() -> None:
            t = 0
            step = VAD_WINDOW * NS // SAMPLE_RATE
            while not stop.is_set():
                pcm = _samples(1, 0)
                runtime.offer_packet(SimpleNamespace(
                    pcm=pcm,
                    t0_ns=t,
                    n_frames=pcm.size,
                    discontinuity=False,
                    timestamp_error=False,
                    silent=False,
                    device_position=None,
                ))
                offered["n"] += 1
                t += step
                time.sleep(0.01)

        thread = threading.Thread(target=produce, daemon=True)
        thread.start()
        time.sleep(0.05)
        before = offered["n"]
        _open(session, 0)
        time.sleep(0.15)
        self.assertGreater(offered["n"], before)
        events: list[dict] = []
        end = time.perf_counter() + 0.30
        while time.perf_counter() < end:
            events.extend(runtime.poll())
            time.sleep(0.01)
        stop.set()
        thread.join(timeout=1.0)
        failed = [
            event for event in events
            if event.get("event") == "capture_failed" and event.get("reason") == "discontinuity"
        ]
        self.assertEqual(failed, [])

    def test_s1_reset_builds_the_spare_off_the_caller(self) -> None:
        import threading
        import time

        from listener.stt import SpareStream

        idents: list[int] = []

        def factory():
            idents.append(threading.get_ident())
            return object()

        slot = SpareStream(factory)
        main = threading.get_ident()
        self.assertEqual(idents, [main, main])
        slot.reset()
        time.sleep(0.1)
        self.assertEqual(sum(1 for item in idents if item == main), 2)
        self.assertEqual(len(idents), 3)

    def test_wake_knobs_are_the_boost_row(self) -> None:
        from listener.runtime import config_fields

        fields = config_fields()
        self.assertEqual(fields["keywords_score"], 3.0)
        self.assertEqual(fields["max_active_paths"], 8)
        self.assertAlmostEqual(fields["keywords_threshold"], 0.29)
        self.assertEqual(fields["num_trailing_blanks"], 1)
        self.assertEqual(fields["wake_start_before_ns"], 450_000_000)
        self.assertEqual(fields["capture_buffer_s"], 1.0)
        self.assertEqual(fields["mic_reopen_s"], 2.0)
        self.assertEqual(fields["noise_filter_mode"], "enforce")
        self.assertAlmostEqual(fields["noise_min_peak_vad"], 0.95)

    def test_mic_loss_reopens_when_default_returns(self) -> None:
        from common.clock import now_ns
        from listener.runtime import ListenRuntime
        from wasapi.capture import CaptureOpenError

        class FakeMic:
            available = False
            instances: list = []

            def __init__(self, on_packet, on_fault=None):
                self.on_packet = on_packet
                self.on_fault = on_fault
                self.device_id = "dev-" + str(len(FakeMic.instances))
                self.native_rate = SAMPLE_RATE
                self.position_rate = SAMPLE_RATE
                self.buffer_frames = 1600
                self.buffer_hns_requested = 10_000_000
                self.mmcss_task = "Pro Audio"
                self.raw_applied = True
                self.closed = False
                FakeMic.instances.append(self)

            def open(self) -> None:
                if not FakeMic.available:
                    raise CaptureOpenError("no_mic", "denied")
                self.closed = False

            def start(self) -> None:
                return None

            def close(self) -> None:
                self.closed = True

            def poll_default(self) -> None:
                return None

        session = ListenSession(AmpVad(), ScriptFinal("ok"))
        session.command({"type": "wake_arm"})
        runtime = ListenRuntime(
            session,
            mic_factory=lambda on_packet, on_fault: FakeMic(on_packet, on_fault),
        )
        FakeMic.available = True
        runtime._reopen()
        self.assertFalse(runtime._lost)
        self.assertEqual(session.poll()[-1]["state"], "reopened")
        armed = session.armed
        FakeMic.available = False
        runtime.offer_fault("mic_lost", "endpoint")
        events = runtime.poll()
        self.assertTrue(runtime._lost)
        self.assertEqual([e["state"] for e in events if e.get("event") == "mic_state"][-1], "lost")
        FakeMic.available = True
        runtime._last_reopen_ns = 0
        runtime._reopen_force = True
        # Bypass the live default-endpoint check; the fake controls availability.
        runtime._default_available = lambda: True  # type: ignore[method-assign]
        recovered = runtime.poll()
        self.assertFalse(runtime._lost)
        states = [e["state"] for e in recovered if e.get("event") == "mic_state"]
        self.assertIn("reopened", states)
        self.assertEqual(session.armed, armed)
        self.assertGreaterEqual(len(FakeMic.instances), 2)

    def test_mic_loss_mid_capture_fails_then_reopens(self) -> None:
        from listener.runtime import ListenRuntime
        from wasapi.capture import CaptureOpenError

        class FakeMic:
            available = True
            instances: list = []

            def __init__(self, on_packet, on_fault=None):
                self.on_packet = on_packet
                self.on_fault = on_fault
                self.device_id = "mid-" + str(len(FakeMic.instances))
                self.native_rate = SAMPLE_RATE
                self.position_rate = SAMPLE_RATE
                self.buffer_frames = 1600
                self.buffer_hns_requested = 10_000_000
                self.mmcss_task = ""
                self.raw_applied = True
                FakeMic.instances.append(self)

            def open(self) -> None:
                if not FakeMic.available:
                    raise CaptureOpenError("no_mic", "denied")

            def start(self) -> None:
                return None

            def close(self) -> None:
                return None

            def poll_default(self) -> None:
                return None

        session = ListenSession(AmpVad(), ScriptFinal("ok"))
        runtime = ListenRuntime(
            session,
            mic_factory=lambda on_packet, on_fault: FakeMic(on_packet, on_fault),
        )
        runtime._reopen()
        _open(session, 0)
        runtime.offer_fault("mic_lost", "endpoint")
        events = runtime.poll()
        self.assertEqual(
            [e["reason"] for e in events if e.get("event") == "capture_failed"],
            ["mic_lost"],
        )
        self.assertTrue(runtime._lost)
        FakeMic.available = True
        runtime._last_reopen_ns = 0
        runtime._reopen_force = True
        runtime._default_available = lambda: True  # type: ignore[method-assign]
        runtime.poll()
        self.assertFalse(runtime._lost)
        self.assertIsNone(session.cap)

    def test_noise_enforce_drops_cough_peaks(self) -> None:
        from listen_config import NOISE_FILTER_MODE, NOISE_MIN_PEAK_VAD, NOISE_MIN_VAD_SPEECH_S

        self.assertEqual(NOISE_FILTER_MODE, "enforce")
        self.assertEqual(NOISE_MIN_PEAK_VAD, 0.95)
        self.assertIsInstance(NOISE_MIN_VAD_SPEECH_S, float)
        # Three cough profiles from the Phase 7 re-test (peak ≤ 0.900).
        for peak, label in ((0.825, "cough_a"), (0.842, "cough_b"), (0.900, "cough_c")):
            session = ListenSession(PeakVad(peak), ScriptFinal(label))
            _open(session, 0, kind="FollowUp", capture_id=label)
            t = _feed(session, 10, 8000, 0)
            _feed(session, int(FIRST_HOLD_S * SAMPLE_RATE // VAD_WINDOW) + 4, 0, t)
            events = session.poll()
            kinds = [e["event"] for e in events]
            self.assertIn("noise_dropped", kinds, label)
            self.assertNotIn("capture_candidate", kinds, label)
            dropped = [e for e in events if e["event"] == "noise_dropped"][0]
            self.assertEqual(dropped["mode"], "enforce", label)
            self.assertEqual(dropped["noise_rule"], "peak", label)
            self.assertEqual(dropped["capture"], label)
            self.assertIn("dur", dropped)
            self.assertIn("peak", dropped)
            self.assertIn("tokens", dropped)
            self.assertLess(float(dropped["peak"]), NOISE_MIN_PEAK_VAD, label)

    def test_noise_enforce_keeps_yes_no_bebo_peaks(self) -> None:
        # Yes / No / Bebo peaks from the Phase 7 re-test (peak ≥ 0.994).
        for peak, label in ((0.994, "Yes"), (0.996, "No"), (0.999, "Bebo")):
            session = ListenSession(PeakVad(peak), ScriptFinal(label))
            _open(session, 0, kind="FollowUp", capture_id=label)
            t = _feed(session, 10, 8000, 0)
            _feed(session, int(FIRST_HOLD_S * SAMPLE_RATE // VAD_WINDOW) + 4, 0, t)
            events = session.poll()
            kinds = [e["event"] for e in events]
            self.assertNotIn("noise_dropped", kinds, label)
            self.assertIn("capture_candidate", kinds, label)
            candidate = [e for e in events if e["event"] == "capture_candidate"][0]
            self.assertEqual(candidate["would_drop"], 0, label)
            self.assertGreaterEqual(float(candidate["peak_vad"]), 0.95, label)


class WakeModelTests(unittest.TestCase):
    def test_synthetic_wake_fires_and_controls_do_not(self) -> None:
        from listener.kws import KeywordSpotter

        root = models_root()
        try:
            check_manifest(root)
            spotter = KeywordSpotter(root / "kws")
        except ModelManifestError as exc:
            self.fail(str(exc))
        try:
            self.assertTrue(_fires(spotter, FIXTURES / "wake_zira.wav"))
            self.assertTrue(_fires(spotter, FIXTURES / "wake_david.wav"))
            spotter.reset()
            self.assertFalse(_fires(spotter, FIXTURES / "tone.wav"))
            spotter.reset()
            self.assertFalse(_fires(spotter, FIXTURES / "noise.wav"))
            spotter.reset()
            self.assertFalse(_fires(spotter, FIXTURES / "silence.wav"))
        finally:
            spotter.close()


def _fires(spotter, path: Path) -> bool:
    rate, pcm = _read_wav(path)
    if rate != SAMPLE_RATE:
        duration = pcm.size / rate
        pcm = np.interp(
            np.linspace(0, pcm.size - 1, int(duration * SAMPLE_RATE)),
            np.arange(pcm.size),
            pcm.astype(np.float32),
        ).astype(np.int16)
    fired = False
    for start in range(0, pcm.size, 1600):
        if spotter.accept(pcm[start:start + 1600]):
            fired = True
    return fired


def _read_wav(path: Path) -> tuple[int, np.ndarray]:
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        channels = handle.getnchannels()
        pcm = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
    if channels > 1:
        pcm = pcm.reshape(-1, channels)[:, 0]
    return rate, pcm


if __name__ == "__main__":
    unittest.main()
