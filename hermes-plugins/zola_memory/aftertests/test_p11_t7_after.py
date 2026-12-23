"""After the reply, one background job may keep what he said."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import forget
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save


class AfterSaveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7after_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-after", hermes_home=str(self.home), platform="tui")
        self.started = threading.Event()
        self.release = threading.Event()

    def tearDown(self) -> None:
        self.release.set()
        after_save.set_model_for_tests(None)
        self.provider.shutdown()
        after_save.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _model(self, proposals):
        def call(message, previous):
            self.started.set()
            self.release.wait(5)
            return {"proposals": proposals}

        after_save.set_model_for_tests(call)

    def _turn(self, message: str, reply: str = "All right.") -> None:
        self.provider.on_turn_start(1, message, turn_id="t-after")
        self.provider.sync_turn(message, reply, session_id="s-after")

    def _texts(self):
        conn = store.open_store(self.home)
        try:
            return [
                row[0]
                for row in conn.execute(
                    "SELECT text FROM notebook_entries WHERE record_state = 'active' ORDER BY indexed_at"
                )
            ]
        finally:
            conn.close()

    def test_sync_turn_returns_before_the_model_finishes(self) -> None:
        line = "I told Nadine I'd call her back this weekend."
        self._model([{"said": line, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}])
        began = time.perf_counter()
        self._turn(line)
        self.assertLess(time.perf_counter() - began, 1.0)
        self.assertTrue(self.started.wait(2))
        self.assertEqual(self._texts(), [])
        self.release.set()
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline and self._texts() != [line]:
            time.sleep(0.05)
        self.assertEqual(self._texts(), [line])

    def test_words_he_did_not_say_are_not_kept(self) -> None:
        self.release.set()
        self._model([
            {
                "said": "Nadine wants a call.",
                "about": "brian_or_people",
                "sensitivity": "ordinary",
                "topic": "Nadine",
            }
        ])
        self._turn("I told Nadine I'd call her back this weekend.")
        self.assertTrue(self.started.wait(2))
        time.sleep(0.3)
        self.assertEqual(self._texts(), [])
