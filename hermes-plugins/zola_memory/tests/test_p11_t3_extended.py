"""P11-T3 failure-table, background, generation, and tools tests."""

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

import time

import consolidate
import forget
import identity
import log as memlog
import store
from world import assembler, identifier_lookup, interface, memory_tools, sensitivity, stages

PERSON = "Person Gamma"
SUMMARY = "Person Gamma toured Vehicle 2."


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t3x_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        interface.reset_session_tracking_for_tests()
        self.conn = store.open_store(self.home)
        forget._origin_override = True

    def tearDown(self) -> None:
        forget._origin_override = None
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

    def _episode(self, summary: str, entity_id: str) -> None:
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


class BackgroundReadTests(_Case):
    def test_background_judgment_returns_episodes(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)
        before = self.conn.total_changes
        out = interface.read_context(
            self.conn, "background", "judgment", "Person Gamma", session_id="bg1"
        )
        self.assertTrue(out["ok"])
        self.assertIn(SUMMARY, out["text"])
        self.assertEqual(self.conn.total_changes, before)


class PolicyFailureTests(_Case):
    def test_episode_visible_when_policy_fails(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)
        from world import sensitivity

        sensitivity.set_policy_fail_for_tests(True)
        try:
            out = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Person Gamma",
                platform="tui",
                parent_session_id="",
            )
        finally:
            sensitivity.set_policy_fail_for_tests(False)
        self.assertIn(SUMMARY, out["text"])

    def test_unknown_claim_class_withheld_on_policy_failure(self) -> None:
        self.assertFalse(
            sensitivity.policy_allows(
                caller="hermes_turn",
                purpose="conversation",
                sensitivity_class=None,
                policy_ok=False,
            )
        )


class GenerationTests(_Case):
    def test_forget_bumps_generation(self) -> None:
        before = forget.get_consolidation_generation(self.conn)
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
        ok, _counts = forget.forget_cascade(
            self.conn,
            [{"id": episode_id, "kind": "episode"}],
            reason="tool",
            terms_source=PERSON,
        )
        self.assertTrue(ok)
        after = forget.get_consolidation_generation(self.conn)
        self.assertGreater(after, before)


class ChangedSinceTests(_Case):
    def _bump_generation_after_baseline(self, session_key: str) -> None:
        from world import generation as read_gen

        read_gen.record_session_context_generation(self.conn, session_key)
        with store.locked(self.conn):
            forget._bump_consolidation_generation(self.conn)
            self.conn.commit()

    def test_note_on_first_turn_after_generation_bump(self) -> None:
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
        before = forget.get_consolidation_generation(self.conn)
        self._bump_generation_after_baseline("parent-sess")
        self.assertGreater(forget.get_consolidation_generation(self.conn), before)
        self.assertIn(
            "possibly out of date",
            interface.changed_since_note_text(
                self.conn,
                session_id="sess-resume",
                parent_session_id="parent-sess",
            ),
        )
        out = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "hello",
            platform="tui",
            session_id="sess-resume",
            parent_session_id="parent-sess",
        )
        self.assertIn("possibly out of date", out["text"])

    def test_same_session_id_note_once_per_generation_gap(self) -> None:
        from world import generation as read_gen

        sid = "same-sess-01"
        self._bump_generation_after_baseline(sid)
        first = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "Ingrid",
            platform="tui",
            session_id=sid,
        )
        self.assertIn("possibly out of date", first["text"])
        read_gen.record_session_context_generation(self.conn, sid)
        second = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "Ingrid again",
            platform="tui",
            session_id=sid,
        )
        self.assertNotIn("possibly out of date", second["text"])

    def test_forget_mid_conversation_note_on_next_turn_only(self) -> None:
        from world import generation as read_gen

        sid = "mid-conv-sess"
        read_gen.record_session_context_generation(self.conn, sid)
        before = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "turn one",
            platform="tui",
            session_id=sid,
        )
        self.assertNotIn("possibly out of date", before["text"])
        read_gen.record_session_context_generation(self.conn, sid)
        with store.locked(self.conn):
            forget._bump_consolidation_generation(self.conn)
            self.conn.commit()
        after_forget = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "turn two",
            platform="tui",
            session_id=sid,
        )
        self.assertIn("possibly out of date", after_forget["text"])
        read_gen.record_session_context_generation(self.conn, sid)
        third = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "turn three",
            platform="tui",
            session_id=sid,
        )
        self.assertNotIn("possibly out of date", third["text"])

    def test_no_generation_change_no_note(self) -> None:
        from world import generation as read_gen

        sid = "stable-sess"
        read_gen.record_session_context_generation(self.conn, sid)
        out = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "hello",
            platform="tui",
            session_id=sid,
        )
        self.assertNotIn("possibly out of date", out["text"])

    def test_note_after_simulated_process_restart(self) -> None:
        from world import generation as read_gen

        sid = "restart-sess"
        self._bump_generation_after_baseline(sid)
        first = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "after restart",
            platform="tui",
            session_id=sid,
        )
        self.assertIn("possibly out of date", first["text"])
        interface.reset_session_tracking_for_tests()
        second = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "still before turn end",
            platform="tui",
            session_id=sid,
        )
        self.assertIn("possibly out of date", second["text"])
        read_gen.record_session_context_generation(self.conn, sid)
        third = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "after baseline catch-up",
            platform="tui",
            session_id=sid,
        )
        self.assertNotIn("possibly out of date", third["text"])


class WhichXTests(_Case):
    def test_no_which_x_in_production(self) -> None:
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO identity_mention_candidates (id, mention_id, entity_id, reason, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            ("c1", "m1", "ent-x", "test", now),
        )
        self.conn.commit()
        self.assertFalse(stages.allows_feature(assembler.WHICH_X_STAGE))
        result = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="hello",
            budget_chars=8000,
        )
        self.assertNotIn("unresolved name mentions", result.text)


class ReadContextTimingTests(_Case):
    def test_read_context_p95_on_small_scratch(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)
        samples: list[float] = []
        for _ in range(40):
            t0 = time.perf_counter()
            interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Person Gamma",
                platform="tui",
            )
            samples.append(time.perf_counter() - t0)
        samples.sort()
        p95 = samples[max(0, int(len(samples) * 0.95) - 1)]
        print(f"TIMING read_context p50={samples[len(samples)//2]:.6f}s p95={p95:.6f}s")
        self.assertLessEqual(p95, 0.1)


class ToolsTests(unittest.TestCase):
    def test_memory_cmds_toolset_isolated(self) -> None:
        self.assertEqual(memory_tools.TOOLSET, "zola_memory_cmds")
        names = {s["name"] for s in memory_tools.schemas()}
        self.assertTrue(names.issubset({"zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"}))


class WhoIsTests(_Case):
    def test_who_is_read_only(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        identity.add_identifier(self.conn, entity, "phone", "hash-read-only", "test")
        before = self.conn.total_changes
        out = identifier_lookup.who_is(
            self.conn, "hermes_turn", "hash-read-only", "phone"
        )
        self.assertEqual(out.get("entity_id"), entity)
        self.assertEqual(self.conn.total_changes, before)