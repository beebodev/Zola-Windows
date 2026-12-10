"""P11-T3 B2: adapter recall vs workspace origin ticket (no _origin_override)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import consolidate
import forget
import log as memlog
import origin
import store
import turn_context
from provider import ZolaMemoryProvider
import registry
from world import hermes_adapter as adapter_mod

QUERY = "What is Person Origin doing?"
SUMMARY = "Person Origin toured Harbor 1."
PERSON = "Person Origin"


class OriginAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4origin_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        forget._origin_override = None
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        self.conn = store.open_store(self.home)
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, SUMMARY, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity),
        )
        self.conn.commit()

    def tearDown(self) -> None:
        forget._origin_override = None
        forget.set_client_origin_override_for_tests(None)
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _hook_kwargs(self) -> dict:
        return {
            "session_id": "s-origin",
            "turn_id": "turn-origin",
            "task_id": "task-origin",
            "platform": "tui",
            "parent_session_id": "",
            "user_message": QUERY,
        }

    def test_adapter_returns_episodes_with_real_ticket(self) -> None:
        origin.grant_turn_for_tests("turn-origin", QUERY)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("s-origin", provider)
        turn_context.pre_llm_call_hook(**self._hook_kwargs())
        result = adapter_mod.pre_llm_call_hook(**self._hook_kwargs())
        self.assertIsNotNone(result)
        self.assertIn(SUMMARY, str(result.get("context") or ""))

    def test_adapter_empty_without_ticket(self) -> None:
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("s-origin", provider)
        result = adapter_mod.pre_llm_call_hook(**self._hook_kwargs())
        self.assertTrue(result is None or not str(result.get("context") or "").strip())