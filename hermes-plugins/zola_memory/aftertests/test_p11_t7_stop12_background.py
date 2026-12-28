"""Stop 12 sentences through the after-reply save path."""

from __future__ import annotations

import os
import sys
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
import time_context
from agent.memory_manager import MemoryManager
from provider import ZolaMemoryProvider
from tests.test_p11_t7_stop12 import _STORED, Stop12Tests as _Stop12Tests
from world import after_save


class Stop12BackgroundTests(_Stop12Tests):
    def setUp(self) -> None:
        super().setUp()
        forget.set_client_origin_override_for_tests(True)
        self._managers = []

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        for manager in self._managers:
            manager.shutdown_all()
        after_save.reset_for_tests()
        forget.set_client_origin_override_for_tests(None)
        super().tearDown()

    def _save(self, said: str, message: str, session_id: str) -> dict:
        def call(user_message, previous):
            return {
                "proposals": [
                    {
                        "said": said,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }
                ]
            }

        after_save.set_model_for_tests(call)
        provider = ZolaMemoryProvider()
        manager = MemoryManager()
        manager.add_provider(provider)
        manager.initialize_all(session_id, hermes_home=str(self.home), platform="tui")
        self._managers.append(manager)
        self._turns += 1
        turn_id = "turn-%s-%s" % (session_id, self._turns)
        manager.on_turn_start(self._turns, message, turn_id=turn_id)
        time_context.handle_post_llm_call(
            session_id=session_id,
            turn_id=turn_id,
            user_message=message,
        )
        self.conn.commit()
        before = {
            row[0]
            for row in self.conn.execute("SELECT pending_id FROM after_saves")
        }
        manager.sync_all(message, "All right.", session_id=session_id)
        manager.flush_pending(5)
        self.conn.commit()
        queued = [
            row[0]
            for row in self.conn.execute("SELECT pending_id FROM after_saves")
            if row[0] not in before
        ]
        for pending_id in queued:
            self.assertTrue(after_save.finished_event(pending_id).wait(5))
        manager.shutdown_all()
        self._managers.remove(manager)
        self.conn.commit()
        row = self._row(_STORED.get(said, said))
        if row is None:
            return {"state": "refused", "reason": "not_kept"}
        return {"state": "complete", "reason": "saved"}


del _Stop12Tests


if __name__ == "__main__":
    unittest.main()
