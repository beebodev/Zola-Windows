"""P11-T5 forget: save-turn link, pending word match, episodes by link only."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

import consolidate
import fact_index
import forget
import log as memlog
import registry
import store
from provider import ZolaMemoryProvider
from world import assembler

FACT = "Rowena Pellbright plays the cello."
REPEAT = "Yes. Rowena Pellbright plays the cello every Sunday."
STAMP = "2026-10-04T12:00:00Z"


class _Boom:
    def complete_structured(self, **_kwargs):
        raise AssertionError("consolidation ran on turns that should already be gone")


def _fresh_provider(home: Path) -> ZolaMemoryProvider:
    memories = home / "memories"
    memories.mkdir()
    (memories / "USER.md").write_text("", encoding="utf-8")
    (memories / "MEMORY.md").write_text("", encoding="utf-8")
    provider = ZolaMemoryProvider()
    provider.initialize(
        "s-forget", hermes_home=str(home), platform="tui", parent_session_id=""
    )
    return provider


class Schema7Tests(unittest.TestCase):
    def test_from_empty_has_the_save_turn_columns(self) -> None:
        folder = Path(tempfile.mkdtemp())
        try:
            conn = store.open_store(folder)
            self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "10")
            cols = {row[1] for row in conn.execute("PRAGMA table_info(facts)")}
            self.assertIn("save_session_id", cols)
            self.assertIn("save_turn_index", cols)
            conn.close()
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_from_schema_6(self) -> None:
        folder = Path(tempfile.mkdtemp())
        try:
            conn = store.open_store(folder)
            conn.execute("ALTER TABLE facts DROP COLUMN save_session_id")
            conn.execute("ALTER TABLE facts DROP COLUMN save_turn_index")
            store.meta_set(conn, store.META_SCHEMA_VERSION, "6")
            conn.commit()
            store.migrate(conn)
            self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "10")
            cols = {row[1] for row in conn.execute("PRAGMA table_info(facts)")}
            self.assertIn("save_session_id", cols)
            self.assertIn("save_turn_index", cols)
            conn.close()
        finally:
            shutil.rmtree(folder, ignore_errors=True)

class SaveTurnForgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="p11t5_forget_"))
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        registry.clear_for_tests()
        forget.set_erase_failure_hook(None)
        consolidate.reset_for_tests()
        consolidate.set_background_enabled_for_tests(False)
        forget.set_client_origin_override_for_tests(True)
        self.provider = _fresh_provider(self.home)

    def tearDown(self) -> None:
        try:
            self.provider.shutdown()
        except Exception:
            pass
        forget.set_client_origin_override_for_tests(None)
        consolidate.set_llm_for_tests(None)
        shutil.rmtree(self.home, ignore_errors=True)

    def test_a_repeat_then_forget_then_consolidate_leaves_nothing_to_recall(self) -> None:
        self.provider.on_turn_start(1, f"Remember that {FACT}")
        (self.home / "memories" / "MEMORY.md").write_text(FACT + "\n", encoding="utf-8")
        self.provider.on_memory_write("add", "memory", FACT)
        row = self.provider._conn.execute(
            "SELECT save_session_id, save_turn_index, text FROM facts"
        ).fetchone()
        self.assertEqual(row["save_session_id"], "s-forget")
        self.assertEqual(row["save_turn_index"], 1)
        self.provider.sync_turn(f"Remember that {FACT}", "I'll remember that.")
        pending_index = self.provider._conn.execute(
            "SELECT turn_index FROM pending_turns"
        ).fetchone()[0]
        self.assertEqual(pending_index, row["save_turn_index"])
        self.provider.on_turn_start(2, REPEAT)
        self.provider.sync_turn(REPEAT, "Noted.")
        pending = self.provider._conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0]
        self.assertEqual(pending, 2)
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self.provider._current_user_message = "Forget that."
        self.provider.on_memory_write("remove", "memory", "", metadata={"old_text": FACT})
        self.assertEqual(
            self.provider._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 0
        )
        self.assertEqual(
            self.provider._conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0], 0
        )
        consolidate.set_llm_for_tests(_Boom())
        self.provider.llm_available = True
        self.provider.on_session_end([])
        consolidate.run_consolidation(self.provider, "session_end")
        self.assertEqual(
            self.provider._conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0], 0
        )
        recalled = assembler.assemble(
            self.provider._conn,
            caller="hermes_turn",
            purpose="conversation",
            query="Does Rowena play an instrument?",
            budget_chars=8000,
            platform="tui",
        )
        self.assertNotIn("cello", recalled.text.casefold())
        self.assertNotIn("Rowena", recalled.text)

    def test_b_reproduction_keeps_unrelated_episodes_and_both_entities(self) -> None:
        conn = self.provider._conn
        conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES "
            "('f1', 'memory', ?, '', 'active', ?, ?, ?, NULL, 'file_check')",
            (FACT, STAMP, STAMP, STAMP),
        )
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('ent-only', 'Rowena Pellbright', 'person', ?)",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('ent-claim', 'Harlow Quill', 'person', ?)",
            (STAMP,),
        )
        for eid, summary in (
            ("ep-fence", "Rowena Pellbright repaired the garden fence."),
            ("ep-job", "The harbour office hired Rowena Pellbright."),
            ("ep-kettle", "The kettle boiled at breakfast."),
        ):
            conn.execute(
                "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
                "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
                "source_turn_end, recorded_at) VALUES (?, ?, 'synthetic', ?, 'stated', '', '[]', 's-other', 1, 1, ?)",
                (eid, summary, STAMP, STAMP),
            )
        conn.execute("INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep-fence', 'ent-only')")
        conn.execute("INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep-job', 'ent-only')")
        conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
            "VALUES ('b1', 'test', ?, NULL, NULL, 'write', '[]')",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "'c-claim', 'entity', 'ent-claim', 'why_it_matters', 'text', NULL, NULL, 'note', NULL, NULL, "
            "'attribute', 'principal', 'conversation', 'ref-1', 'unknown', ?, "
            "NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', 'active', 'ordinary', "
            "'test', 'b1', 0, NULL)",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, assistant_text, "
            "user_time, assistant_time, consolidation_generation, forget_hold, created_at) "
            "VALUES ('pend-1', 's-forget', 4, ?, 'ok', ?, ?, 0, 0, ?)",
            ("Rowena Pellbright repaired the garden fence.", STAMP, STAMP, STAMP),
        )
        conn.commit()
        (self.home / "memories" / "MEMORY.md").write_text(FACT + "\n", encoding="utf-8")
        fact_index.run_file_check(conn, self.home, force=True)
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self.provider._current_user_message = "Forget that."
        self.provider.on_memory_write("remove", "memory", "", metadata={"old_text": FACT})
        ids = [row[0] for row in conn.execute("SELECT id FROM episodes ORDER BY 1")]
        self.assertEqual(ids, ["ep-fence", "ep-job", "ep-kettle"])
        entities = [row[0] for row in conn.execute("SELECT id FROM entities ORDER BY 1")]
        self.assertIn("ent-only", entities)
        self.assertIn("ent-claim", entities)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0], 0)

    def test_c_pre_t5_fact_without_a_link_does_not_word_match_episodes(self) -> None:
        conn = self.provider._conn
        conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source, save_session_id, save_turn_index) "
            "VALUES ('f-old', 'memory', ?, '', 'active', ?, ?, ?, NULL, 'notify', NULL, NULL)",
            (FACT, STAMP, STAMP, STAMP),
        )
        conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep-old', ?, 'noted', ?, 'stated', '', '[]', "
            "'s-old', 1, 1, ?)",
            (FACT, STAMP, STAMP),
        )
        conn.commit()
        ok = forget.erase_fact(conn, "f-old", reason="remove")
        self.assertTrue(ok)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 0)
        left = conn.execute("SELECT id FROM episodes").fetchone()
        self.assertEqual(left["id"], "ep-old")

    def test_linked_episode_is_deleted_whole(self) -> None:
        conn = self.provider._conn
        self.provider.on_turn_start(1, FACT)
        self.provider.on_memory_write("add", "memory", FACT)
        conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep-saved', ?, 'noted', ?, 'stated', '', '[]', "
            "'s-forget', 1, 1, ?)",
            ("She mentioned the cello.", STAMP, STAMP),
        )
        conn.commit()
        fact_id = conn.execute("SELECT id FROM facts").fetchone()[0]
        ok = forget.erase_fact(conn, fact_id, reason="remove")
        self.assertTrue(ok)
        self.assertIsNone(conn.execute("SELECT id FROM episodes").fetchone())

    def test_unlinked_episode_is_disclosed_and_the_fact_is_forgotten(self) -> None:
        conn = self.provider._conn
        self.provider.on_turn_start(3, FACT)
        conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source, save_session_id, save_turn_index) "
            "VALUES ('f-gap', 'memory', ?, '', 'active', ?, ?, ?, NULL, 'notify', 's-forget', 3)",
            (FACT, STAMP, STAMP, STAMP),
        )
        conn.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES ('f-gap', ?)",
            (FACT,),
        )
        conn.execute(
            "INSERT INTO fact_history (id, fact_id, text, superseded_at) VALUES ('h-gap', 'f-gap', ?, ?)",
            (FACT, STAMP),
        )
        conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep-linked', 'A linked note.', 'noted', ?, "
            "'stated', '', '[]', 's-forget', 9, 9, ?)",
            (STAMP, STAMP),
        )
        conn.execute(
            "INSERT INTO episode_fact_refs (episode_id, fact_id) VALUES ('ep-linked', 'f-gap')"
        )
        conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep-gap', ?, 'noted', ?, 'stated', '', '[]', "
            "'s-forget', NULL, NULL, ?)",
            (FACT, STAMP, STAMP),
        )
        conn.commit()
        self.provider._current_user_message = "Forget that."
        self.provider.on_memory_write("remove", "memory", "", metadata={"old_text": FACT})
        self.assertIsNone(conn.execute("SELECT id FROM facts WHERE id = 'f-gap'").fetchone())
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM fact_history WHERE fact_id = 'f-gap'").fetchone()[0],
            0,
        )
        self.assertIsNone(conn.execute("SELECT id FROM episodes WHERE id = 'ep-linked'").fetchone())
        self.assertEqual(
            conn.execute("SELECT id FROM episodes WHERE id = 'ep-gap'").fetchone()["id"],
            "ep-gap",
        )
        result = self.provider._last_forget_result
        self.assertTrue(result["ok"])
        self.assertEqual(result["state"], "complete")
        self.assertIn("older conversation summary may still mention it", result["disclosure"])
        self.assertNotIn("cello", result["disclosure"].casefold())
        log_path = memlog.log_path_for_tests()
        text = log_path.read_text(encoding="utf-8") if log_path and log_path.exists() else ""
        self.assertEqual(text.count("fact_episode_unlinked"), 1)


if __name__ == "__main__":
    unittest.main()
