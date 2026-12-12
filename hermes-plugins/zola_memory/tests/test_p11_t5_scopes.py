"""P11-T5 scopes, archive, tombstones, notice, and recovery through the handler."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

import forget
import log as memlog
import store
from world import assembler
from world import claim_writer
from world import memory_tools

STAMP = "2026-10-04T12:00:00Z"


def _claim(conn, claim_id, subject, predicate, *, obj="", source_ref="turn/fixture", sensitivity="ordinary", value="v"):
    conn.execute(
        "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
        "VALUES (?, 'test', ?, NULL, NULL, 'write', ?)",
        (f"b-{claim_id}", STAMP, json.dumps([claim_id])),
    )
    if obj:
        object_kind, object_id, value_text = "entity", obj, None
    else:
        object_kind, object_id, value_text = "text", None, value
    conn.execute(
        "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
        "object_entity_id, object_mention_id, value_text, value_number, value_date, "
        "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
        "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
        "valid_to_basis, record_state, sensitivity, writer, batch_id, "
        "direct_knowledge, independence_evidence) VALUES ("
        "?, 'entity', ?, ?, ?, ?, NULL, ?, NULL, NULL, 'attribute', 'principal', "
        "'conversation', ?, ?, ?, NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', "
        "'active', ?, 'test', ?, 0, NULL)",
        (
            claim_id,
            subject,
            predicate,
            object_kind,
            object_id,
            value_text,
            source_ref,
            source_ref,
            STAMP,
            sensitivity,
            f"b-{claim_id}",
        ),
    )


class ScopeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="p11t5_scope_"))
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        now = STAMP
        for entity_id, name, kind in (
            ("micah", "Micah", "person"),
            ("tacoma", "Tacoma", "vehicle"),
            ("scout", "Scout", "vehicle"),
            ("nolan", "Nolan", "person"),
        ):
            self.conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                (entity_id, name, kind, now),
            )
        _claim(self.conn, "owns-tacoma", "micah", "owns", obj="tacoma", value="tacoma")
        _claim(self.conn, "owns-scout", "micah", "owns", obj="scout", value="scout")
        _claim(self.conn, "support-both", "tacoma", "running_state", value="shared")
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, support_role, batch_id, created_at) "
            "VALUES ('s1', 'support-both', 'owns-tacoma', 'supports', 'evidence', 'b-support-both', ?)",
            (now,),
        )
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, support_role, batch_id, created_at) "
            "VALUES ('s2', 'support-both', 'owns-scout', 'supports', 'evidence', 'b-support-both', ?)",
            (now,),
        )
        _claim(self.conn, "broken-shop", "tacoma", "running_state", source_ref="shop-mail", value="broken")
        _claim(self.conn, "broken-text", "tacoma", "running_state", source_ref="micah-text", value="broken-text")
        _claim(self.conn, "nolan-job", "nolan", "works_for", value="harbour")
        _claim(self.conn, "micah-health", "micah", "cares_for", sensitivity="sensitive", value="health")
        _claim(self.conn, "micah-personal", "micah", "knows", sensitivity="personal", value="a plan")
        _claim(
            self.conn,
            "service",
            "micah",
            "provides_service_to",
            sensitivity="sensitive",
            value="clinic",
        )
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep-micah', 'Micah fixed the Tacoma.', "
            "'noted', ?, 'stated', '', '[]', 's', 1, 1, ?)",
            (now, now),
        )
        self.conn.execute(
            "INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep-micah', 'micah')"
        )
        self.conn.commit()
        workspace = Path(__file__).resolve().parents[2] / "zola_workspace"
        if str(workspace) not in sys.path:
            sys.path.insert(0, str(workspace))
        import proactive_store
        proactive_store.connect(self.home / "proactive" / "proactive.db").close()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        forget._RENDER_HOOKS.clear()
        try:
            self.conn.close()
        except Exception:
            pass
        import gc
        gc.collect()
        shutil.rmtree(self.home, ignore_errors=True)

    def _handle(self, **payload):
        raw = memory_tools.handle("zola_forget_scope", payload)
        return json.loads(raw)

    def _alive(self, claim_id) -> bool:
        return (
            self.conn.execute("SELECT id FROM claims WHERE id = ?", (claim_id,)).fetchone()
            is not None
        )

    def test_proposition_leaves_the_other_ownership_and_shared_support(self) -> None:
        result = self._handle(scope_kind="proposition", claim_id="owns-tacoma")
        self.assertTrue(result["ok"], result)
        self.assertFalse(self._alive("owns-tacoma"))
        self.assertTrue(self._alive("owns-scout"))
        self.assertTrue(self._alive("support-both"))
        self.assertTrue(self._alive("nolan-job"))

    def test_source_removes_only_that_items_claims(self) -> None:
        before = self.conn.execute(
            "SELECT source_party_id, source_ref, channel FROM claims WHERE id = 'broken-shop'"
        ).fetchone()
        result = self._handle(scope_kind="source", item_id="micah-text")
        self.assertTrue(result["ok"], result)
        self.assertFalse(self._alive("broken-text"))
        self.assertTrue(self._alive("broken-shop"))
        after = self.conn.execute(
            "SELECT source_party_id, source_ref, channel FROM claims WHERE id = 'broken-shop'"
        ).fetchone()
        self.assertEqual(tuple(before), tuple(after))

    def test_archive_hides_and_deletes_nothing(self) -> None:
        claims_before = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        result = self._handle(scope_kind="archive", entity_id="micah")
        self.assertEqual(result["reason"], "archived")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], claims_before)
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = 'micah'").fetchone())
        recalled = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="Micah",
            budget_chars=8000,
        )
        self.assertNotIn("health", recalled.text.casefold())
        import retrieve
        block = retrieve.retrieve_episodes(self.conn, "Micah", platform="tui", parent_session_id="")
        self.assertNotIn("Tacoma", block)

    def test_class_health_leaves_a_sensitive_service_claim(self) -> None:
        result = self._handle(scope_kind="class", subject_id="micah", sensitivity_class="health")
        self.assertTrue(result["ok"], result)
        self.assertFalse(self._alive("micah-health"))
        self.assertTrue(self._alive("service"))
        self.assertTrue(self._alive("micah-personal"))

    def test_topic_is_the_vehicle(self) -> None:
        result = self._handle(
            scope_kind="topic", subject_id="tacoma", predicate_group="vehicle_condition"
        )
        self.assertFalse(self._alive("broken-shop"))
        self.assertTrue(self._alive("owns-tacoma"))

    def test_erase_waits_and_anchors_are_refused(self) -> None:
        waiting = self._handle(scope_kind="erase", entity_id="micah", confirmed=False)
        self.assertEqual(waiting["reason"], "needs_confirmation")
        self.assertTrue(self._alive("owns-tacoma"))
        confirmed = self._handle(scope_kind="erase", entity_id="micah", confirmed=True)
        self.assertEqual(confirmed["reason"], "erased")
        self.assertIsNone(self.conn.execute("SELECT id FROM entities WHERE id = 'micah'").fetchone())
        refused = self._handle(scope_kind="archive", entity_id="self")
        self.assertEqual(refused["reason"], "refused_anchor")

    def test_lift_brings_the_archive_back(self) -> None:
        self._handle(scope_kind="archive", entity_id="scout")
        lifted = self._handle(scope_kind="lift", entity_id="scout")
        self.assertEqual(lifted["reason"], "lifted")
        row = self.conn.execute(
            "SELECT lifted_at FROM suppression WHERE entity_id = 'scout'"
        ).fetchone()
        self.assertIsNotNone(row["lifted_at"])

    def test_ambiguous_and_missing_remove_nothing(self) -> None:
        before = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        self.assertEqual(self._handle(scope_kind="ambiguous")["reason"], "ask")
        self.assertEqual(self._handle(scope_kind="not_in_store")["reason"], "not_in_store")
        self.assertEqual(self._handle(scope_kind="ask_subject")["reason"], "ask")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], before)

    def test_suppression_refuses_a_new_claim_and_logs_once(self) -> None:
        self._handle(scope_kind="suppress", entity_id="micah", predicate_group="ownership")
        from world import claim_engine
        from world import stages
        with stages.use_harness(("owns",)):
            refused = claim_engine.write_batch(
            self.conn,
            "test",
            [
                {
                    "subject_id": "micah",
                    "predicate": "owns",
                    "claim_kind": "attribute",
                    "object_kind": "entity",
                    "object_entity_id": "scout",
                    "value_text": "again",
                    "source_party_id": "principal",
                    "channel": "conversation",
                    "source_ref": "turn-new",
                    "lineage_root": "turn-new",
                    "sensitivity": "ordinary",
                    "observed_at": STAMP,
                }
            ],
            prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertFalse(refused["ok"])
        self.assertEqual(refused["reason"], "suppressed")
        text = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
        self.assertEqual(text.count("suppression_refused"), 1)

    def test_undo_after_forget_writes_nothing(self) -> None:
        from world import claim_engine
        self._handle(scope_kind="proposition", claim_id="nolan-job")
        refused = claim_engine.undo_batch(
            self.conn,
            "b-nolan-job",
            "test",
            source_party_id="principal",
            channel="conversation",
            source_ref="turn/undo",
            prepared_generation=forget.get_consolidation_generation(self.conn),
        )
        self.assertEqual(refused["reason"], "batch_touched_by_forget")

    def test_render_unregistered_logs_once(self) -> None:
        self._handle(scope_kind="archive", entity_id="nolan")
        text = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
        self.assertEqual(text.count("render_unregistered"), 1)

    def test_recovery_interruption_leaves_steps_pending(self) -> None:
        with mock.patch.object(forget, "_write_source_tombstone", side_effect=RuntimeError("injected")):
            result = self._handle(scope_kind="source", item_id="shop-mail")
        self.assertEqual(result["state"], "steps_pending")
        self.assertTrue(self._alive("broken-shop"))
        row = self.conn.execute(
            "SELECT id, state, step FROM forget_recovery WHERE scope_kind = 'source'"
        ).fetchone()
        self.assertEqual(row["state"], "steps_pending")
        self.assertEqual(row["step"], "tombstone")
        finished = forget.resume_recovery(self.conn)
        self.assertGreaterEqual(finished, 1)
        self.assertFalse(self._alive("broken-shop"))

    def test_notice_and_past_chat_disclosure(self) -> None:
        result = self._handle(scope_kind="archive", entity_id="nolan")
        forget.note_forget("s-notice", forget.same_turn_notice("Nolan", result["disclosure"]))
        same = forget.transform_tool_result_hook(tool_name="memory", result="Entry removed.", session_id="s-notice")
        self.assertIn("Don't use it again", same)
        self.assertIn("still in this conversation", same)
        again = forget.transform_tool_result_hook(tool_name="memory", result="Entry removed.", session_id="s-notice")
        self.assertIsNone(again)
        forget.note_forget("s-notice", forget.same_turn_notice("Nolan", result["disclosure"]))
        later = forget.standing_notice("s-notice")
        self.assertNotIn(result["disclosure"], later)
        self.assertIn("Earlier in this conversation", later)
        self.assertNotIn("Nolan", later)
        searched = forget.transform_tool_result_hook(tool_name="session_search", result="old line")
        self.assertIn("not old transcripts", searched)

    def test_why_it_matters_goes_with_the_claim(self) -> None:
        _claim(self.conn, "why-note", "micah", "cares_for", value="it matters")
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, support_role, batch_id, created_at) "
            "VALUES ('why-link', 'why-note', 'owns-tacoma', 'derived_from', NULL, 'b-why-note', ?)",
            (STAMP,),
        )
        self.conn.commit()
        result = self._handle(scope_kind="proposition", claim_id="owns-tacoma")
        self.assertTrue(result["ok"], result)
        self.assertFalse(self._alive("why-note"))
        self.assertTrue(self._alive("owns-scout"))

    def test_wording_rows(self) -> None:
        """Rows 1–25 at the handler, labels fixed by Claude's C12."""
        def fresh():
            self.tearDown()
            self.setUp()

        def reason(**payload):
            return self._handle(**payload)["reason"]

        # 1. One broken-car chain. The other vehicle's ownership stays.
        self.assertEqual(reason(scope_kind="proposition", claim_id="broken-shop"), "forgotten")
        self.assertFalse(self._alive("broken-shop"))
        self.assertTrue(self._alive("owns-scout"))
        fresh()
        # 2 and 20. Tacoma ownership only. Scout ownership and the shared support stay.
        self.assertEqual(reason(scope_kind="proposition", claim_id="owns-tacoma"), "forgotten")
        self.assertFalse(self._alive("owns-tacoma"))
        self.assertTrue(self._alive("owns-scout"))
        self.assertTrue(self._alive("support-both"))
        self.assertTrue(self._alive("nolan-job"))
        fresh()
        # 3. Micah's text. The shop claim stays, and its source fields are not rewritten.
        self.assertEqual(reason(scope_kind="source", item_id="micah-text"), "forgotten")
        self.assertFalse(self._alive("broken-text"))
        self.assertTrue(self._alive("broken-shop"))
        fresh()
        # 12. The shop email. Micah's text stays.
        self.assertEqual(reason(scope_kind="source", item_id="shop-mail"), "forgotten")
        self.assertFalse(self._alive("broken-shop"))
        self.assertTrue(self._alive("broken-text"))
        fresh()
        # 4, 5, 11, 25. Archive. Nothing deleted.
        before = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        self.assertEqual(reason(scope_kind="archive", entity_id="micah"), "archived")
        self.assertEqual(reason(scope_kind="archive", entity_id="scout"), "archived")
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('quill', 'Quill', 'person', ?)",
            (STAMP,),
        )
        self.conn.commit()
        self.assertEqual(reason(scope_kind="archive", entity_id="quill"), "archived")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], before)
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = 'micah'").fetchone())
        fresh()
        # 6. Micah's car trouble. The vehicles he owns are derived here.
        self.assertEqual(
            reason(scope_kind="topic", subject_id="micah", predicate_group="vehicle_condition"),
            "forgotten",
        )
        self.assertFalse(self._alive("broken-shop"))
        self.assertTrue(self._alive("owns-tacoma"))
        fresh()
        # 7 and 21. Health is sensitive cares_for only. A personal claim and a sensitive service claim stay.
        self.assertEqual(
            reason(scope_kind="class", subject_id="micah", sensitivity_class="health"),
            "forgotten",
        )
        self.assertFalse(self._alive("micah-health"))
        self.assertTrue(self._alive("service"))
        self.assertTrue(self._alive("micah-personal"))
        self.assertEqual(
            reason(scope_kind="suppress", entity_id="micah", sensitivity_class="health"),
            "suppressed",
        )
        fresh()
        # 8. The named chain, plus a suppression row. Other groups stay.
        self.assertEqual(reason(scope_kind="proposition", claim_id="owns-tacoma"), "forgotten")
        self.assertEqual(
            reason(scope_kind="suppress", entity_id="micah", predicate_group="ownership"),
            "suppressed",
        )
        self.assertTrue(self._alive("nolan-job"))
        fresh()
        # 9, 10, 14, 16, 18. Nothing removed.
        before = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        self.assertEqual(reason(scope_kind="ambiguous"), "ask")
        self.assertEqual(reason(scope_kind="not_in_store"), "not_in_store")
        self.assertEqual(reason(scope_kind="ask_subject"), "ask")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], before)
        fresh()
        # 13. Both ownerships. The unrelated job stays.
        self.assertEqual(
            reason(scope_kind="proposition", claim_ids=["owns-tacoma", "owns-scout"]),
            "forgotten",
        )
        self.assertFalse(self._alive("owns-tacoma"))
        self.assertFalse(self._alive("owns-scout"))
        self.assertTrue(self._alive("nolan-job"))
        fresh()
        # 15. Job predicates for that person.
        self.assertEqual(
            reason(scope_kind="topic", subject_id="nolan", predicate_group="job"),
            "forgotten",
        )
        self.assertFalse(self._alive("nolan-job"))
        self.assertTrue(self._alive("owns-tacoma"))
        fresh()
        # 17. SELF is refused.
        self.assertEqual(reason(scope_kind="archive", entity_id="self"), "refused_anchor")
        fresh()
        # 19. Undo after a forget writes nothing.
        from world import claim_engine
        self._handle(scope_kind="proposition", claim_id="nolan-job")
        refused = claim_engine.undo_batch(
            self.conn,
            "b-nolan-job",
            "test",
            source_party_id="principal",
            channel="conversation",
            source_ref="turn/undo",
            prepared_generation=forget.get_consolidation_generation(self.conn),
        )
        self.assertEqual(refused["reason"], "batch_touched_by_forget")
        fresh()
        # 22. The forgotten source stays gone. A different message is not that item.
        self._handle(scope_kind="source", item_id="micah-text")
        self.assertFalse(self._alive("broken-text"))
        self.assertTrue(self._alive("broken-shop"))
        fresh()
        # 23. Erase waits, then deletes.
        self.assertEqual(reason(scope_kind="erase", entity_id="micah", confirmed=False), "needs_confirmation")
        self.assertTrue(self._alive("owns-tacoma"))
        self.assertEqual(reason(scope_kind="erase", entity_id="micah", confirmed=True), "erased")
        self.assertIsNone(self.conn.execute("SELECT id FROM entities WHERE id = 'micah'").fetchone())
        fresh()
        # 24. Lift brings the archive back.
        self._handle(scope_kind="archive", entity_id="scout")
        self.assertEqual(reason(scope_kind="lift", entity_id="scout"), "lifted")

    def test_audit_tombstone_has_no_names(self) -> None:
        self._handle(scope_kind="proposition", claim_id="nolan-job")
        blob = b"".join(
            row["counts_json"].encode("utf-8")
            for row in self.conn.execute("SELECT counts_json, scope_kind FROM audit_tombstones")
        )
        self.assertNotIn(b"Micah", blob)
        self.assertNotIn(b"Nolan", blob)
        self.assertNotIn(b"harbour", blob)


class TombstoneAndAgeTests(unittest.TestCase):
    def test_gmail_tombstone_is_a_plain_hash_and_blocks_insert(self) -> None:
        import proactive_store
        folder = Path(tempfile.mkdtemp(prefix="p11t5_tomb_"))
        try:
            conn = proactive_store.connect(folder / "proactive.db")
            message_id = "gmail-msg-QUILL-8841"
            key = "gmail:" + message_id
            proactive_store._write_tombstone_locked(conn, key, "2026-10-04T12:00:00Z")
            conn.commit()
            raw = (folder / "proactive.db").read_bytes()
            self.assertNotIn(message_id.encode("utf-8"), raw)
            self.assertNotIn(key.encode("utf-8"), raw)
            again = proactive_store.insert_item(
                conn, source="gmail", message_id=message_id, subject="hello", body="hello"
            )
            self.assertEqual(again.get("result"), "suppressed")
            self.assertFalse(again.get("created"))
            conn.close()
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def test_bad_source_date_fails_closed(self) -> None:
        folder = Path(tempfile.mkdtemp(prefix="p11t5_age_"))
        os.environ["HERMES_HOME"] = str(folder)
        memlog.reset_log_handler_for_tests()
        conn = store.open_store(folder)
        try:
            from world import stages
            person = "ent-age"
            conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
                (person, "Harlow", STAMP),
            )
            conn.commit()
            with stages.use_harness(("running_state",)):
                refused = claim_writer.propose(
                    conn,
                    session_id="sess",
                    turn_id="t1",
                    user_message="The starter is gone.",
                    claims=[
                        {
                            "subject_id": person,
                            "predicate": "running_state",
                            "claim_kind": "condition",
                            "value_text": "starter is gone",
                        }
                    ],
                    sources=[
                        {
                            "text": "The starter is gone.",
                            "channel": "email",
                            "item_id": "m",
                            "party_id": person,
                            "internalDate": "not-a-date",
                        }
                    ],
                    coverage="present",
                    prepared_generation=forget.get_consolidation_generation(conn),
                )
            self.assertEqual(refused["reason"], "source_date_unusable")
            text = (folder / "logs" / "zola_memory.log").read_text(encoding="utf-8")
            self.assertEqual(text.count("source_date_unusable"), 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        finally:
            conn.close()
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
