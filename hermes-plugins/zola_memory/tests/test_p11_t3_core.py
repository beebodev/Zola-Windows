"""P11-T3 interface, assembler, adapter, and retrieval tests."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import uuid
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
import log as memlog
import retrieve
import store
from agent.memory_manager import build_memory_context_block
from provider import ZolaMemoryProvider
from world import callers, interface, sensitivity
from world import hermes_adapter as adapter_mod

INGRID_FULL = "Ingrid Vasquez-Holt"
INGRID_OTHER = "Ingrid Solano"
SUMMARY = "Ingrid Vasquez-Holt bought Vehicle 1."


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t3_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        interface.reset_session_tracking_for_tests()
        self.conn = store.open_store(self.home)
        forget._origin_override = True

    def tearDown(self) -> None:
        forget._origin_override = None
        adapter_mod.set_adapter_stall_for_tests(0.0)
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

    def _episode(self, summary: str, entity_id: str) -> str:
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, summary, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity_id),
        )
        self.conn.commit()
        return episode_id


class CallerTests(_Case):
    def test_background_conversation_pair_refused(self) -> None:
        out = interface.read_context(
            self.conn, "background", "conversation", "hello", session_id="s1"
        )
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "pair_not_allowed")


class PrefetchFenceTests(_Case):
    def test_prefetch_returns_empty(self) -> None:
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        self.assertEqual(provider.prefetch("anything", session_id="s"), "")

    def test_assembled_not_wrapped_in_authoritative_fence(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, INGRID_FULL, "person", None)
        self._episode(SUMMARY, entity)
        out = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "What is Ingrid Vasquez-Holt up to?",
            platform="tui",
            parent_session_id="",
        )
        self.assertTrue(out["ok"])
        self.assertIn(SUMMARY, out["text"])
        fenced = build_memory_context_block(out["text"])
        self.assertNotIn("<memory-context>", out["text"])


class PartialNameTests(_Case):
    def test_first_name_hits_when_one_entity(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, INGRID_FULL, "person", None)
        self._episode(SUMMARY, entity)
        text, probable = retrieve.retrieve_episodes_for_assembler(
            self.conn,
            "What's Ingrid up to?",
            platform="tui",
            parent_session_id="",
        )
        self.assertIn(SUMMARY, text)
        self.assertTrue(probable)

    def test_two_first_name_entities_do_not_trigger(self) -> None:
        e1 = consolidate._upsert_entity(self.conn, None, INGRID_FULL, "person", None)
        e2 = consolidate._upsert_entity(self.conn, None, INGRID_OTHER, "person", None)
        self._episode("Summary one", e1)
        self._episode("Summary two", e2)
        _, probable = retrieve.retrieve_episodes_for_assembler(
            self.conn,
            "What's Ingrid up to?",
            platform="tui",
            parent_session_id="",
        )
        self.assertEqual(probable, set())

    def test_name_only_in_episode_text_does_not_trigger(self) -> None:
        other = consolidate._upsert_entity(self.conn, None, "Person Beta", "person", None)
        self._episode("Ingrid Solano waved from the pier.", other)
        _, probable = retrieve.retrieve_episodes_for_assembler(
            self.conn,
            "What's Ingrid up to?",
            platform="tui",
            parent_session_id="",
        )
        self.assertEqual(probable, set())


class SensitivityTests(_Case):
    def test_episodes_stay_visible_when_policy_ok(self) -> None:
        self.assertTrue(
            sensitivity.policy_allows(
                caller="hermes_turn",
                purpose="conversation",
                sensitivity_class="ordinary",
                policy_ok=True,
            )
        )
        self.assertFalse(
            sensitivity.policy_allows(
                caller="background",
                purpose="judgment",
                sensitivity_class="sensitive",
                policy_ok=True,
            )
        )
        self.assertTrue(
            sensitivity.policy_allows(
                caller="background",
                purpose="judgment",
                sensitivity_class="ordinary",
                policy_ok=True,
            )
        )


class AdapterDeadlineTests(_Case):
    def test_adapter_returns_before_deadline_when_stalled(self) -> None:
        adapter_mod.set_adapter_stall_for_tests(adapter_mod.ADAPTER_DEADLINE_S + 2.0)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        import registry

        registry.put("s-deadline", provider)
        result = adapter_mod.pre_llm_call_hook(
            session_id="s-deadline",
            user_message="hello",
            platform="tui",
            parent_session_id="",
        )
        self.assertIsNone(result)