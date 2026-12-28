"""Provider shutdown stops and joins the background workers that use its store."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import consolidate
import forget
import log as memlog
import pending
import provider as provider_mod
import store
from provider import ZolaMemoryProvider
from world import after_save, fingerprints, hermes_adapter, shadow

_SESSION = "s-close"
_TEXT = "The kiln must be shut before five."


def _is_open(conn) -> bool:
    try:
        conn.total_changes
        return True
    except sqlite3.ProgrammingError:
        return False


class _Hold:
    """Parks one worker until released, and remembers that worker."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.thread = None
        self.conn = None

    def park(self, conn=None) -> None:
        if self.entered.is_set():
            return
        self.thread = threading.current_thread()
        self.conn = conn
        self.entered.set()
        self.release.wait(10)


class ShutdownWorkerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7close_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        consolidate.reset_for_tests()
        shadow.reset_for_tests()
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_hold_for_tests(False)
        self.hold = _Hold()
        self.provider = self._open(_SESSION)

    def tearDown(self) -> None:
        self.hold.release.set()
        if self.hold.thread is not None:
            self.hold.thread.join(5)
        after_save.set_model_for_tests(None)
        self.provider.shutdown()
        after_save.reset_for_tests()
        shadow.reset_for_tests()
        consolidate.reset_for_tests()
        fingerprints.set_capture_cap_for_tests(8)
        fingerprints.set_capture_hold_for_tests(False)
        with fingerprints._QUEUE_LOCK:
            for table in (fingerprints._QUEUES, fingerprints._DEFERRED, fingerprints._CAPPED, fingerprints._WORKERS):
                table.pop(_SESSION, None)
        fingerprints.set_capture_home(None)
        forget.set_client_origin_override_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _open(self, session_id: str) -> ZolaMemoryProvider:
        provider = ZolaMemoryProvider()
        provider.initialize(session_id, hermes_home=str(self.home), platform="tui")
        return provider

    def _shutdown_then_release(self) -> None:
        """Release the parked worker only once shutdown is under way."""
        self.assertTrue(self.hold.entered.wait(5), "the worker never started")
        provider = self.provider
        seen = {}

        def release() -> None:
            deadline = time.perf_counter() + 5
            while not provider._shutting_down and time.perf_counter() < deadline:
                time.sleep(0.005)
            time.sleep(0.1)
            seen["store_open"] = provider._conn is not None
            self.hold.release.set()

        releaser = threading.Thread(target=release, daemon=True)
        releaser.start()
        provider.shutdown()
        alive = self.hold.thread.is_alive()
        held = self.hold.conn is not None and _is_open(self.hold.conn)
        releaser.join(5)
        self.assertFalse(alive, "a background worker outlived shutdown")
        self.assertFalse(held, "a background worker still held the store")
        self.assertTrue(seen.get("store_open"), "the store closed before the worker left")
        self.assertIsNone(provider._conn)

    def _park_capture(self):
        real = fingerprints.capture

        def parked(conn, *args, **kwargs):
            self.hold.park(conn)
            return real(conn, *args, **kwargs)

        return mock.patch.object(fingerprints, "capture", parked)

    def test_shutdown_joins_the_capture_worker(self) -> None:
        with self._park_capture():
            fingerprints.capture_shown(_SESSION, "email", "m-1", _TEXT)
            self._shutdown_then_release()

    def test_shutdown_joins_the_held_item_drain(self) -> None:
        fingerprints.set_capture_cap_for_tests(0)
        with self._park_capture():
            fingerprints.capture_shown(_SESSION, "email", "m-held", _TEXT)
            self._shutdown_then_release()

    def test_shutdown_joins_the_after_save_worker(self) -> None:
        def model(message, previous):
            self.hold.park()
            return {"proposals": []}

        after_save.set_model_for_tests(model)
        self.provider.on_turn_start(1, "My sister moves to Reno in May.", turn_id="t-1")
        self.provider.sync_turn("My sister moves to Reno in May.", "All right.", session_id=_SESSION)
        self._shutdown_then_release()

    def test_shutdown_joins_the_shadow_worker(self) -> None:
        shadow.set_pause_for_tests(self.hold.park)
        shadow.observe("allow", session_id=_SESSION, turn_id="t-1")
        self._shutdown_then_release()

    def test_shutdown_joins_the_maintain_worker(self) -> None:
        real = fingerprints.sweep_expired

        def parked(conn, now):
            self.hold.park(conn)
            return real(conn, now)

        with mock.patch.object(fingerprints, "sweep_expired", parked):
            worker = threading.Thread(
                target=fingerprints.maintain_off_turn, name="zola_fingerprint_maintain", daemon=True
            )
            worker.start()
            self._shutdown_then_release()

    def test_shutdown_joins_the_consolidate_worker(self) -> None:
        hold = self.hold

        class _LLM:
            def complete_structured(self, **kwargs):
                hold.park()
                return {"episodes": []}

        self.provider.llm_available = True
        consolidate.set_llm_for_tests(_LLM())
        with store.locked(self.provider._conn):
            pending.write_pending(
                self.provider._conn,
                session_id=_SESSION,
                turn_index=1,
                user_text="Let's go with Alpine Quill.",
                assistant_text="Got it.",
                user_time="2026-10-03T15:00:00-07:00",
                assistant_time="2026-10-03T15:00:01-07:00",
                disposition="keep",
            )
        consolidate.set_background_enabled_for_tests(True)
        consolidate.request_consolidate(self.provider, "test")
        self._shutdown_then_release()

    def test_shutdown_stops_the_quiet_timer(self) -> None:
        consolidate.set_background_enabled_for_tests(True)
        before = set(threading.enumerate())
        consolidate.start_quiet_timer(self.provider)
        timers = [
            thread for thread in threading.enumerate()
            if thread.name == "zola-consolidate-timer" and thread not in before
        ]
        self.assertEqual(len(timers), 1)
        self.provider.shutdown()
        self.assertFalse(timers[0].is_alive(), "the quiet timer outlived shutdown")

    def test_shutdown_joins_a_late_adapter_worker(self) -> None:
        def parked(provider, kwargs):
            self.hold.park()
            return ""

        with mock.patch.object(hermes_adapter, "_work", parked), \
                mock.patch.object(hermes_adapter, "ADAPTER_DEADLINE_S", 0.05):
            hermes_adapter.pre_llm_call_hook(session_id=_SESSION, user_message="hello", platform="tui")
            self._shutdown_then_release()

    def test_a_stuck_worker_cannot_hang_shutdown(self) -> None:
        with self._park_capture(), mock.patch.object(provider_mod, "SHUTDOWN_JOIN_S", 0.2):
            fingerprints.capture_shown(_SESSION, "email", "m-stuck", _TEXT)
            self.assertTrue(self.hold.entered.wait(5))
            began = time.perf_counter()
            self.provider.shutdown()
            elapsed = time.perf_counter() - began
            self.assertGreaterEqual(elapsed, 0.15, "shutdown did not wait for the worker")
            self.assertLess(elapsed, 2.0)
            self.assertIsNone(self.provider._conn)
            self.hold.release.set()
            self.hold.thread.join(5)

    def test_capture_stays_stopped_until_the_next_provider(self) -> None:
        self.provider.shutdown()
        fingerprints.capture_shown(_SESSION, "email", "m-late", _TEXT)
        with fingerprints._QUEUE_LOCK:
            self.assertIsNone(fingerprints._WORKERS.get(_SESSION))
            self.assertFalse(fingerprints._QUEUES.get(_SESSION))
        self.provider = self._open(_SESSION)
        with self._park_capture():
            fingerprints.capture_shown(_SESSION, "email", "m-next", _TEXT)
            self.assertTrue(self.hold.entered.wait(5))
            self.hold.release.set()
            self.hold.thread.join(5)

    def test_the_last_provider_joins_a_worker_left_by_an_earlier_one(self) -> None:
        def model(message, previous):
            self.hold.park()
            return {"proposals": []}

        after_save.set_model_for_tests(model)
        earlier = self.provider
        earlier.on_turn_start(1, "My sister moves to Reno in May.", turn_id="t-1")
        earlier.sync_turn("My sister moves to Reno in May.", "All right.", session_id=_SESSION)
        self.assertTrue(self.hold.entered.wait(5))
        self.provider = self._open("s-close-2")
        earlier.shutdown()
        self._shutdown_then_release()


if __name__ == "__main__":
    unittest.main()
