"""Vocabulary definition and the v3 kind trigger. No claim table."""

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

import consolidate
import store
import vocabulary

DESIGN_KINDS = (
    "self",
    "principal",
    "person",
    "vehicle",
    "organisation",
    "place",
    "event",
    "project",
    "device",
    "pet",
    "object",
    "account",
    "topic",
)
DESIGN_STORED = (
    "parent_of",
    "partner_of",
    "friend_of",
    "knows",
    "neighbour_of",
    "works_for",
    "reports_to",
    "colleague_of",
    "client_of",
    "member_of",
    "lives_at",
    "household_member_of",
    "owns",
    "uses",
    "leases",
    "located_at",
    "works_at",
    "frequents",
    "involved_in",
    "leads",
    "blocked_by",
    "attends",
    "organises",
    "held_at",
    "occurs_at",
    "about",
    "cares_for",
    "pet_of",
    "provides_service_to",
    "device_of",
    "paired_with",
    "endpoint_of",
    "why_it_matters",
)
DESIGN_DERIVED = (
    "child_of",
    "sibling_of",
    "half_sibling_of",
    "grandparent_of",
    "grandchild_of",
    "aunt_or_uncle_of",
    "cousin_of",
    "in_law_of",
    "step_relation_of",
    "friend_of_friend_of",
    "coworker_of",
    "co_resident_of",
    "co_attendee_of",
    "family_vehicle",
    "other_owned_vehicle",
)
TODAYS_KINDS = ("person", "project", "vehicle", "place", "org", "other")


class VocabularyDefinitionTests(unittest.TestCase):
    def test_lists_are_complete_disjoint_and_single_sourced(self) -> None:
        self.assertEqual(vocabulary.CANONICAL_KINDS, DESIGN_KINDS)
        self.assertEqual(vocabulary.STORED_PREDICATES, DESIGN_STORED)
        self.assertEqual(vocabulary.DERIVED_TOKENS, DESIGN_DERIVED)
        self.assertEqual(vocabulary.CONDITIONS, ("running_state", "in_shop"))
        self.assertEqual(len(vocabulary.CANONICAL_KINDS), len(set(vocabulary.CANONICAL_KINDS)))
        self.assertFalse(set(vocabulary.STORED_PREDICATES) & set(vocabulary.DERIVED_TOKENS))
        self.assertFalse(set(vocabulary.CONDITIONS) & set(vocabulary.STORED_PREDICATES))
        self.assertEqual(vocabulary.FUTURE_ENTITY_KINDS, vocabulary.CANONICAL_KINDS)
        self.assertFalse(set(vocabulary.LEGACY_ENTITY_KINDS) & set(vocabulary.FUTURE_ENTITY_KINDS))
        self.assertEqual(
            set(vocabulary.ENTITY_TABLE_KINDS),
            set(vocabulary.CANONICAL_KINDS) | set(vocabulary.LEGACY_ENTITY_KINDS),
        )
        offered = frozenset(
            kind for kind in vocabulary.CANONICAL_KINDS if kind not in vocabulary.ANCHOR_IDS
        )
        self.assertEqual(consolidate.ENTITY_KINDS, offered)
        self.assertEqual(
            consolidate.LEGACY_PROPOSAL_KINDS,
            frozenset(vocabulary.LEGACY_ENTITY_KINDS),
        )
        self.assertTrue(consolidate.ENTITY_KINDS.isdisjoint(vocabulary.ANCHOR_IDS))
        self.assertTrue(consolidate.ENTITY_KINDS.isdisjoint(vocabulary.LEGACY_ENTITY_KINDS))
        self.assertTrue(set(vocabulary.CONSOLIDATOR_KINDS) <= set(vocabulary.ENTITY_TABLE_KINDS))


class SchemaV3Tests(unittest.TestCase):
    def test_build_from_empty_has_no_claim_table(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            conn = store.open_store(Path(folder))
            try:
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "12")
                kinds = {
                    row[0]
                    for row in conn.execute("SELECT kind FROM entity_kind").fetchall()
                }
                self.assertEqual(kinds, set(vocabulary.ENTITY_TABLE_KINDS))
                names = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
                # P11-T2: a migrated store has the claim tables. A schema-4 file does not.
                self.assertIn("claims", names)
                self.assertIn("claim_links", names)
                self.assertIn("claim_batches", names)
                self._assert_kind_rules(conn)
            finally:
                conn.close()

    def test_migrate_from_v2_preserves_legacy_rows(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "zola_memory" / "zola_memory.db"
            path.parent.mkdir()
            conn = sqlite3.connect(str(path))
            conn.row_factory = sqlite3.Row
            try:
                conn.execute(
                    "CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
                )
                store._migrate_v1(conn)
                store._migrate_v2(conn)
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES ('schema_version', '2')"
                )
                for kind in TODAYS_KINDS:
                    conn.execute(
                        "INSERT INTO entities (id, name, kind, created_at) "
                        "VALUES (?, ?, ?, ?)",
                        (f"ent-{kind}", f"Name {kind}", kind, "2026-01-01T00:00:00Z"),
                    )
                conn.commit()
                before = [
                    tuple(row)
                    for row in conn.execute(
                        "SELECT id, name, kind, created_at FROM entities ORDER BY id"
                    ).fetchall()
                ]
                store.migrate(conn)
                after = [
                    tuple(row)
                    for row in conn.execute(
                        "SELECT id, name, kind, created_at FROM entities ORDER BY id"
                    ).fetchall()
                ]
                before_ids = {row[0] for row in before}
                kept = [row for row in after if row[0] in before_ids]
                self.assertEqual(
                    [(row[0], row[1], row[3]) for row in kept],
                    [(row[0], row[1], row[3]) for row in before],
                )
                kinds = {row[0]: row[2] for row in after}
                self.assertEqual(kinds["ent-org"], "organisation")
                self.assertEqual(kinds["ent-other"], "other")
                self.assertEqual(kinds["ent-person"], "person")
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "12")
                self.assertIn("other", {row[2] for row in after})
                self._assert_kind_rules(conn)
            finally:
                conn.close()

    def _assert_kind_rules(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
            ("ent-rule-pet", "Animal 1", "pet", "2026-01-01T00:00:00Z"),
        )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                ("ent-rule-org", "Shop 1", "org", "2026-01-01T00:00:00Z"),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                ("ent-rule-other", "Thing 1", "other", "2026-01-01T00:00:00Z"),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
                ("ent-rule-bad", "Nope", "nope", "2026-01-01T00:00:00Z"),
            )
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE entities SET kind = ? WHERE id = ?",
                ("nope", "ent-rule-pet"),
            )


if __name__ == "__main__":
    unittest.main()
