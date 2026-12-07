"""P11-T1 identity characterization.

Recall and forget pins pass on today's code. The three merge tests fail on
today's code because a bare name, a cross-kind name, or a model id joins an
existing entity. They are not edited when that join stops.
"""

from __future__ import annotations

import os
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
import log as memlog
import retrieve
import store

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


if __name__ == "__main__":
    unittest.main()
