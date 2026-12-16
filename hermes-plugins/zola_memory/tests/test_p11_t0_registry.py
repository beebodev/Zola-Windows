"""P11-T0 store registry: every sqlite object is listed, and forget clears the marker."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import unittest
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

import fact_index
import forget
import log as memlog
import proactive_store
import store
import store_registry
import taint

MARKER = "Person A"
OTHER = "Vehicle 1"
KEPT = "Kept Neighbor"


def _rows(conn: sqlite3.Connection, table: str):
    info = conn.execute(f"PRAGMA table_info({table})").fetchall()
    cols = [row[1] for row in info if (row[2] or "").upper() in ("", "TEXT")]
    if not cols:
        return []
    quoted = ", ".join(cols)
    try:
        return conn.execute(f"SELECT {quoted} FROM {table}").fetchall()
    except sqlite3.Error:
        return []


def holds_marker(conn: sqlite3.Connection, table: str, marker: str) -> bool:
    for row in _rows(conn, table):
        for value in row:
            if value is not None and marker in str(value):
                return True
    return False


def allowed_extra(store_id: str, name: str) -> bool:
    tables = set(store_registry.table_names(store_id))
    virtual = {
        obj["name"]
        for obj in store_registry.objects(store_id)
        if obj["kind"] == "virtual"
    }
    if name.startswith("sqlite_autoindex_"):
        parent = name[len("sqlite_autoindex_") :].rsplit("_", 1)[0]
        return parent in tables
    for parent in virtual:
        prefix = parent + "_"
        if name.startswith(prefix) and name[len(prefix) :] in store_registry.FTS_SHADOW_SUFFIXES:
            return True
    return False


def enumerate_store(conn: sqlite3.Connection, store_id: str) -> None:
    present = [row[0] for row in conn.execute("SELECT name FROM sqlite_master")]
    registered = set(store_registry.names(store_id))
    missing = sorted(registered - set(present))
    extra = sorted(
        name for name in present if name not in registered and not allowed_extra(store_id, name)
    )
    if missing or extra:
        raise AssertionError(f"{store_id}: missing={missing} extra={extra}")


def assert_marker_gone(conn: sqlite3.Connection, store_id: str, marker: str, objects=None) -> None:
    chosen = objects if objects is not None else store_registry.objects(store_id)
    for obj in chosen:
        if obj["kind"] not in ("table", "virtual"):
            continue
        if not holds_marker(conn, obj["name"], marker):
            continue
        if not obj["personal"]:
            raise AssertionError(
                f"{obj['name']} holds the marker but is marked no personal content"
            )
        raise AssertionError(f"wrong forget key for {obj['name']}: {obj['forget_key']}")


class EnumerateTests(unittest.TestCase):
    def test_empty_stores_match_the_registry(self) -> None:
        for name in store_registry.CASCADE_SNAPSHOT_TABLES:
            self.assertIn(name, store_registry.table_names("memory"))
        for name in store_registry.P9_MEMORY_COUNT_TABLES:
            self.assertIn(name, store_registry.table_names("memory"))
        for name in store_registry.P9_PROACTIVE_COUNT_TABLES:
            self.assertIn(name, store_registry.table_names("proactive"))
        self.assertEqual(store_registry.STAGE_SWITCHES, ())

        home = Path(tempfile.mkdtemp())
        memory = store.open_store(home)
        proactive = proactive_store.connect(home / "proactive" / "proactive.db", retry=False)
        tainted = taint._connect(home / "taint.sqlite")
        try:
            enumerate_store(memory, "memory")
            enumerate_store(proactive, "proactive")
            enumerate_store(tainted, "taint")
        finally:
            memory.close()
            proactive.close()
            tainted.close()

    def test_unregistered_table_is_rejected(self) -> None:
        home = Path(tempfile.mkdtemp())
        conn = store.open_store(home)
        try:
            conn.execute("CREATE TABLE dummy_unregistered (id TEXT)")
            with self.assertRaises(AssertionError) as caught:
                enumerate_store(conn, "memory")
            self.assertIn("dummy_unregistered", str(caught.exception))
            print("DEMO unregistered:", caught.exception)
        finally:
            conn.close()


class ClassificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.conn = store.open_store(Path(self._dir.name))
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("fact-demo", "memory", f"{MARKER} drives {OTHER}.", "", "active", now, now, now, None, "notify"),
        )
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._dir.cleanup()

    def _copy(self):
        return [dict(obj) for obj in store_registry.objects("memory")]

    def test_wrong_classification_is_rejected(self) -> None:
        copied = self._copy()
        for obj in copied:
            if obj["name"] == "facts":
                obj["personal"] = False
        with self.assertRaises(AssertionError) as caught:
            assert_marker_gone(self.conn, "memory", MARKER, copied)
        self.assertIn("no personal content", str(caught.exception))
        print("DEMO classification:", caught.exception)

    def test_wrong_forget_key_is_rejected(self) -> None:
        copied = self._copy()
        for obj in copied:
            if obj["name"] == "facts":
                obj["forget_key"] = "session_id"
        with self.assertRaises(AssertionError) as caught:
            assert_marker_gone(self.conn, "memory", MARKER, copied)
        self.assertIn("wrong forget key", str(caught.exception))
        self.assertIn("session_id", str(caught.exception))
        print("DEMO forget key:", caught.exception)

    def test_planted_wrong_forget_key_fails(self) -> None:
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
            ("ent-kept", KEPT, now),
        )
        self.conn.execute(
            "INSERT INTO identity_links (id, entity_id, link_kind, identifier_type, "
            "value, source, state, created_at, reverses, provenance) "
            "VALUES ('link-demo', 'ent-kept', 'name', 'alias', ?, 'test', "
            "'active', ?, NULL, 'identity')",
            (MARKER, now),
        )
        self.conn.commit()
        copied = [obj for obj in self._copy() if obj["name"] == "identity_links"]
        copied[0]["forget_key"] = "session_id"
        with self.assertRaises(AssertionError) as caught:
            assert_marker_gone(self.conn, "memory", MARKER, copied)
        self.assertIn("wrong forget key for identity_links", str(caught.exception))
        self.assertIn("session_id", str(caught.exception))
        print("DEMO forget key:", caught.exception)


class _Provider:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._platform = "tui"
        self._parent_session_id = ""
        self._conn = conn
        self._forget_state = forget.ForgetSessionState()
        self._current_user_message = ""
        self._session_id = "s-registry"


class BehaviouralForgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11reg_")
        self.home = Path(self._dir.name)
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(True)
        proactive_store.set_ticket_override_for_tests(True)
        import contact_index

        contact_index.reset_for_tests()
        contact_index.set_people_for_tests([])
        self.memory = store.open_store(self.home)
        self.proactive_path = self.home / "proactive" / "proactive.db"
        proactive_store.set_db_path_for_tests(self.proactive_path)
        self.proactive = proactive_store.connect(self.proactive_path, retry=False)
        self.provider = _Provider(self.memory)

    def tearDown(self) -> None:
        for conn in (getattr(self, "proactive", None), getattr(self, "memory", None)):
            try:
                if conn is not None:
                    conn.close()
            except Exception:
                pass
        forget.set_client_origin_override_for_tests(None)
        proactive_store.set_ticket_override_for_tests(None)
        proactive_store.set_db_path_for_tests(None)
        import contact_index

        contact_index.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home
        self._dir.cleanup()

    def _forget(self, description: str, *, confirm: bool, target_ids=None) -> dict:
        self.provider._current_user_message = description
        args = {"description": description, "confirm": confirm}
        if target_ids is not None:
            args["target_ids"] = target_ids
        return json.loads(forget.handle_forget_memory(self.provider, args))

    def _seed(self) -> None:
        now = "2026-06-01T00:00:00Z"
        text = f"{MARKER} drives {OTHER}."
        self.memory.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?,?,?,?)",
            ("ent-kept", KEPT, "person", now),
        )
        self.memory.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            ("ent-kept", KEPT),
        )
        self.memory.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, recorded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "ep-kept",
                "A kept note about the weather.",
                "noted",
                now,
                "stated",
                "",
                "[]",
                "s-registry",
                0,
                0,
                now,
            ),
        )
        self.memory.execute(
            "INSERT INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            ("ep-kept", "ent-kept"),
        )
        self.memory.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?,?,?,?)",
            ("ent-persona", MARKER, "person", now),
        )
        self.memory.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            ("ent-persona", MARKER),
        )
        self.memory.execute(
            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
            "subject_entity_id, record_state, indexed_at, generation) "
            "VALUES ('note-persona', 'user', ?, 'note-persona', 'unknown', 'ordinary', "
            "'ent-persona', 'active', ?, 0)",
            (f"{MARKER} left a note.", now),
        )
        self.memory.execute(
            "INSERT INTO entity_aliases (entity_id, alias) VALUES (?, ?)",
            ("ent-persona", MARKER),
        )
        self.memory.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("fact-persona", "memory", text, "", "active", now, now, now, None, "notify"),
        )
        self.memory.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES (?, ?)",
            ("fact-persona", text),
        )
        self.memory.execute(
            "INSERT INTO fact_history (id, fact_id, text, superseded_at) VALUES (?,?,?,?)",
            ("hist-persona", "fact-persona", text, now),
        )
        summary = f"{MARKER} met {OTHER}."
        self.memory.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, recorded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "ep-persona",
                summary,
                "noted",
                now,
                "stated",
                f"{MARKER} said so",
                json.dumps([f"ask {MARKER}"]),
                "s-registry",
                1,
                1,
                now,
            ),
        )
        self.memory.execute(
            "INSERT INTO episodes_fts (episode_id, summary) VALUES (?, ?)",
            ("ep-persona", summary),
        )
        self.memory.execute(
            "INSERT INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            ("ep-persona", "ent-persona"),
        )
        self.memory.execute(
            "INSERT INTO episode_fact_refs (episode_id, fact_id) VALUES (?, ?)",
            ("ep-persona", "fact-persona"),
        )
        self.memory.execute(
            "INSERT INTO identity_links (id, entity_id, link_kind, identifier_type, "
            "value, source, state, created_at, reverses, provenance) "
            "VALUES ('link-persona', 'ent-persona', 'name', 'alias', ?, 'migration', "
            "'active', ?, NULL, 'migrated')",
            (MARKER, now),
        )
        self.memory.execute(
            "INSERT INTO identity_mentions (id, subject_entity_id, text_form, state, "
            "source, episode_id, created_at) "
            "VALUES ('mention-persona', 'ent-persona', ?, 'open', 'test', NULL, ?)",
            (MARKER, now),
        )
        self.memory.execute(
            "INSERT INTO identity_mention_candidates (id, mention_id, entity_id, "
            "reason, created_at) VALUES ('cand-persona', 'mention-persona', "
            "'ent-persona', ?, ?)",
            (MARKER, now),
        )
        self.memory.execute(
            "INSERT INTO identity_resolutions (id, mention_id, entity_id, reason, "
            "resolved_by, resolved_at) VALUES ('res-persona', 'mention-persona', "
            "'ent-persona', ?, 'test', ?)",
            (MARKER, now),
        )
        self.memory.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, consolidation_generation, "
            "forget_hold, created_at, turn_fingerprint) VALUES (?, ?, ?, ?, ?, ?, '', 0, 0, ?, ?)",
            (
                "pend-persona",
                "s-registry",
                1,
                f"{MARKER} mentioned {OTHER}.",
                f"Noted {MARKER}.",
                now,
                now,
                "pend-persona",
            ),
        )
        # P11-T2: the marker has to sit in the new personal tables before forget.
        self.memory.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, "
            "undo_reason, batch_kind, claim_ids) VALUES (?, 'registry', ?, NULL, "
            "NULL, 'write', ?)",
            ("batch-Person A", now, '["claim-Person A"]'),
        )
        self.memory.execute(
            "INSERT INTO claims ("
            "id, subject_kind, subject_id, predicate, object_kind, object_entity_id, "
            "object_mention_id, value_text, value_number, value_date, claim_kind, "
            "source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence"
            ") VALUES ("
            "?, 'entity', 'ent-persona', 'why_it_matters', 'text', NULL, NULL, ?, "
            "NULL, NULL, 'attribute', 'principal', 'conversation', 'ref-persona', "
            "'unknown', ?, NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', "
            "'active', 'ordinary', 'registry', ?, 0, NULL)",
            ("claim-Person A", MARKER, now, "batch-Person A"),
        )
        self.memory.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
            "support_role, batch_id, created_at) VALUES (?, ?, ?, 'supports', "
            "'evidence', ?, ?)",
            (
                "link-Person A",
                "claim-Person A",
                "claim-Person A",
                "batch-Person A",
                now,
            ),
        )
        self.memory.commit()

        seeded = proactive_store.insert_item(
            self.proactive,
            source="gmail",
            message_id="persona-msg",
            sender_address="persona@example.com",
            sender_display_name=MARKER,
            subject=f"{MARKER} and {OTHER}",
            body=f"{MARKER} drives {OTHER}.",
        )
        self.assertTrue(seeded["ok"], seeded)
        self.proactive.execute(
            "UPDATE items SET snippet = ?, gist = ?, sender_hint = ? WHERE id = ?",
            (f"{MARKER} snippet", f"{MARKER} gist", MARKER, seeded["id"]),
        )
        self.proactive.commit()
        resolved = proactive_store.set_sender_resolution(
            self.proactive, seeded["id"], entity_id="ent-persona"
        )
        self.assertTrue(resolved["ok"], resolved)
        self.proactive.execute(
            "INSERT INTO loops (id, status, intent, predicate_json, created_at, "
            "expires_at, session_id, entity_id, source_ids_json, address_hashes_json, "
            "sender_display_name, subject, name_source) "
            "VALUES (?, 'open', 'watch', '{}', ?, ?, ?, ?, '[]', '[]', ?, ?, 'mail')",
            (
                "loop-persona",
                now,
                now,
                "s-registry",
                "ent-persona",
                MARKER,
                f"{MARKER} subject",
            ),
        )
        self.proactive.commit()

    def test_forget_clears_the_marker_from_personal_tables(self) -> None:
        self._seed()
        for store_id, conn in (("memory", self.memory), ("proactive", self.proactive)):
            for obj in store_registry.objects(store_id):
                if not obj["personal"]:
                    continue
                self.assertTrue(
                    holds_marker(conn, obj["name"], MARKER),
                    obj["name"],
                )
        phrase = f"Forget everything about {MARKER}"
        listed = self._forget(phrase, confirm=False)
        self.assertTrue(listed["ok"], listed)
        ids = [
            candidate["id"]
            for group in listed.get("groups") or []
            for candidate in group.get("candidates") or []
        ]
        self.assertIn("ent-persona", ids, listed)
        self.assertIn("fact-persona", ids, listed)
        # An active notebook fact is refused by the tool. The cascade runs from
        # the memory-tool remove notification, which is the writer path.
        fact_index.handle_memory_write(
            self.memory,
            self.home,
            action="remove",
            target="memory",
            content="",
            metadata={"old_text": f"{MARKER} drives {OTHER}."},
            user_message=phrase,
            provider=self.provider,
        )
        erased = self._forget(
            phrase,
            confirm=True,
            target_ids=[item for item in ids if item != "fact-persona"],
        )
        self.assertTrue(erased["ok"], erased)
        assert_marker_gone(self.memory, "memory", MARKER)
        assert_marker_gone(self.memory, "memory", OTHER)
        assert_marker_gone(self.proactive, "proactive", MARKER)
        assert_marker_gone(self.proactive, "proactive", OTHER)
        kept = self.memory.execute(
            "SELECT name FROM entities WHERE id = ?",
            ("ent-kept",),
        ).fetchone()
        self.assertIsNotNone(kept)
        self.assertEqual(kept["name"], KEPT)
        loop = self.proactive.execute(
            "SELECT sender_display_name, subject, status, closed_intent FROM loops WHERE id = ?",
            ("loop-persona",),
        ).fetchone()
        self.assertIsNotNone(loop)
        self.assertIsNone(loop["sender_display_name"])
        self.assertIsNone(loop["subject"])
        self.assertEqual(loop["status"], "closed")
        self.assertEqual(loop["closed_intent"], "forgotten")
