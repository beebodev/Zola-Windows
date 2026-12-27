"""P11-T1 identity characterization.

Recall and forget pins pass on today's code. The three merge tests fail on
today's code because a bare name, a cross-kind name, or a model id joins an
existing entity. They are not edited when that join stops.
"""

from __future__ import annotations

import json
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
import contact_index
import forget
import identity
import log as memlog
import retrieve
import store
import store_registry
import surface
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
        contact_index.set_people_for_tests(None)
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

    def test_same_name_recall_does_not_share_an_entity(self) -> None:
        numbered_summary = "Person A left a radio on the bench."
        other_summary = "Person A called from the shop."
        numbered = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        identity.add_identifier(self.conn, numbered, "phone", "hash-unshared-1", "test")
        self._episode(numbered_summary, numbered)
        other = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(other_summary, other)
        self.assertNotEqual(numbered, other)
        text = retrieve.retrieve_episodes(
            self.conn,
            "What is going on with Person A",
            platform="tui",
            parent_session_id="",
        )
        self.assertIn(numbered_summary, text)
        self.assertIn(other_summary, text)
        owners = {
            row["entity_id"]
            for row in self.conn.execute(
                "SELECT entity_id FROM identity_links WHERE link_kind = 'identifier' "
                "AND identifier_type = 'phone' AND value = ?",
                ("hash-unshared-1",),
            )
        }
        self.assertEqual(owners, {numbered})
        linked = {
            row["episode_id"]: row["entity_id"]
            for row in self.conn.execute(
                "SELECT episode_id, entity_id FROM episode_entities"
            )
        }
        self.assertEqual(len(set(linked.values())), 2)
        resolutions = self.conn.execute(
            "SELECT COUNT(*) FROM identity_resolutions WHERE entity_id IN (?, ?)",
            (numbered, other),
        ).fetchone()[0]
        self.assertEqual(resolutions, 0)
        joins = self.conn.execute(
            "SELECT COUNT(*) FROM identity_links "
            "WHERE (entity_id = ? AND value = ?) OR (entity_id = ? AND value = ?)",
            (numbered, other, other, numbered),
        ).fetchone()[0]
        self.assertEqual(joins, 0)


class ForgetPinTests(_StoreCase):
    def test_forget_still_clears_aliases_fts_and_episode_links(self) -> None:
        entity_id = consolidate._upsert_entity(self.conn, None, PERSON, "person", "Radio Pal")
        episode_id = self._episode(SUMMARY_WITH_NAME, entity_id)
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM entity_aliases WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id = ? "
                "AND link_kind = 'name'",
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
        # P11-T5: a name link remains, so the entity stays with the episode link gone.
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            1,
        )
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE id = ?", (entity_id,)).fetchone()
        )


def _active_came_from_entity(conn: sqlite3.Connection, hash_value: str) -> str:
    """Test-only lookup. Production forget does not resolve an identifier hash."""
    row = conn.execute(
        "SELECT entity_id FROM identity_links "
        "WHERE link_kind = 'identifier' AND state = 'active' AND source = ? "
        "AND reverses IS NULL AND value = ?",
        (identity.SOURCE_CAME_FROM, hash_value),
    ).fetchone()
    if row is None:
        raise AssertionError("no active came_from identifier")
    return row["entity_id"]


class _ForgetProvider:
    def __init__(self, conn: sqlite3.Connection, message: str) -> None:
        self._conn = conn
        self._forget_state = forget.ForgetSessionState()
        self._platform = "tui"
        self._parent_session_id = ""
        self._session_id = "s-t1"
        self._current_user_message = message
        self._forget_turn_id = ""


class SameNameForgetTests(_StoreCase):
    def test_forget_one_person_by_identifier_leaves_the_other(self) -> None:
        phone_hash = "hash-unshared-1"
        other = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        identity.add_name(self.conn, other, "Shop Pal", "test")
        identity.record_mention(
            self.conn,
            PERSON,
            None,
            [(other, identity.REASON_SAME_NAME)],
            other,
            "test",
        )
        other_episode = self._episode("Person A called from the shop.", other)
        numbered = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        identity.add_identifier(
            self.conn,
            numbered,
            "phone",
            phone_hash,
            identity.SOURCE_CAME_FROM,
        )
        numbered_episode = self._episode("Person A left a radio on the bench.", numbered)
        self.conn.commit()
        kept_links = [
            (row["id"], row["link_kind"], row["state"], row["value"])
            for row in self.conn.execute(
                "SELECT id, link_kind, state, value FROM identity_links "
                "WHERE entity_id = ? ORDER BY id",
                (other,),
            )
        ]
        kept_mentions = [
            (row["id"], row["subject_entity_id"], row["text_form"], row["state"])
            for row in self.conn.execute(
                "SELECT id, subject_entity_id, text_form, state FROM identity_mentions "
                "WHERE subject_entity_id = ? ORDER BY id",
                (other,),
            )
        ]
        self.assertGreaterEqual(len(kept_links), 1)
        self.assertGreaterEqual(len(kept_mentions), 1)
        resolved = _active_came_from_entity(self.conn, phone_hash)
        self.assertEqual(resolved, numbered)
        episode_ids = [
            row["episode_id"]
            for row in self.conn.execute(
                "SELECT episode_id FROM episode_entities WHERE entity_id = ?",
                (resolved,),
            )
        ]
        self.assertEqual(episode_ids, [numbered_episode])
        ok, _counts = forget.forget_cascade(
            self.conn,
            [{"id": episode_id, "kind": "episode"} for episode_id in episode_ids],
            reason="tool",
        )
        self.assertTrue(ok)
        forget._delete_named_entities(self.conn, [resolved])
        self.conn.close()
        fresh = store.open_store(self.home)
        self.conn = fresh
        self.assertIsNone(
            fresh.execute("SELECT id FROM entities WHERE id = ?", (numbered,)).fetchone()
        )
        self.assertIsNone(
            fresh.execute("SELECT id FROM episodes WHERE id = ?", (numbered_episode,)).fetchone()
        )
        self.assertEqual(
            fresh.execute(
                "SELECT COUNT(*) FROM episode_entities WHERE entity_id = ?",
                (numbered,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            fresh.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id = ?",
                (numbered,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            fresh.execute(
                "SELECT COUNT(*) FROM identity_mentions WHERE subject_entity_id = ?",
                (numbered,),
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            fresh.execute(
                "SELECT COUNT(*) FROM identity_mention_candidates WHERE entity_id = ?",
                (numbered,),
            ).fetchone()[0],
            0,
        )
        self.assertIsNotNone(
            fresh.execute("SELECT id FROM entities WHERE id = ?", (other,)).fetchone()
        )
        self.assertIsNotNone(
            fresh.execute("SELECT id FROM episodes WHERE id = ?", (other_episode,)).fetchone()
        )
        self.assertEqual(
            [
                (row["id"], row["link_kind"], row["state"], row["value"])
                for row in fresh.execute(
                    "SELECT id, link_kind, state, value FROM identity_links "
                    "WHERE entity_id = ? ORDER BY id",
                    (other,),
                )
            ],
            kept_links,
        )
        self.assertEqual(
            [
                (row["id"], row["subject_entity_id"], row["text_form"], row["state"])
                for row in fresh.execute(
                    "SELECT id, subject_entity_id, text_form, state FROM identity_mentions "
                    "WHERE subject_entity_id = ? ORDER BY id",
                    (other,),
                )
            ],
            kept_mentions,
        )

    def test_name_forget_offers_both_same_name_people(self) -> None:
        first = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        first_episode = self._episode("Person A left a radio on the bench.", first)
        second = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        second_episode = self._episode("Person A called from the shop.", second)
        provider = _ForgetProvider(self.conn, "Forget Person A")
        listed = json.loads(
            forget.handle_forget_memory(
                provider,
                {"description": PERSON, "confirm": False},
            )
        )
        self.assertTrue(listed["ok"], listed)
        offered = sorted(
            (item["id"], item["kind"])
            for group in listed["groups"]
            for item in group["candidates"]
        )
        self.assertIn((first, "entity"), offered)
        self.assertIn((second, "entity"), offered)
        self.assertIn((first_episode, "episode"), offered)
        self.assertIn((second_episode, "episode"), offered)
        self.assertTrue(any(group["ask_speaker"] for group in listed["groups"]))
        confirmed = json.loads(
            forget.handle_forget_memory(
                provider,
                {
                    "description": PERSON,
                    "confirm": True,
                    "target_ids": [first_episode],
                },
            )
        )
        self.assertTrue(confirmed["ok"], confirmed)
        self.assertEqual(
            sorted((item["id"], item["kind"]) for item in confirmed["erased"]),
            [(first_episode, "episode")],
        )
        # P11-T5: the episode is gone. The person still has a name, so the entity stays.
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE id = ?", (first,)).fetchone()
        )
        self.assertIsNone(
            self.conn.execute("SELECT id FROM episodes WHERE id = ?", (first_episode,)).fetchone()
        )
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE id = ?", (second,)).fetchone()
        )
        self.assertIsNotNone(
            self.conn.execute(
                "SELECT id FROM episodes WHERE id = ?",
                (second_episode,),
            ).fetchone()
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
        self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "15")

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


def _person(handle: str, display_name: str, phone_hash: str = "", email_hash: str = "") -> contact_index.Person:
    return contact_index.Person(
        handle=handle,
        display_name=display_name,
        numbers=(),
        number_hashes=frozenset({phone_hash}) if phone_hash else frozenset(),
        emails=(),
        email_hashes=frozenset({email_hash}) if email_hash else frozenset(),
    )


class WriterTests(_StoreCase):
    def test_same_name_same_kind_records_candidate_mention(self) -> None:
        first = identity.propose_entity(self.conn, PERSON, "person")
        second = identity.propose_entity(self.conn, PERSON, "person", None, "model-id")
        self.assertNotEqual(first, second)
        self._episode(SUMMARY_WITH_NAME, second)
        self.assertEqual(
            {
                row["entity_id"]
                for row in self.conn.execute("SELECT entity_id FROM episode_entities")
            },
            {second},
        )
        mention = self.conn.execute(
            "SELECT id, subject_entity_id FROM identity_mentions"
        ).fetchone()
        self.assertEqual(mention["subject_entity_id"], second)
        candidate = self.conn.execute(
            "SELECT entity_id, reason FROM identity_mention_candidates WHERE mention_id = ?",
            (mention["id"],),
        ).fetchone()
        self.assertEqual(candidate["entity_id"], first)
        self.assertEqual(candidate["reason"], identity.REASON_SAME_NAME)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM identity_links").fetchone()[0],
            0,
        )

    def test_same_name_different_kind_records_no_candidate(self) -> None:
        person = identity.propose_entity(self.conn, PERSON, "person")
        vehicle = identity.propose_entity(self.conn, PERSON, "vehicle")
        self.assertNotEqual(person, vehicle)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM identity_mentions").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM identity_mention_candidates").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM identity_links").fetchone()[0],
            0,
        )

    def test_name_matching_anchor_lists_anchor_as_candidate(self) -> None:
        principal_name = self.conn.execute(
            "SELECT name FROM entities WHERE id = 'principal'"
        ).fetchone()["name"]
        created = identity.propose_entity(self.conn, principal_name, "person", None, "principal")
        self.assertNotEqual(created, "principal")
        self.assertNotEqual(created, "self")
        rows = self.conn.execute(
            "SELECT entity_id, reason FROM identity_mention_candidates"
        ).fetchall()
        self.assertEqual({row["entity_id"] for row in rows}, {"principal"})
        self.assertEqual(rows[0]["reason"], identity.REASON_SAME_NAME_ANCHOR)
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id IN ('principal', ?)",
                (created,),
            ).fetchone()[0],
            0,
        )

    def test_new_sender_person_lists_same_name_migrated_person(self) -> None:
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
            ("ent-migrated", PERSON, NOW),
        )
        contact_index.set_people_for_tests([_person("contact-1", PERSON, phone_hash="hash-phone-1")])
        created = identity.link_sender(self.conn, "hash-phone-1", "phone")
        self.assertIsNotNone(created)
        self.assertNotEqual(created, "ent-migrated")
        rows = self.conn.execute(
            "SELECT c.entity_id, c.reason FROM identity_mention_candidates c "
            "JOIN identity_mentions m ON m.id = c.mention_id "
            "WHERE m.subject_entity_id = ?",
            (created,),
        ).fetchall()
        self.assertEqual([(row["entity_id"], row["reason"]) for row in rows], [
            ("ent-migrated", identity.REASON_SAME_NAME_CONTACT),
        ])
        linked = {
            row["entity_id"]
            for row in self.conn.execute(
                "SELECT entity_id FROM identity_links WHERE link_kind = 'identifier' "
                "AND identifier_type = 'phone'"
            )
        }
        self.assertEqual(linked, {created})

    def test_two_contacts_one_first_name_stay_separate_and_the_number_links_one(self) -> None:
        contact_index.set_people_for_tests([
            _person("contact-1", "Person A One", phone_hash="hash-phone-1"),
            _person("contact-2", "Person A Two", phone_hash="hash-phone-2"),
        ])
        first = identity.link_sender(self.conn, "hash-phone-1", "phone")
        second = identity.link_sender(self.conn, "hash-phone-2", "phone")
        self.assertNotEqual(first, second)
        owners = {
            row["value"]: row["entity_id"]
            for row in self.conn.execute(
                "SELECT entity_id, value FROM identity_links "
                "WHERE identifier_type = 'phone' AND state = 'active'"
            )
        }
        self.assertEqual(owners, {"hash-phone-1": first, "hash-phone-2": second})
        with self.assertRaises(ValueError):
            identity.add_identifier(self.conn, "model-id", "phone", "hash-phone-9", "test")

    def test_shared_number_links_to_nobody(self) -> None:
        contact_index.set_people_for_tests([
            _person("contact-1", "Person A One", phone_hash="hash-shared"),
            _person("contact-2", "Person A Two", phone_hash="hash-shared"),
        ])
        self.assertIsNone(identity.link_sender(self.conn, "hash-shared", "phone"))
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE link_kind = 'identifier'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM entities WHERE created_by = 'identity'"
            ).fetchone()[0],
            0,
        )

    def test_reversed_link_keeps_both_records(self) -> None:
        entity_id = identity.propose_entity(self.conn, PERSON, "person")
        link_id = identity.add_identifier(self.conn, entity_id, "phone", "hash-phone-1", "test")
        before_entities = self.conn.execute("SELECT id, name, kind FROM entities").fetchall()
        reversal = identity.reverse_link(self.conn, link_id)
        self.assertNotEqual(reversal, link_id)
        states = {
            row["id"]: row["state"]
            for row in self.conn.execute("SELECT id, state, reverses FROM identity_links")
        }
        self.assertEqual(states[link_id], "active")
        self.assertEqual(
            self.conn.execute(
                "SELECT state, reverses FROM identity_links WHERE id = ?",
                (reversal,),
            ).fetchone()["reverses"],
            link_id,
        )
        after = self.conn.execute("SELECT id, name, kind FROM entities").fetchall()
        self.assertEqual(list(before_entities), list(after))

    def test_forget_removes_mentions_by_subject_and_candidates_by_target(self) -> None:
        subject = identity.propose_entity(self.conn, PERSON, "person")
        other = identity.propose_entity(self.conn, KEPT, "person")
        subject_episode = self._episode(SUMMARY_WITH_NAME, subject)
        self._episode(KEPT_SUMMARY, other)
        identity.record_mention(self.conn, PERSON, subject_episode, [(other, "same_name")], subject, "test")
        identity.record_mention(self.conn, KEPT, None, [(subject, "same_name")], other, "test")
        self.conn.commit()
        ok, _counts = forget.forget_cascade(
            self.conn,
            [{"id": subject_episode, "kind": "episode"}],
            reason="tool",
            terms_source=PERSON,
        )
        self.assertTrue(ok)
        self.assertIsNone(
            self.conn.execute("SELECT id FROM episodes WHERE id = ?", (subject_episode,)).fetchone()
        )
        # P11-T5: mentions and the name stay. Forgetting the episode does not erase the person.
        self.assertGreater(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mentions WHERE subject_entity_id = ?",
                (subject,),
            ).fetchone()[0],
            0,
        )
        self.assertGreater(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mention_candidates WHERE entity_id = ?",
                (subject,),
            ).fetchone()[0],
            0,
        )
        self.assertGreater(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mentions WHERE subject_entity_id = ?",
                (other,),
            ).fetchone()[0],
            0,
        )
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE id = ?", (other,)).fetchone()
        )

    def test_forget_clears_links_and_mentions(self) -> None:
        entity_id = identity.propose_entity(self.conn, KEPT, "person")
        identity.add_name(self.conn, entity_id, PERSON, "test")
        episode_id = self._episode(KEPT_SUMMARY, entity_id)
        identity.record_mention(
            self.conn, PERSON, episode_id, [(entity_id, "same_name")], entity_id, "test"
        )
        self.conn.commit()
        found = [row["id"] for row in forget.entities_matching(self.conn, PERSON)]
        self.assertIn(entity_id, found)
        ok, _counts = forget.forget_cascade(
            self.conn,
            [{"id": episode_id, "kind": "episode"}],
            reason="tool",
            terms_source=PERSON,
        )
        self.assertTrue(ok)
        self.assertIsNone(
            self.conn.execute("SELECT id FROM episodes WHERE id = ?", (episode_id,)).fetchone()
        )
        # P11-T5: the name, mention, and candidate stay with the person.
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            1,
        )
        self.assertGreater(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mentions WHERE subject_entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )
        self.assertGreater(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mention_candidates WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()[0],
            0,
        )

    def test_confirm_link_is_reached_only_from_the_writer(self) -> None:
        names = {(row["module"], row["function"]) for row in store_registry.DEFERRED_CALLS}
        self.assertNotIn(("identity", "confirm_link"), names)
        self.assertNotIn(("identity", "resolve_mention"), names)
        self.assertTrue(callable(identity.confirm_link))
        self.assertTrue(callable(identity.resolve_mention))
        allowed = {"identity.py", "store_registry.py", "claim_writer.py", "writes.py"}
        for path in _MEMORY.rglob("*.py"):
            if "tests" in path.parts or path.name in allowed:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("confirm_link", text, path.name)
            self.assertNotIn("resolve_mention", text, path.name)


TOPIC = "Topic Thing"
SHOP = "Shop 1"
SUMMARY_NO_TOPIC = "Left the radio on the bench overnight."


class _ConnProvider:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._shutting_down = False


class SenderTests(_StoreCase):
    def test_kept_phone_row_links_unshared_hash_and_leaves_entity_id(self) -> None:
        contact_index.set_people_for_tests(
            [_person("contact-1", PERSON, phone_hash="hash-phone-1", email_hash="hash-mail-1")]
        )
        row = {
            "id": "item-1",
            "source": "sms",
            "sender_kind": "e164",
            "sender_address_hash": "hash-phone-1",
            "entity_id": None,
        }
        mail = {
            "id": "item-2",
            "source": "gmail",
            "sender_address_hash": "hash-mail-1",
            "entity_id": None,
        }
        surface.link_kept_senders([row, mail])
        self.assertIsNone(row["entity_id"])
        self.assertIsNone(mail["entity_id"])
        kinds = {
            item["value"]: item["identifier_type"]
            for item in self.conn.execute(
                "SELECT value, identifier_type FROM identity_links WHERE link_kind = 'identifier' "
                "AND identifier_type IN ('phone', 'email')"
            )
        }
        self.assertEqual(kinds, {"hash-phone-1": "phone", "hash-mail-1": "email"})

    def test_link_sender_runs_regardless_of_profile_name(self) -> None:
        self.assertNotEqual(self.home.name, "zola-dev")
        contact_index.set_people_for_tests(
            [_person("contact-1", PERSON, phone_hash="hash-phone-1")]
        )
        surface.link_kept_senders(
            [{
                "source": "sms",
                "sender_kind": "e164",
                "sender_address_hash": "hash-phone-1",
                "entity_id": None,
            }]
        )
        linked = self.conn.execute(
            "SELECT identifier_type FROM identity_links WHERE value = ?",
            ("hash-phone-1",),
        ).fetchone()
        self.assertEqual(linked["identifier_type"], "phone")

    def test_shared_kept_number_and_shortcode_do_not_link(self) -> None:
        contact_index.set_people_for_tests([
            _person("contact-1", "Person A One", phone_hash="hash-shared"),
            _person("contact-2", "Person A Two", phone_hash="hash-shared"),
        ])
        surface.link_kept_senders([
            {
                "source": "sms",
                "sender_kind": "e164",
                "sender_address_hash": "hash-shared",
            },
            {
                "source": "sms",
                "sender_kind": "shortcode",
                "sender_address_hash": "hash-short",
            },
        ])
        values = {
            item["value"]
            for item in self.conn.execute("SELECT value FROM identity_links")
        }
        self.assertNotIn("hash-shared", values)
        self.assertNotIn("hash-short", values)


class KindTests(_StoreCase):
    def _pending(self, user_text: str) -> sqlite3.Row:
        pending_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, consolidation_generation, "
            "forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                pending_id,
                "s-t1",
                1,
                user_text,
                "Noted.",
                NOW,
                NOW,
                0,
                0,
                NOW,
                "fp-t1",
            ),
        )
        self.conn.commit()
        return self.conn.execute(
            "SELECT * FROM pending_turns WHERE id = ?",
            (pending_id,),
        ).fetchone()

    def _payload(self, row: sqlite3.Row, entities: list, summary: str) -> dict:
        return {
            "episodes": [
                {
                    "summary": summary,
                    "significance": "event",
                    "entities": entities,
                    "fact_refs": [],
                    "source_turn_range": {
                        "start_pending_id": row["id"],
                        "end_pending_id": row["id"],
                    },
                    "event_time": None,
                    "event_time_basis": "unknown",
                    "event_time_evidence": None,
                    "open_items": [],
                }
            ]
        }

    def _commit(self, row: sqlite3.Row, episodes: list) -> bool:
        token = forget.begin_consolidation(self.conn)
        return consolidate._commit(
            _ConnProvider(self.conn),
            token,
            [row],
            episodes,
            [row["id"]],
        )

    def test_other_proposal_creates_topic_and_recalls_episode_without_name_in_summary(self) -> None:
        row = self._pending(f"We covered {TOPIC} today.")
        ok, episodes = consolidate.validate_episodes(
            self._payload(
                row,
                [{"name": TOPIC, "kind": "other", "id": None, "alias": None}],
                SUMMARY_NO_TOPIC,
            ),
            [row],
            self.conn,
        )
        self.assertTrue(ok)
        self.assertTrue(self._commit(row, episodes))
        linked = self.conn.execute(
            "SELECT e.kind AS kind FROM episode_entities ee "
            "JOIN entities e ON e.id = ee.entity_id WHERE e.name = ?",
            (TOPIC,),
        ).fetchone()
        self.assertIsNotNone(linked)
        self.assertEqual(linked["kind"], "topic")
        text = retrieve.retrieve_episodes(
            self.conn,
            f"What is going on with {TOPIC}",
            platform="tui",
            parent_session_id="",
        )
        self.assertIn(SUMMARY_NO_TOPIC, text)

    def test_other_proposal_records_model_kind_in_provenance_not_mention(self) -> None:
        row = self._pending(f"We covered {TOPIC} today.")
        ok, episodes = consolidate.validate_episodes(
            self._payload(
                row,
                [{"name": TOPIC, "kind": "other", "id": None, "alias": None}],
                SUMMARY_NO_TOPIC,
            ),
            [row],
            self.conn,
        )
        self.assertTrue(ok)
        self.assertTrue(self._commit(row, episodes))
        stored = self.conn.execute(
            "SELECT provenance FROM entities WHERE name = ?",
            (TOPIC,),
        ).fetchone()
        self.assertEqual(stored["provenance"], "identity; model_kind=other")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM identity_mentions"
            ).fetchone()[0],
            0,
        )

    def test_stored_organisation_kind_in_model_input_does_not_drop_episode(self) -> None:
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
            ("ent-shop", SHOP, "organisation", NOW),
        )
        self.conn.commit()
        row = self._pending(f"{SHOP} sent a note.")
        model_input = consolidate._build_model_input(self.conn, [row])
        self.assertIn("kind=organisation", model_input)
        ok, episodes = consolidate.validate_episodes(
            self._payload(
                row,
                [{"name": SHOP, "kind": "organisation", "id": "ent-shop", "alias": None}],
                SUMMARY_NO_TOPIC,
            ),
            [row],
            self.conn,
        )
        self.assertTrue(ok, "organisation echo dropped the batch")
        self.assertTrue(self._commit(row, episodes))
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0],
            1,
        )
        linked = self.conn.execute(
            "SELECT e.kind AS kind FROM episode_entities ee "
            "JOIN entities e ON e.id = ee.entity_id"
        ).fetchall()
        self.assertTrue(linked)
        self.assertTrue(all(item["kind"] == "organisation" for item in linked))

    def test_legacy_org_and_other_tokens_never_drop_batch(self) -> None:
        row = self._pending(f"{SHOP} and {TOPIC} came up.")
        ok, episodes = consolidate.validate_episodes(
            self._payload(
                row,
                [
                    {"name": SHOP, "kind": "org", "id": None, "alias": None},
                    {"name": TOPIC, "kind": "other", "id": None, "alias": None},
                ],
                SUMMARY_NO_TOPIC,
            ),
            [row],
            self.conn,
        )
        self.assertTrue(ok, "legacy kind token dropped the batch")
        self.assertTrue(self._commit(row, episodes))
        kinds = {
            row["name"]: row["kind"]
            for row in self.conn.execute(
                "SELECT name, kind FROM entities WHERE name IN (?, ?)",
                (SHOP, TOPIC),
            )
        }
        self.assertEqual(kinds[SHOP], "organisation")
        self.assertEqual(kinds[TOPIC], "topic")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM episode_entities").fetchone()[0],
            2,
        )

    def test_anchor_kinds_not_offered_to_model(self) -> None:
        enum = consolidate.EPISODE_JSON_SCHEMA["properties"]["episodes"]["items"][
            "properties"
        ]["entities"]["items"]["properties"]["kind"]["enum"]
        offered = set(enum)
        self.assertEqual(
            offered,
            set(vocabulary.CANONICAL_KINDS) - set(vocabulary.ANCHOR_IDS),
        )
        self.assertTrue(offered.isdisjoint(vocabulary.ANCHOR_IDS))
        self.assertTrue(offered.isdisjoint(vocabulary.LEGACY_ENTITY_KINDS))
        row = self._pending("A note about Person A.")
        ok, _episodes = consolidate.validate_episodes(
            self._payload(
                row,
                [{"name": PERSON, "kind": "self", "id": None, "alias": None}],
                SUMMARY_NO_TOPIC,
            ),
            [row],
            self.conn,
        )
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
