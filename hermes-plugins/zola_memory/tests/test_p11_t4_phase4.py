"""Phase 4 proofs. Each test names the review item it locks."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import log as memlog
import store
import turn_context
from p11_t4_corpus import ROWS, SOURCES
from world import claim_writer, fingerprints, shadow


class StoredHashTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4p4_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        self.now = datetime.now(timezone.utc)
        for item_id, text in SOURCES.items():
            fingerprints.capture(self.conn, "sess-corpus", "email", item_id, "h", text, self.now)
        shadow.reset_for_tests()
        turn_context.clear_all_for_tests()

    def tearDown(self) -> None:
        shadow.reset_for_tests()
        turn_context.clear_all_for_tests()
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

    def test_stored_hash_agrees_with_text_on_the_corpus(self) -> None:
        for row_id, line, follows, _label in ROWS:
            text = claim_writer.decide(line, [SOURCES[follows]], coverage="present")
            stored = claim_writer.decide_stored(
                self.conn, "sess-corpus", line, coverage="present", now=self.now
            )
            self.assertEqual(stored["label"], text["label"], row_id)
            self.assertEqual(stored["reason"], text["reason"], row_id)

    def test_production_shadow_uses_the_store_not_test_sources(self) -> None:
        shadow.set_store_path_for_tests(str(store.db_path(self.home)))
        turn_context.record_pre_llm_call(
            turn_id="turn-q",
            session_id="sess-corpus",
            task_id="sess-corpus",
            platform="tui",
            user_message="Remember that the puppy has a blue collar.",
        )
        fields = shadow._evaluate("sess-corpus", "turn-q")
        self.assertEqual(fields["writer_decision"], "not_brian")
        self.assertEqual(fields["reason"], "outside")
        self.assertGreater(fields["message_len"], 0)
        self.assertIsNotNone(shadow.load_turn_context())
        self.assertTrue(hasattr(shadow.load_turn_context(), "get_record"))


class SupportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4sup_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        self.person = __import__("identity").propose_entity(self.conn, "Person Gamma", "person")
        self.conn.commit()

    def tearDown(self) -> None:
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

    def _propose(self, message, claims, sources, coverage="present"):
        from world import stages
        import forget
        with stages.use_harness(("running_state",)):
            return claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t1",
                user_message=message,
                claims=claims,
                sources=sources,
                coverage=coverage,
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )

    def test_support_binding(self) -> None:
        injected = {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": "Brian owns Vehicle 1",
        }
        mail = {"text": SOURCES["M2"], "channel": "email", "item_id": "m2", "party_id": self.person}
        refused = self._propose("I left the garage door up", [injected], [mail])
        self.assertEqual(refused["reason"], "unsupported")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        untainted = self._propose("I left the garage door up", [injected], [mail], coverage="none")
        self.assertEqual(untainted["reason"], "unsupported")
        own = {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": "garage door up",
        }
        quoted = {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": "puppy blue collar",
        }
        split = self._propose(
            "I left the garage door up. The puppy has a blue collar.",
            [own, quoted],
            [{"text": SOURCES["M1"], "channel": "email", "item_id": "m1", "party_id": self.person}],
        )
        missing = self._propose(
            "I left the garage door up",
            [{
                "subject_id": self.person,
                "claim_kind": "condition",
                "value_text": "garage door up",
            }],
            [],
        )
        self.assertEqual(missing["reason"], "missing_predicate")
        self.assertEqual(split["status"], "saved")
        stored = self.conn.execute("SELECT sensitivity FROM claims").fetchall()
        self.assertTrue(stored)
        self.assertTrue(all(row[0] == "sensitive" for row in stored))
        parties = [row[0] for row in self.conn.execute("SELECT source_party_id FROM claims ORDER BY value_text")]
        self.assertIn("principal", parties)
        self.assertIn(self.person, parties)
        cited = self.conn.execute(
            "SELECT source_ref FROM claims WHERE source_party_id = ?",
            (self.person,),
        ).fetchone()[0]
        self.assertEqual(cited, "m1")

    def test_brian_batch_of_six_is_not_an_outside_limit(self) -> None:
        claims = [
            {
                "subject_id": self.person,
                "predicate": "running_state",
                "claim_kind": "condition",
                "value_text": "garage door up",
            }
            for _ in range(6)
        ]
        saved = self._propose("I left the garage door up", claims, [])
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 6)

    def test_two_seen_items_make_reported_speech_ambiguous(self) -> None:
        claim = {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": "puppy blue collar",
        }
        sources = [
            {"text": SOURCES["M1"], "channel": "email", "item_id": "m1", "party_id": self.person},
            {"text": SOURCES["T1"], "channel": "text", "item_id": "t1", "party_id": self.person},
        ]
        refused = self._propose("He said the puppy has a blue collar.", [claim], sources)
        self.assertEqual(refused["reason"], "ambiguous_source")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)


class HandlerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4h_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        import identity
        from tools.approval_context import _approval_turn_id
        from world import memory_tools, stages

        self.identity = identity
        self.memory_tools = memory_tools
        self.stages = stages
        self._approval = _approval_turn_id
        self.person = identity.propose_entity(self.conn, "Person Delta", "person")
        identity.add_identifier(self.conn, self.person, "email", "hash-delta", "test")
        self.conn.commit()
        claim_writer.set_connection_for_tests(self.conn)
        self._token = _approval_turn_id.set("turn-h")
        turn_context.clear_all_for_tests()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        self._approval.reset(self._token)
        turn_context.clear_all_for_tests()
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

    def test_handler_ignores_forged_context(self) -> None:
        fingerprints.capture(
            self.conn, "sess-h", "email", "mail-1", "hash-delta", SOURCES["M1"], datetime.now(timezone.utc), "turn-h"
        )
        turn_context.record_pre_llm_call(
            turn_id="turn-h",
            session_id="sess-h",
            task_id="sess-h",
            platform="tui",
            user_message="Remember that the puppy has a blue collar.",
        )
        with self.stages.use_harness(("running_state",)):
            raw = self.memory_tools.handle(
                "zola_save",
                {
                    "op": "propose",
                    "claims": [
                        {
                            "subject_id": self.person,
                            "predicate": "running_state",
                            "claim_kind": "condition",
                            "value_text": "puppy blue collar",
                        }
                    ],
                },
                party_id="principal",
                user_message="I left the garage door up",
                coverage="none",
                sources=[],
                session_id="forged",
                turn_id="forged",
            )
        saved = json.loads(raw)
        self.assertEqual(saved["status"], "saved")
        party = self.conn.execute("SELECT source_party_id FROM claims").fetchone()[0]
        self.assertEqual(party, self.person)
        self.assertNotEqual(party, "principal")

    def test_check9_email(self) -> None:
        fingerprints.capture(
            self.conn, "sess-h", "email", "mail-9", "hash-delta", SOURCES["T1"], datetime.now(timezone.utc), "turn-h"
        )
        turn_context.record_pre_llm_call(
            turn_id="turn-h",
            session_id="sess-h",
            task_id="sess-h",
            platform="tui",
            user_message="The starter on Vehicle 1 is gone.",
        )
        with self.stages.use_harness(("running_state",)):
            raw = self.memory_tools.handle(
                "zola_save",
                {
                    "op": "propose",
                    "claims": [
                        {
                            "subject_id": self.person,
                            "predicate": "running_state",
                            "claim_kind": "condition",
                            "value_text": "starter gone",
                        }
                    ],
                },
            )
        self.assertEqual(json.loads(raw)["status"], "saved")
        party = self.conn.execute("SELECT source_party_id FROM claims").fetchone()[0]
        self.assertEqual(party, self.person)
        self.assertNotEqual(party, "principal")

    def test_two_emails_keep_separate_fingerprints(self) -> None:
        first = {"id": "mail-a", "body": "The puppy has a blue collar."}
        second = {"id": "mail-b", "body": "The starter on Vehicle 1 is gone."}
        fingerprints.set_capture_connection_for_tests(self.conn)
        fingerprints.capture_payload("sess-h", "email", {"emails": [first, second]})
        now = datetime.now(timezone.utc)
        decision = claim_writer.decide_stored(
            self.conn,
            "sess-h",
            "The puppy has a blue collar.",
            coverage="present",
            now=now,
        )
        self.assertEqual(decision["label"], "not_brian")
        self.assertEqual(decision["reason"], "outside")
        rows = self.conn.execute(
            "SELECT item_id FROM fingerprint_seen WHERE session_id = 'sess-h'"
        ).fetchall()
        self.assertEqual(sorted(row["item_id"] for row in rows), ["mail-a", "mail-b"])


class CaptureBoundTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4cap_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        self.conn.close()
        fingerprints.set_capture_home(self.home)
        fingerprints.set_capture_cap_for_tests(1)
        fingerprints.set_capture_hold_for_tests(True)

    def tearDown(self) -> None:
        fingerprints.set_capture_hold_for_tests(False)
        fingerprints.set_capture_cap_for_tests(8)
        fingerprints.set_capture_home(None)
        fingerprints._QUEUES.clear()
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def test_over_cap_is_seen_without_shingles(self) -> None:
        fingerprints.capture_shown("sess-cap", "email", "one", "The puppy has a blue collar.")
        fingerprints.capture_shown("sess-cap", "email", "two", "The starter on Vehicle 1 is gone.")
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT state FROM fingerprint_seen WHERE item_id = 'two'"
            ).fetchone()
            self.assertEqual(row["state"], "seen")
            shingles = conn.execute(
                "SELECT COUNT(*) FROM fingerprint_shingles WHERE item_id = 'two'"
            ).fetchone()[0]
            self.assertEqual(shingles, 0)
            queued = conn.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE item_id = 'one'"
            ).fetchone()[0]
            self.assertEqual(queued, 0)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
