"""Consolidate must finish when a new turn arrives during the run."""

from __future__ import annotations

import os
import sys
import tempfile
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

import consolidate
import forget
import pending
from provider import ZolaMemoryProvider
from world import after_save, notebook


class _RaceLLM:
    def __init__(self, provider, home, earlier_id):
        self.provider = provider
        self.home = home
        self.earlier_id = earlier_id
        self.calls = 0

    def complete_structured(self, **kwargs):
        self.calls += 1
        pending.write_pending(
            self.provider._conn,
            session_id="s-new",
            turn_index=1,
            user_text="What does my son drive?",
            assistant_text="Which one?",
            user_time="2026-12-24T12:36:41-08:00",
            assistant_time="2026-12-24T12:36:45-08:00",
            disposition="keep",
        )
        notebook.save_entry(
            self.provider._conn,
            self.home,
            "A later note from the new conversation.",
            "ordinary",
            about="brian_or_people",
            session_id="s-new",
            turn_id="t-new",
        )
        parsed = {
            "episodes": [{
                "summary": "He named his son.",
                "significance": "event",
                "entities": [],
                "fact_refs": [],
                "source_turn_range": {
                    "start_pending_id": self.earlier_id,
                    "end_pending_id": self.earlier_id,
                },
                "event_time": None,
                "event_time_basis": "unknown",
                "event_time_evidence": None,
                "open_items": [],
            }]
        }

        class _Result:
            def __init__(self, payload):
                self.parsed = payload
                self.text = ""

        return _Result(parsed)


class ConsolidateRaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7race_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        consolidate.reset_for_tests()
        consolidate.set_background_enabled_for_tests(False)
        after_save.set_model_for_tests(lambda message, previous: {"proposals": []})
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-old", hermes_home=str(self.home), platform="tui")
        self.provider.llm_available = True

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        after_save.reset_for_tests()
        consolidate.reset_for_tests()
        forget.set_client_origin_override_for_tests(None)
        self.provider.shutdown()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def test_a_new_turn_during_consolidate_does_not_discard_the_earlier_turns(self) -> None:
        self.provider.sync_turn(
            "My son's name is Corin.",
            "Got it.",
            session_id="s-old",
        )
        deadline = time.perf_counter() + 4
        while time.perf_counter() < deadline:
            left = self.provider._conn.execute(
                "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
            ).fetchone()[0]
            if left == 0:
                break
            time.sleep(0.05)
        before = self.provider._conn.execute("SELECT id FROM pending_turns").fetchall()
        self.assertEqual(len(before), 1, before)
        earlier_id = before[0][0]
        consolidate.set_llm_for_tests(_RaceLLM(self.provider, self.home, earlier_id))
        ok = consolidate.run_consolidation(self.provider, "initialize")
        pending_rows = self.provider._conn.execute(
            "SELECT user_text FROM pending_turns"
        ).fetchall()
        episodes = self.provider._conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
        self.assertTrue(ok)
        self.assertEqual(episodes, 1)
        self.assertEqual([row[0] for row in pending_rows], ["What does my son drive?"])
        again = self.provider._conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0]
        self.assertEqual(again, 1)
