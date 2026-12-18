"""P11-T2 schema v5. Builds from empty and from schema 2, 3, and 4."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
while str(_MEMORY) in sys.path:
    sys.path.remove(str(_MEMORY))
sys.path.insert(0, str(_MEMORY))

import identity
import store
import vocabulary
from world import claim_schema

NOW = "2026-06-01T00:00:00Z"


def _connect(folder: Path) -> sqlite3.Connection:
    path = folder / "zola_memory" / "zola_memory.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def _at_version(folder: Path, version: int) -> sqlite3.Connection:
    conn = _connect(folder)
    conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    store._migrate_v1(conn)
    store._migrate_v2(conn)
    if version >= 3:
        store._migrate_v3(conn)
    if version >= 4:
        identity.apply_v4(conn)
    conn.execute(
        "INSERT INTO meta (key, value) VALUES ('schema_version', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (str(version),),
    )
    conn.execute(
        "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
        ("ent-kept", "Person A", NOW),
    )
    conn.commit()
    return conn


def _claim_sql(predicate: str, **overrides) -> tuple:
    row = {
        "id": "c1",
        "subject_kind": "entity",
        "subject_id": "ent-kept",
        "predicate": predicate,
        "object_kind": "text",
        "object_entity_id": None,
        "object_mention_id": None,
        "value_text": "kept",
        "value_number": None,
        "value_date": None,
        "claim_kind": "attribute",
        "source_party_id": "principal",
        "channel": "conversation",
        "source_ref": "ref-1",
        "lineage_root": "unknown",
        "observed_at": NOW,
        "event_time": None,
        "valid_from": None,
        "valid_to": None,
        "event_time_basis": "unknown",
        "valid_from_basis": "unknown",
        "valid_to_basis": "unknown",
        "record_state": "active",
        "sensitivity": "ordinary",
        "writer": "test",
        "batch_id": "b1",
        "direct_knowledge": 0,
        "independence_evidence": None,
    }
    row.update(overrides)
    columns = list(row)
    sql = (
        "INSERT INTO claims (" + ", ".join(columns) + ") VALUES ("
        + ", ".join("?" for _ in columns) + ")"
    )
    return sql, [row[name] for name in columns]


class MigrationTests(unittest.TestCase):
    def test_empty_store_is_schema_5(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = store.open_store(Path(folder))
            try:
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "13")
                classes = {
                    row["predicate"]: row["class"]
                    for row in conn.execute(
                        "SELECT predicate, class, stored FROM claim_predicate"
                    )
                }
                self.assertEqual(classes["occurs_at"], "relation")
                self.assertEqual(classes["running_state"], "condition")
                self.assertEqual(classes["in_shop"], "condition")
                self.assertNotIn("sibling_of", classes)
                self.assertTrue(
                    set(vocabulary.CONDITIONS).isdisjoint(vocabulary.STORED_PREDICATES)
                )
            finally:
                conn.close()

    def test_migrate_from_schema_2_3_and_4(self) -> None:
        for version in (2, 3, 4):
            with self.subTest(version=version):
                with tempfile.TemporaryDirectory() as folder:
                    conn = _at_version(Path(folder), version)
                    try:
                        names = {
                            row[0]
                            for row in conn.execute(
                                "SELECT name FROM sqlite_master WHERE type = 'table'"
                            )
                        }
                        self.assertNotIn("claims", names)
                        store.migrate(conn)
                        self.assertEqual(
                            store.meta_get(conn, store.META_SCHEMA_VERSION), "13"
                        )
                        fact_cols = {
                            row[1] for row in conn.execute("PRAGMA table_info(facts)")
                        }
                        self.assertIn("save_session_id", fact_cols)
                        self.assertIn("save_turn_index", fact_cols)
                        kept = conn.execute(
                            "SELECT name FROM entities WHERE id = ?",
                            ("ent-kept",),
                        ).fetchone()
                        self.assertEqual(kept["name"], "Person A")
                        self.assertIsNotNone(
                            conn.execute(
                                "SELECT id FROM entities WHERE id = 'principal'"
                            ).fetchone()
                        )
                        self.assertIsNotNone(
                            conn.execute(
                                "SELECT name FROM sqlite_master WHERE name = 'claims'"
                            ).fetchone()
                        )
                    finally:
                        conn.close()

    def test_failed_v5_seed_leaves_the_schema_where_it_started(self) -> None:
        for version in (2, 4):
            with self.subTest(version=version):
                with tempfile.TemporaryDirectory() as folder:
                    conn = _at_version(Path(folder), version)
                    try:
                        claim_schema.set_seed_failure_for_tests(True)
                        try:
                            with self.assertRaises(RuntimeError):
                                store.migrate(conn)
                        finally:
                            claim_schema.set_seed_failure_for_tests(False)
                        self.assertEqual(
                            store.meta_get(conn, store.META_SCHEMA_VERSION),
                            str(version),
                        )
                        names = {
                            row[0]
                            for row in conn.execute(
                                "SELECT name FROM sqlite_master WHERE type = 'table'"
                            )
                        }
                        self.assertNotIn("claims", names)
                        self.assertNotIn("claim_batches", names)
                        kept = conn.execute(
                            "SELECT name FROM entities WHERE id = ?",
                            ("ent-kept",),
                        ).fetchone()
                        self.assertEqual(kept["name"], "Person A")
                    finally:
                        conn.close()


class Schema9Tests(unittest.TestCase):
    def test_from_8_adds_columns_and_converts_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = _at_version(Path(folder), 4)
            try:
                claim_schema.apply_v5(conn)
                claim_schema.apply_v6(conn)
                claim_schema.apply_v7(conn)
                claim_schema.apply_v8(conn)
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('schema_version', '8') "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
                )
                conn.execute(
                    "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, "
                    "sensitivity, record_state, indexed_at, generation) "
                    "VALUES ('n1', 'user', 'Keep this latch.', 'k1', 'save', "
                    "'ordinary', 'active', ?, 0)",
                    (NOW,),
                )
                conn.commit()
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "8")
                store.migrate(conn)
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "13")
                cols = {row[1] for row in conn.execute("PRAGMA table_info(notebook_entries)")}
                self.assertIn("source_label", cols)
                self.assertIn("topic_tag", cols)
                self.assertIn("in_file", cols)
                seen = {row[1] for row in conn.execute("PRAGMA table_info(fingerprint_seen)")}
                self.assertIn("lineage_key", seen)
                row = conn.execute(
                    "SELECT record_state, in_file FROM notebook_entries WHERE id = 'n1'"
                ).fetchone()
                self.assertEqual(row["record_state"], "active")
                self.assertEqual(int(row["in_file"]), 1)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
            finally:
                conn.close()


class RefusalTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t2schema_")
        self.conn = store.open_store(Path(self._dir.name))
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
            ("ent-kept", "Person A", NOW),
        )
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, "
            "undo_reason, batch_kind, claim_ids) VALUES ('b1', 'test', ?, NULL, "
            "NULL, 'write', '[]')",
            (NOW,),
        )
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self._dir.cleanup()

    def _fails(self, predicate: str, **overrides) -> None:
        sql, values = _claim_sql(predicate, **overrides)
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(sql, values)
        self.conn.rollback()

    def test_unknown_predicate_is_refused(self) -> None:
        self._fails("nope")

    def test_derived_predicate_is_refused(self) -> None:
        self._fails("sibling_of")

    def test_value_over_l1_is_refused(self) -> None:
        self._fails("why_it_matters", value_text="x" * 301)

    def test_missing_attribution_is_refused(self) -> None:
        self._fails("why_it_matters", source_party_id=None)
        self._fails("why_it_matters", channel=None)
        self._fails("why_it_matters", writer=None)

    def test_record_state_is_limited(self) -> None:
        for state in vocabulary.RECORD_STATES:
            sql, values = _claim_sql("why_it_matters", id=f"c-{state}", record_state=state)
            self.conn.execute(sql, values)
        self.conn.rollback()
        self._fails("why_it_matters", record_state="archived")
        count = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        self.assertEqual(count, 0)


def _master_rows(conn: sqlite3.Connection) -> list:
    return sorted(
        tuple(row)
        for row in conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master"
        )
    )


class SplitterTests(unittest.TestCase):
    def test_splitter_keeps_case_end_and_a_comment_semicolon(self) -> None:
        script = (
            "CREATE TRIGGER demo_case\n"
            "BEFORE INSERT ON demo\n"
            "FOR EACH ROW\n"
            "WHEN NEW.n = CASE WHEN 1 THEN 1 END\n"
            "BEGIN\n"
            "  SELECT CASE WHEN NEW.n IS NULL THEN 1 ELSE 0 END;\n"
            "  -- note; still inside\n"
            "  SELECT 1;\n"
            "END;\n"
            "CREATE TABLE after_demo (id TEXT);\n"
        )
        parts = store._split_sql(script)
        self.assertEqual(len(parts), 2)
        self.assertIn("CASE WHEN NEW.n IS NULL", parts[0])
        self.assertIn("note; still inside", parts[0])
        self.assertTrue(parts[0].rstrip().endswith("END;"))
        self.assertIn("after_demo", parts[1])

    def test_split_migration_matches_executescript(self) -> None:
        entities = (
            "CREATE TABLE entities ("
            "id TEXT PRIMARY KEY, name TEXT, kind TEXT, created_at TEXT)"
        )
        for label, script, prelude in (
            ("v4", identity._V4_DDL, entities),
            ("v5", claim_schema._V5_DDL, ""),
        ):
            with self.subTest(label):
                via_script = sqlite3.connect(":memory:")
                via_split = sqlite3.connect(":memory:")
                try:
                    if prelude:
                        via_script.executescript(prelude)
                        via_split.executescript(prelude)
                    via_script.executescript(script)
                    store.execute_statements(via_split, script)
                    self.assertEqual(_master_rows(via_script), _master_rows(via_split))
                finally:
                    via_script.close()
                    via_split.close()


if __name__ == "__main__":
    unittest.main()
