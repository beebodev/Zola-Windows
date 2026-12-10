"""P11-T3 behaviour pins: context snapshot and T2 rollback."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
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

import consolidate
import forget
import retrieve
import log as memlog
import store
from agent.memory_manager import build_memory_context_block
from agent.turn_context import compose_user_api_content
from world import claim_engine, stages

PERSON = "Person Alpha"
SUMMARY = "Person Alpha visited Vehicle 1."


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t3pin_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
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


class RollbackPinTests(_Case):
    def test_failed_mid_batch_rolls_back(self) -> None:
        person = consolidate._upsert_entity(self.conn, None, "Person Beta", "person", None)
        vehicle = consolidate._upsert_entity(self.conn, None, "Vehicle 9", "vehicle", None)
        self.conn.commit()
        self.conn.execute(
            "CREATE TRIGGER IF NOT EXISTS p11_t3_fail_second_claim "
            "BEFORE INSERT ON claims "
            "WHEN (SELECT COUNT(*) FROM claims) >= 1 "
            "BEGIN SELECT RAISE(ABORT, 'injected'); END"
        )
        def _spec(ref: str) -> dict:
            return {
                "subject_id": person,
                "predicate": "owns",
                "claim_kind": "relationship",
                "object_kind": "entity",
                "object_entity_id": vehicle,
                "source_party_id": person,
                "channel": "conversation",
                "source_ref": ref,
                "lineage_root": "l1",
                "sensitivity": "ordinary",
                "observed_at": "2026-06-01T00:00:00Z",
            }

        specs = [_spec("ref-a"), _spec("ref-b")]
        raised = False
        with stages.use_harness(("owns",)):
            try:
                claim_engine.write_batch(self.conn, "pin-writer", specs)
            except sqlite3.Error:
                raised = True
        self.assertTrue(raised, "engine must re-raise on injected DB failure")
        claims = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        batches = self.conn.execute("SELECT COUNT(*) FROM claim_batches").fetchone()[0]
        links = self.conn.execute("SELECT COUNT(*) FROM claim_links").fetchone()[0]
        self.assertEqual((claims, batches, links), (0, 0, 0))


class SnapshotPinTests(_Case):
    def _fingerprint(self, label: str, text: str) -> dict:
        digest = hashlib.sha256((text or "").encode("utf-8")).hexdigest()
        return {"section": label, "sha256": digest, "length": len(text or "")}

    def test_context_snapshot_fingerprint(self) -> None:
        query = "What is Person Alpha up to?"
        episodes = retrieve.retrieve_episodes(
            self.conn, query, platform="tui", parent_session_id=""
        )
        fenced = build_memory_context_block(episodes)
        turn1 = compose_user_api_content(query, fenced, "[Time: Mon Jun  9 12:00:00 2026]")
        turn2_replay = compose_user_api_content("follow up", fenced, "")
        tool_names = sorted(["forget_memory", "workspace_status"])
        notebook = "MEMORY static fixture for pin"
        payload = {
            "turn1_user": self._fingerprint("turn1_user", turn1 or ""),
            "turn2_replay_prefix": self._fingerprint(
                "turn2_replay_user_row",
                turn2_replay or "follow up",
            ),
            "notebook_section": self._fingerprint("notebook", notebook),
            "tool_names": tool_names,
        }
        Path(self.home / "pin_snapshot.json").write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
        self.assertGreater(payload["turn1_user"]["length"], len(query))
        self.assertIn("memory-context", turn1 or "")
        self.assertIn(SUMMARY, episodes)