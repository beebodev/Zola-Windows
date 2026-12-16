"""Phase 4 proofs. Each one enters through the production function it names."""

from __future__ import annotations

import importlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import forget
import log as memlog
import registry
import store
import store_registry
from provider import ZolaMemoryProvider
from world import assembler, fingerprints, hermes_adapter, interface

STAMP = "2026-10-04T12:00:00Z"
PLUGINS = Path(__file__).resolve().parents[2]
WORKSPACE = PLUGINS / "zola_workspace"


def _serve_forget():
    """The module name a live serve process actually loads."""
    import importlib.machinery
    import types

    digest = "abcdef0123456789"
    base = f"_hermes_user_memory.zola_memory__source_{digest}"
    root = Path(__file__).resolve().parents[1]
    if "_hermes_user_memory" not in sys.modules:
        parent = types.ModuleType("_hermes_user_memory")
        parent.__path__ = []
        parent.__package__ = "_hermes_user_memory"
        spec = importlib.machinery.ModuleSpec("_hermes_user_memory", None, is_package=True)
        spec.submodule_search_locations = []
        parent.__spec__ = spec
        sys.modules["_hermes_user_memory"] = parent
    if base not in sys.modules:
        pkg = types.ModuleType(base)
        pkg.__path__ = [str(root)]
        pkg.__package__ = base
        spec = importlib.machinery.ModuleSpec(base, None, is_package=True)
        spec.submodule_search_locations = [str(root)]
        pkg.__spec__ = spec
        sys.modules[base] = pkg
    return importlib.import_module(base + ".forget")


def _claim(conn, claim_id, subject, predicate, source_ref, sensitivity="ordinary"):
    conn.execute(
        "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
        "VALUES (?, 'test', ?, NULL, NULL, 'write', ?)",
        (f"b-{claim_id}", STAMP, json.dumps([claim_id])),
    )
    conn.execute(
        "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
        "object_entity_id, object_mention_id, value_text, value_number, value_date, "
        "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
        "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
        "valid_to_basis, record_state, sensitivity, writer, batch_id, "
        "direct_knowledge, independence_evidence) VALUES ("
        "?, 'entity', ?, ?, 'text', NULL, NULL, 'noted', NULL, NULL, 'attribute', ?, "
        "'email', ?, ?, ?, NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', "
        "'active', ?, 'test', ?, 0, NULL)",
        (
            claim_id,
            subject,
            predicate,
            subject,
            source_ref,
            source_ref,
            STAMP,
            sensitivity,
            f"b-{claim_id}",
        ),
    )


class _Home(unittest.TestCase):
    def setUp(self) -> None:
        self.home = Path(tempfile.mkdtemp(prefix="p11t5_p4_"))
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        if str(PLUGINS) not in sys.path:
            sys.path.insert(0, str(PLUGINS))
        if str(WORKSPACE) not in sys.path:
            sys.path.insert(0, str(WORKSPACE))
        import proactive_store

        self.proactive = proactive_store
        self.pconn = proactive_store.connect(self.home / "proactive" / "proactive.db")
        self.conn = store.open_store(self.home)
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('micah', 'Micah', 'person', ?)",
            (STAMP,),
        )
        self.conn.commit()

    def tearDown(self) -> None:
        forget._RENDER_HOOKS.clear()
        try:
            self.conn.close()
        except Exception:
            pass
        try:
            self.pconn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        shutil.rmtree(self.home, ignore_errors=True)


class SourceIntakeTests(_Home):
    def test_gmail_and_phone_through_serve_name_intake(self) -> None:
        served = _serve_forget()
        self.assertTrue(served.__name__.startswith("_hermes_user_memory.zola_memory__source_"))
        message_id = "gmail-msg-QUILL-8841"
        inserted = self.proactive.insert_item(
            self.pconn,
            source="gmail",
            message_id=message_id,
            subject="the crate",
            body="the crate arrived",
        )
        self.assertTrue(inserted.get("created"), inserted)
        self.pconn.execute(
            "UPDATE items SET delivery = 'claimed' WHERE id = ?",
            (inserted["id"],),
        )
        self.pconn.commit()
        _claim(self.conn, "c-mail", "micah", "running_state", message_id)
        self.conn.commit()
        result = served.apply_scope(
            self.conn,
            {"scope_kind": "source", "item_id": message_id, "source_key": "gmail:" + message_id},
        )
        self.assertEqual(result["reason"], "forgotten", result)
        row = self.pconn.execute("SELECT body, content_state FROM items WHERE id = ?", (inserted["id"],)).fetchone()
        self.assertIsNone(row["body"])
        self.assertEqual(row["content_state"], "forgotten")
        tomb = self.pconn.execute("SELECT identity_key_hash FROM phone_tombstones").fetchall()
        self.assertTrue(tomb)
        self.assertTrue(all(message_id not in row[0] for row in tomb))
        recovery = self.conn.execute(
            "SELECT source_key_hash, item_hash, payload_json FROM forget_recovery"
        ).fetchall()
        for row in recovery:
            self.assertNotIn(message_id, "".join(str(part or "") for part in row))
        again = self.proactive.insert_item(
            self.pconn, source="gmail", message_id=message_id, subject="again", body="again"
        )
        self.assertEqual(again.get("result"), "suppressed")
        self.assertIsNone(
            self.conn.execute("SELECT id FROM claims WHERE id = 'c-mail'").fetchone()
        )

        phone = self.proactive.ingest_phone_item(
            self.pconn,
            kind="sms",
            device_id="device-1",
            provider_id="prov-quill",
            revision=1,
            completeness="complete",
            received_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
            sender_raw="5551234567",
            body="the latch sticks",
            now=datetime(2026, 10, 4, tzinfo=timezone.utc),
        )
        self.assertEqual(phone.get("result"), "stored", phone)
        identity = self.pconn.execute(
            "SELECT idempotency_key FROM items WHERE id = ?",
            (phone["id"],),
        ).fetchone()[0]
        _claim(self.conn, "c-phone", "micah", "running_state", identity)
        self.conn.commit()
        forgotten = served.apply_scope(
            self.conn,
            {"scope_kind": "source", "item_id": identity, "source_key": identity},
        )
        self.assertEqual(forgotten["reason"], "forgotten", forgotten)
        resent = self.proactive.ingest_phone_item(
            self.pconn,
            kind="sms",
            device_id="device-1",
            provider_id="prov-quill",
            revision=2,
            completeness="complete",
            received_at=datetime(2026, 10, 2, tzinfo=timezone.utc),
            sender_raw="5551234567",
            body="the latch sticks",
            now=datetime(2026, 10, 5, tzinfo=timezone.utc),
        )
        self.assertEqual(resent.get("result"), "suppressed")
        later = datetime.now(timezone.utc) + timedelta(days=40)
        self.proactive.purge_retention(self.pconn, now=later)
        restored = self.proactive.ingest_phone_item(
            self.pconn,
            kind="sms",
            device_id="device-1",
            provider_id="prov-quill",
            revision=3,
            completeness="complete",
            received_at=datetime(2026, 10, 3, tzinfo=timezone.utc),
            sender_raw="5551234567",
            body="the latch sticks",
            now=later,
        )
        self.assertNotEqual(restored.get("result"), "suppressed", restored)


class RecoveryGapTests(_Home):
    def _source(self, served, item_id: str):
        _claim(self.conn, "c-" + item_id, "micah", "running_state", item_id)
        self.conn.commit()
        self.proactive.insert_item(
            self.pconn, source="gmail", message_id=item_id, subject="s", body="body"
        )
        return served.apply_scope(
            self.conn,
            {"scope_kind": "source", "item_id": item_id, "source_key": "gmail:" + item_id},
        )

    def test_each_gap_retries_at_the_next_call_and_at_plugin_load(self) -> None:
        served = _serve_forget()
        gaps = (
            "_write_source_tombstone",
            "_delete_source_memory",
            "_purge_source_item",
            "invoke_render_hooks",
        )
        for index, name in enumerate(gaps):
            item_id = f"gap-{index}"
            with mock.patch.object(served, name, side_effect=RuntimeError("injected")):
                first = self._source(served, item_id)
            self.assertEqual(first["state"], "steps_pending", first)
            if name == "_write_source_tombstone":
                accepted = self.proactive.insert_item(
                    self.pconn, source="gmail", message_id=item_id + "-b", subject="s", body="b"
                )
                self.assertTrue(accepted.get("created"), accepted)
            else:
                refused = self.proactive.insert_item(
                    self.pconn, source="gmail", message_id=item_id, subject="s", body="b"
                )
                self.assertEqual(refused.get("result"), "suppressed")
            finished = served.resume_recovery(self.conn)
            self.assertGreaterEqual(finished, 1)
            self.assertIsNone(
                self.conn.execute("SELECT id FROM claims WHERE source_ref = ?", (item_id,)).fetchone()
            )

        item_id = "gap-load"
        with mock.patch.object(served, "_write_source_tombstone", side_effect=RuntimeError("injected")):
            held = self._source(served, item_id)
        self.assertEqual(held["state"], "steps_pending")
        plugin = importlib.import_module("zola_memory")
        plugin._reconcile_before_sessions()
        self.conn.close()
        self.conn = store.open_store(self.home)
        self.assertIsNone(
            self.conn.execute("SELECT id FROM claims WHERE source_ref = ?", (item_id,)).fetchone()
        )


class AuditAndQueueTests(_Home):
    def test_audit_rows_older_than_a_year_are_purged(self) -> None:
        old = (datetime(2026, 10, 4, tzinfo=timezone.utc) - timedelta(days=400)).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        self.conn.execute(
            "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
            "VALUES ('old', 'source', 1, '{}', ?)",
            (old,),
        )
        self.conn.execute(
            "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
            "VALUES ('new', 'source', 1, '{}', ?)",
            (STAMP,),
        )
        self.conn.commit()
        clock = datetime(2026, 10, 4, tzinfo=timezone.utc)
        removed = forget.purge_audit_tombstones(self.conn, now=clock)
        self.assertGreaterEqual(removed, 1)
        self.assertIsNone(self.conn.execute("SELECT id FROM audit_tombstones WHERE id = 'old'").fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT id FROM audit_tombstones WHERE id = 'new'").fetchone())

    def test_stale_consolidation_writes_nothing_then_retries(self) -> None:
        import consolidate

        pending_id = "pend-1"
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, assistant_text, "
            "user_time, assistant_time, consolidation_generation, forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, 's', 1, 'the crate', 'noted', ?, ?, 0, 0, ?, 'fp')",
            (pending_id, STAMP, STAMP, STAMP),
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM pending_turns").fetchone()
        token = forget.begin_consolidation(self.conn)
        forget._bump_consolidation_generation(self.conn)
        self.conn.commit()
        payload = {
            "episodes": [
                {
                    "summary": "A crate arrived.",
                    "significance": "event",
                    "entities": [],
                    "fact_refs": [],
                    "source_turn_range": {
                        "start_pending_id": pending_id,
                        "end_pending_id": pending_id,
                    },
                    "event_time": None,
                    "event_time_basis": "unknown",
                    "event_time_evidence": None,
                    "open_items": [],
                }
            ]
        }
        ok, episodes = consolidate.validate_episodes(payload, [row], self.conn)
        self.assertTrue(ok, episodes)

        class _Conn:
            def __init__(self, conn):
                self._conn = conn
                self._shutting_down = False

        self.assertFalse(consolidate._commit(_Conn(self.conn), token, [row], episodes, [pending_id]))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0], 1)
        fresh = forget.begin_consolidation(self.conn)
        self.assertTrue(consolidate._commit(_Conn(self.conn), fresh, [row], episodes, [pending_id]))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0], 0)

    def test_capture_drops_only_a_touching_forget_and_marks_unknown(self) -> None:
        now = datetime(2026, 10, 4, tzinfo=timezone.utc)
        self.assertEqual(
            fingerprints.capture(self.conn, "s", "email", "item-b", "h", "hello there friend", now, generation=0),
            "present",
        )
        forget._recovery(
            self.conn,
            "source",
            "steps_pending",
            "done",
            item_hash=forget._plain_hash("item-a"),
            source_hash=forget._plain_hash("gmail:item-a"),
        )
        forget._bump_consolidation_generation(self.conn)
        self.conn.commit()
        dropped = fingerprints.capture(
            self.conn, "s", "email", "item-a", "h", "hello there friend", now, generation=0
        )
        self.assertEqual(dropped, "unknown")
        state = self.conn.execute(
            "SELECT state FROM fingerprint_seen WHERE item_id = 'item-a'"
        ).fetchone()[0]
        self.assertEqual(state, "unknown")
        self.assertEqual(
            fingerprints.coverage(self.conn, "s", tainted=False, now=now),
            "unknown",
        )

    def test_missing_message_date_is_not_replaced_by_ingest_time(self) -> None:
        from world import claim_writer, stages

        person = "micah"
        with stages.use_harness(("running_state",)):
            refused = claim_writer.propose(
                self.conn,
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
                        "observed_at": STAMP,
                    }
                ],
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertEqual(refused["reason"], "source_date_unusable")
        with stages.use_harness(("running_state",)):
            phone = claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t2",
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
                        "channel": "text",
                        "item_id": "p",
                        "party_id": person,
                        "seen_at": STAMP,
                    }
                ],
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertEqual(phone["reason"], "source_date_unusable")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)


class NoticeAndReadTests(_Home):
    def _provider(self) -> ZolaMemoryProvider:
        memories = self.home / "memories"
        memories.mkdir(exist_ok=True)
        (memories / "USER.md").write_text("", encoding="utf-8")
        (memories / "MEMORY.md").write_text("Quill keeps the spare key.\n", encoding="utf-8")
        provider = ZolaMemoryProvider()
        forget.set_client_origin_override_for_tests(True)
        provider.initialize("s-note", hermes_home=str(self.home), platform="tui", parent_session_id="")
        self.conn.close()
        self.conn = provider._conn
        return provider

    def test_each_entry_names_it_once_then_the_adapter_stands(self) -> None:
        provider = self._provider()
        try:
            provider.on_turn_start(1, "Remember that Quill keeps the spare key.")
            provider.on_memory_write("add", "memory", "Quill keeps the spare key.")
            provider.on_memory_write("remove", "memory", "", metadata={"old_text": "Quill keeps the spare key."})
            same = forget.transform_tool_result_hook(
                tool_name="memory", result="Entry removed.", session_id="s-note"
            )
            self.assertIn("Quill keeps the spare key.", same)
            self.assertIn("Don't use it again", same)
            self.assertIsNone(
                forget.transform_tool_result_hook(
                    tool_name="memory", result="Entry removed.", session_id="s-note"
                )
            )
            later = hermes_adapter.pre_llm_call_hook(session_id="s-note", user_message="next")
            self.assertIn("Earlier in this conversation", later["context"])
            self.assertNotIn("spare key", later["context"])
            (self.home / "memories" / "MEMORY.md").write_text(
                "Quill keeps the spare key.\n", encoding="utf-8"
            )
            provider._current_user_message = "Forget that."
            provider.on_memory_write(
                "replace",
                "memory",
                "The spare key is gone.",
                metadata={"old_text": "Quill keeps the spare key."},
            )
            replaced = forget.transform_tool_result_hook(
                tool_name="memory", result="Entry replaced.", session_id="s-note"
            )
            self.assertIn("Don't use it again", replaced)
            self.conn.execute(
                "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
                "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
                "source_turn_end, recorded_at) VALUES ('ep-note', 'Quill fixed the latch.', "
                "'noted', ?, 'stated', '', '[]', 's-note', 1, 1, ?)",
                (STAMP, STAMP),
            )
            self.conn.commit()
            provider._current_user_message = "Forget the latch."
            listed = json.loads(
                forget.handle_forget_memory(
                    provider, {"description": "the latch", "confirm": False}
                )
            )
            ids = [
                cand["id"]
                for group in listed.get("groups") or []
                for cand in group.get("candidates") or []
            ]
            self.assertTrue(ids, listed)
            provider._current_user_message = "Forget the latch."
            erased = json.loads(
                forget.handle_forget_memory(
                    provider,
                    {"description": "the latch", "confirm": True, "target_ids": ids},
                )
            )
            self.assertTrue(erased.get("ok"), erased)
            named = forget.transform_tool_result_hook(
                tool_name="forget_memory", result="Erased.", session_id="s-note"
            )
            self.assertIn("the latch", named)
            self.assertIn("Don't use it again", named)
        finally:
            provider.shutdown()
            forget.set_client_origin_override_for_tests(None)

    def test_write_forget_and_forget_memory_consume_one_sentence(self) -> None:
        from tools.approval_context import reset_current_observability_context, set_current_observability_context
        from world import claim_writer

        claim_writer.set_connection_for_tests(self.conn)
        tokens = set_current_observability_context(turn_id="turn-note")
        self.proactive  # workspace is imported
        import turn_context as workspace_turns

        workspace_turns.record_pre_llm_call(
            turn_id="turn-note",
            session_id="s-write",
            platform="tui",
            user_message="Set Micah aside.",
        )
        try:
            raw = __import__("world.writes", fromlist=["write_forget"]).write_forget(
                scope_kind="archive", entity_id="micah", spoken="Micah"
            )
            result = json.loads(raw)
            self.assertEqual(result["reason"], "archived")
            same = forget.transform_tool_result_hook(
                tool_name="memory", result="done", session_id="s-write"
            )
            self.assertIn("Micah", same)
            self.assertIn("Don't use it again", same)
            standing = forget.standing_notice("s-write")
            self.assertIn("Earlier in this conversation", standing)
            self.assertNotIn("Micah", standing)
        finally:
            reset_current_observability_context(tokens)
            claim_writer.set_connection_for_tests(None)
            workspace_turns.clear_all_for_tests()

    def test_changed_since_follows_a_real_forget(self) -> None:
        from world import generation as read_gen

        read_gen.record_session_context_generation(self.conn, "s-read")
        before = interface.read_context(
            self.conn, "hermes_turn", "conversation", "hello", platform="tui", session_id="s-read"
        )
        self.assertNotIn("possibly out of date", before["text"])
        forget.apply_scope(self.conn, {"scope_kind": "archive", "entity_id": "micah"})
        after = interface.read_context(
            self.conn, "hermes_turn", "conversation", "hello", platform="tui", session_id="s-read"
        )
        self.assertIn("possibly out of date", after["text"])


class EraseAndHealthTests(_Home):
    def test_erase_unlinks_the_episode_and_sweeps_the_marker(self) -> None:
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at) VALUES ('ep', 'Micah stopped by.', 'noted', ?, "
            "'stated', '', '[]', 's', 1, 1, ?)",
            (STAMP, STAMP),
        )
        self.conn.execute("INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep', 'micah')")
        _claim(self.conn, "c1", "micah", "knows", "src-micah")
        self.conn.execute(
            "INSERT INTO fingerprint_seen (session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at) "
            "VALUES ('s', 'src-micah', 'email', 'h', '', 'present', ?, ?)",
            (STAMP, "2026-12-01T00:00:00Z"),
        )
        self.conn.commit()
        result = forget.apply_scope(self.conn, {"scope_kind": "erase", "entity_id": "micah", "confirmed": True})
        self.assertEqual(result["reason"], "erased", result)
        self.assertIsNotNone(self.conn.execute("SELECT id FROM episodes WHERE id = 'ep'").fetchone())
        self.assertIsNone(
            self.conn.execute("SELECT entity_id FROM episode_entities WHERE entity_id = 'micah'").fetchone()
        )
        self.assertIsNone(
            self.conn.execute("SELECT item_id FROM fingerprint_seen WHERE item_id = 'src-micah'").fetchone()
        )
        for name, in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ):
            if name.endswith(("_data", "_idx", "_content", "_docsize", "_config")):
                continue
            cols = [row[1] for row in self.conn.execute(f"PRAGMA table_info({name})")]
            for col in cols:
                found = self.conn.execute(
                    f"SELECT 1 FROM {name} WHERE CAST({col} AS TEXT) = 'micah' LIMIT 1"
                ).fetchone()
                self.assertIsNone(found, f"{name}.{col}")

    def test_every_schema_7_table_is_registered(self) -> None:
        registered = {obj["name"] for obj in store_registry.OBJECTS}
        for name, in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ):
            if name.endswith(("_data", "_idx", "_content", "_docsize", "_config")):
                continue
            self.assertIn(name, registered, name)
        self.assertEqual(store.meta_get(self.conn, store.META_SCHEMA_VERSION), "8")

    def test_archive_hides_the_object_and_lift_leaves_health(self) -> None:
        forget.apply_scope(self.conn, {"scope_kind": "archive", "entity_id": "micah"})
        self.assertTrue(
            forget.claim_withheld(
                self.conn, "nolan", "parent_of", "personal", object_entity_id="micah"
            )
        )
        forget.apply_scope(
            self.conn,
            {"scope_kind": "suppress", "entity_id": "micah", "sensitivity_class": "health"},
        )
        forget.apply_scope(self.conn, {"scope_kind": "lift", "entity_id": "micah"})
        self.assertFalse(
            forget.claim_withheld(self.conn, "micah", "knows", "personal")
        )
        self.assertTrue(
            forget.claim_withheld(self.conn, "micah", "cares_for", "sensitive")
        )
        disclosure = forget.apply_scope(self.conn, {"scope_kind": "archive", "entity_id": "scout"})
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('scout', 'Scout', 'person', ?)",
            (STAMP,),
        )
        self.conn.commit()
        disclosure = forget.apply_scope(self.conn, {"scope_kind": "archive", "entity_id": "scout"})
        self.assertIn("Notebook lines", disclosure["disclosure"])


class ReplayTests(_Home):
    def test_r1_r2_and_r3_are_measured_apart(self) -> None:
        from agent.turn_context import substitute_api_content

        text = "Quill keeps the spare key."
        self.conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, updated_at, "
            "superseded_at, source) VALUES ('f1', 'memory', ?, NULL, 'active', ?, ?, NULL, NULL, 'notify')",
            (text, STAMP, STAMP),
        )
        self.conn.execute("INSERT INTO facts_fts (fact_id, text) VALUES ('f1', ?)", (text,))
        self.conn.commit()
        self.assertTrue(forget.erase_fact(self.conn, "f1", reason=forget.ERASE_REASON_REMOVE))
        fresh = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="spare key",
            budget_chars=4000,
            platform="tui",
        )
        self.assertNotIn("spare key", fresh.text)
        stored = [
            {
                "role": "user",
                "content": "What did I say about the key?",
                "api_content": "Remembered: " + text,
            },
            {"role": "assistant", "content": "You said " + text},
        ]
        replay = dict(stored[0])
        sidecar = substitute_api_content(replay)
        self.assertIn(text, sidecar)
        self.assertIn(text, replay["content"])
        self.assertEqual(stored[0]["api_content"], "Remembered: " + text)
        self.assertIn(text, stored[1]["content"])
        self.assertNotEqual(stored[1]["content"], replay["content"])
