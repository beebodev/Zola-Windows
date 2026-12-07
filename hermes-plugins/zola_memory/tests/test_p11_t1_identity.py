"""P11-T1 identity characterization.

Recall and forget pins pass on today's code. The three merge tests fail on
today's code because a bare name, a cross-kind name, or a model id joins an
existing entity. They are not edited when that join stops.
"""

from __future__ import annotations

import os
import sqlite3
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
import identity
import log as memlog
import retrieve
import store
import vocabulary

PERSON = "Person A"
VEHICLE = "Vehicle 1"
KEPT = "Kept Neighbor"
SUMMARY_WITHOUT_NAME = "Left the radio on the bench overnight."
SUMMARY_WITH_NAME = "Person A called again about the radio."
KEPT_SUMMARY = "The warehouse inventory was counted."
NOW = "2026-06-01T12:00:00Z"


class _StoreCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t1_")
        self.home = Path(self._dir.name)
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(True)
        self.conn = store.open_store(self.home)

    def tearDown(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        forget.set_client_origin_override_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home
        self._dir.cleanup()

    def _episode(self, summary: str, entity_id: str) -> str:
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, "
            "recorded_at, source_user_time) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                episode_id,
                summary,
                "noted",
                NOW,
                "stated",
                "",
                "[]",
                "s-t1",
                1,
                1,
                NOW,
                NOW,
            ),
        )
        self.conn.execute(
            "INSERT INTO episodes_fts (episode_id, summary) VALUES (?, ?)",
            (episode_id, summary),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity_id),
        )
        self.conn.commit()
        return episode_id


class RecallTests(_StoreCase):
    def test_recall_lines_for_one_person_match_across_sessions(self) -> None:
        first = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY_WITHOUT_NAME, first)
        second = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY_WITH_NAME, second)
        kept = consolidate._upsert_entity(self.conn, None, KEPT, "person", None)
        self._episode(KEPT_SUMMARY, kept)
        text = retrieve.retrieve_episodes(
            self.conn,
            "What is going on with Person A",
            platform="tui",
            parent_session_id="",
        )
        self.assertIn(SUMMARY_WITHOUT_NAME, text)
        self.assertIn(SUMMARY_WITH_NAME, text)
        self.assertNotIn(KEPT_SUMMARY, text)


class ForgetPinTests(_StoreCase):
    def test_forget_still_clears_aliases_fts_and_episode_links(self) -> None:
        entity_id = consolidate._upsert_entity(self.conn, None, PERSON, "person", "Radio Pal")
        episode_id = self._episode(SUMMARY_WITH_NAME, entity_id)
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM entity_aliases WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            1,
        )
        ok, _counts = forget.forget_cascade(
            self.conn,
            [{"id": episode_id, "kind": "episode"}],
            reason="tool",
            terms_source=PERSON,
        )
        self.assertTrue(ok)
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM episode_entities WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM entity_aliases WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM entities_fts WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )
        self.assertIsNone(
            self.conn.execute("SELECT id FROM entities WHERE id = ?", (entity_id,)).fetchone()
        )


class MergeTests(_StoreCase):
    def test_same_name_two_people_stay_two_entities(self) -> None:
        first = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        second = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self.assertNotEqual(first, second, "same-name merge: two people became one entity")

    def test_person_and_vehicle_with_one_name_stay_two_entities(self) -> None:
        person = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        vehicle = consolidate._upsert_entity(self.conn, None, PERSON, "vehicle", None)
        self.assertNotEqual(
            person,
            vehicle,
            "person and vehicle with one name merged",
        )
        kinds = {
            row["kind"]
            for row in self.conn.execute("SELECT kind FROM entities WHERE name = ?", (PERSON,))
        }
        self.assertEqual(kinds, {"person", "vehicle"})

    def test_model_proposed_id_is_not_accepted(self) -> None:
        existing = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        returned = consolidate._upsert_entity(self.conn, existing, VEHICLE, "vehicle", None)
        self.assertNotEqual(returned, existing, "model-proposed id was accepted")
        row = self.conn.execute(
            "SELECT name, kind FROM entities WHERE id = ?",
            (returned,),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["name"], VEHICLE)
        self.assertEqual(row["kind"], "vehicle")


class SchemaTests(unittest.TestCase):
    def _v2_with_rows(self, folder: Path) -> sqlite3.Connection:
        path = folder / "zola_memory" / "zola_memory.db"
        path.parent.mkdir()
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        store._migrate_v1(conn)
        store._migrate_v2(conn)
        conn.execute("INSERT INTO meta (key, value) VALUES ('schema_version', '2')")
        for kind in ("person", "project", "vehicle", "place", "org", "other"):
            conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                (f"ent-{kind}", f"Name {kind}", kind, NOW),
            )
        conn.execute(
            "INSERT INTO entity_aliases (entity_id, alias) VALUES (?, ?)",
            ("ent-person", "Person Pal"),
        )
        conn.commit()
        return conn

    def _assert_kept(self, conn: sqlite3.Connection, before_ids: set) -> None:
        rows = conn.execute(
            "SELECT id, name, kind, created_at, provenance FROM entities"
        ).fetchall()
        kept = [row for row in rows if row["id"] in before_ids]
        self.assertEqual({row["id"] for row in kept}, before_ids)
        by_id = {row["id"]: row for row in kept}
        self.assertEqual(by_id["ent-org"]["kind"], "organisation")
        self.assertEqual(by_id["ent-org"]["name"], "Name org")
        self.assertEqual(by_id["ent-other"]["kind"], "other")
        self.assertEqual(by_id["ent-person"]["kind"], "person")
        self.assertEqual(by_id["ent-project"]["kind"], "project")
        for row in kept:
            self.assertEqual(row["provenance"], identity.PROVENANCE_MIGRATED)
            self.assertEqual(row["created_at"], NOW)
        self.assertEqual(
            conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id = ? AND value = ?",
                ("ent-person", "Person Pal"),
            ).fetchone()[0],
            1,
        )
        alias = conn.execute(
            "SELECT alias FROM entity_aliases WHERE entity_id = ?",
            ("ent-person",),
        ).fetchone()
        self.assertEqual(alias["alias"], "Person Pal")
        for anchor_id, kind in (
            (vocabulary.ANCHOR_SELF_ID, "self"),
            (vocabulary.ANCHOR_PRINCIPAL_ID, "principal"),
        ):
            anchor = conn.execute(
                "SELECT kind, provenance FROM entities WHERE id = ?",
                (anchor_id,),
            ).fetchone()
            self.assertIsNotNone(anchor)
            self.assertEqual(anchor["kind"], kind)
            self.assertEqual(anchor["provenance"], identity.PROVENANCE_ANCHOR)
        self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "4")

    def test_migrate_v2_to_v4_keeps_every_entity(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = self._v2_with_rows(Path(folder))
            try:
                before_ids = {
                    row["id"]
                    for row in conn.execute("SELECT id FROM entities").fetchall()
                }
                store.migrate(conn)
                self._assert_kept(conn, before_ids)
                conn.execute(
                    "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                    ("ent-pet", "Animal 1", "pet", NOW),
                )
                for kind in ("org", "other", "nope"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        conn.execute(
                            "INSERT INTO entities (id, name, kind, created_at) "
                            "VALUES (?, ?, ?, ?)",
                            (f"bad-{kind}", "Nope", kind, NOW),
                        )
            finally:
                conn.close()

    def test_migrate_v3_to_v4_labels_every_entity(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = self._v2_with_rows(Path(folder))
            try:
                store._migrate_v3(conn)
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('schema_version', '3') "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
                )
                conn.commit()
                before_ids = {
                    row["id"]
                    for row in conn.execute("SELECT id FROM entities").fetchall()
                }
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "3")
                conn.execute(
                    "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                    ("ent-live-org", "Shop 1", "org", NOW),
                )
                conn.commit()
                before_ids.add("ent-live-org")
                store.migrate(conn)
                self._assert_kept(conn, before_ids)
                self.assertEqual(
                    conn.execute(
                        "SELECT kind FROM entities WHERE id = ?",
                        ("ent-live-org",),
                    ).fetchone()["kind"],
                    "organisation",
                )
            finally:
                conn.close()

    def test_anchors_cannot_be_deleted_or_retargeted(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = store.open_store(Path(folder))
            try:
                conn.execute(
                    "INSERT INTO identity_links (id, entity_id, link_kind, identifier_type, "
                    "value, source, state, created_at, reverses, provenance) "
                    "VALUES ('link-anchor', 'principal', 'name', 'alias', 'Pal', "
                    "'test', 'active', ?, NULL, 'identity')",
                    (NOW,),
                )
                conn.commit()
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute("DELETE FROM entities WHERE id = 'principal'")
                conn.rollback()
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "UPDATE entities SET kind = 'person' WHERE id = 'self'"
                    )
                conn.rollback()
                forget._delete_named_entities(conn, ["principal"])
                row = conn.execute(
                    "SELECT id FROM entities WHERE id = 'principal'"
                ).fetchone()
                self.assertIsNotNone(row)
                self.assertEqual(
                    conn.execute(
                        "SELECT COUNT(*) FROM identity_links WHERE entity_id = 'principal'"
                    ).fetchone()[0],
                    0,
                )
                self.assertIsNotNone(
                    conn.execute("SELECT id FROM entities WHERE id = 'self'").fetchone()
                )
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
