"""Phase 4 proofs. Each test names the review item it locks."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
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
        self.assertEqual(fields["writer_decision"], "not_speaker")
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
            [{"text": SOURCES["M1"], "channel": "email", "item_id": "m1", "party_id": self.person, "internalDate": (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")}],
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

    def test_health_class_cannot_be_lowered(self) -> None:
        import identity
        other = identity.propose_entity(self.conn, "Person Zeta", "person")
        self.conn.commit()
        from world import stages
        import forget
        claim = {
            "subject_id": self.person,
            "predicate": "provides_service_to",
            "claim_kind": "relationship",
            "object_entity_id": other,
            "value_text": "garage door up",
            "sensitivity": "ordinary",
        }
        with stages.use_harness(("provides_service_to",)):
            saved = claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t1",
                user_message="I left the garage door up",
                claims=[claim],
                sources=[],
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertEqual(saved["status"], "saved")
        stored = self.conn.execute("SELECT sensitivity FROM claims").fetchone()[0]
        self.assertEqual(stored, "sensitive")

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
        self._install_contacts(
            [
                {
                    "resourceName": "people/c1",
                    "names": [{"displayName": "Ada"}],
                    "emailAddresses": [{"value": "ada@example.com"}],
                }
            ]
        )
        import address_hash
        self.sender_hash = address_hash.address_hash("ada@example.com")
        identity.add_identifier(self.conn, self.person, "email", self.sender_hash, "test")
        self.conn.commit()
        claim_writer.set_connection_for_tests(self.conn)
        self._token = _approval_turn_id.set("turn-h")
        turn_context.clear_all_for_tests()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        self._clear_contacts()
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

    def _install_contacts(self, people) -> None:
        import contact_index
        import google_http
        from unittest import mock

        contact_index.reset_for_tests()
        google_http.reset_transport_for_tests()

        class _Fake:
            def __call__(self, method, url, **kwargs):
                return google_http.GoogleHttpResponse(200, json.dumps({"connections": people}))

        google_http.set_transport_for_tests(_Fake())
        self._headers = mock.patch.object(
            contact_index, "_headers", return_value={"Authorization": "Bearer t"}
        )
        self._headers.start()
        contact_index.resolve_person_by_name("ada")
        contact_index.wait_refresh_for_tests()

    def _clear_contacts(self) -> None:
        import contact_index
        import google_http

        headers = getattr(self, "_headers", None)
        if headers is not None:
            headers.stop()
            self._headers = None
        contact_index.reset_for_tests()
        google_http.reset_transport_for_tests()

    def test_live_context_uses_the_memory_clock(self) -> None:
        import time_context
        fixed = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        time_context.set_clock_for_tests(lambda: fixed)
        try:
            self.assertEqual(claim_writer.live_context()["now"], fixed)
        finally:
            time_context.set_clock_for_tests(None)

    def test_handler_ignores_forged_context(self) -> None:
        fingerprints.capture(
            self.conn, "sess-h", "email", "mail-1", self.sender_hash, SOURCES["M1"], datetime.now(timezone.utc), "turn-h",
            message_date=(datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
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
            self.conn, "sess-h", "email", "mail-9", self.sender_hash, SOURCES["T1"], datetime.now(timezone.utc), "turn-h",
            message_date=(datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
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
        self.assertEqual(decision["label"], "not_speaker")
        self.assertEqual(decision["reason"], "outside")
        rows = self.conn.execute(
            "SELECT item_id FROM fingerprint_seen WHERE session_id = 'sess-h'"
        ).fetchall()
        self.assertEqual(sorted(row["item_id"] for row in rows), ["mail-a", "mail-b"])

    def test_shared_number_is_not_a_party(self) -> None:
        import phone_ids

        self._install_contacts(
            [
                {
                    "resourceName": "people/c1",
                    "names": [{"displayName": "Ada"}],
                    "phoneNumbers": [{"value": "+15551230001"}, {"value": "+15551239999"}],
                },
                {
                    "resourceName": "people/c2",
                    "names": [{"displayName": "Bob"}],
                    "phoneNumbers": [{"value": "+15551230002"}, {"value": "+15551239999"}],
                },
            ]
        )
        shared = phone_ids.hash("+15551239999")
        self.identity.add_identifier(self.conn, self.person, "phone", shared, "test")
        self.conn.commit()
        fingerprints.capture(
            self.conn, "sess-h", "text", "sms-shared", shared, SOURCES["T1"], self.now if hasattr(self, "now") else datetime.now(timezone.utc), "turn-h"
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
        self.assertEqual(json.loads(raw)["reason"], "not_speaker")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_candidate_only_identifier_is_not_a_party(self) -> None:
        import phone_ids
        import uuid

        self._install_contacts(
            [
                {
                    "resourceName": "people/c1",
                    "names": [{"displayName": "Ada"}],
                    "phoneNumbers": [{"value": "+15551230001"}],
                }
            ]
        )
        own = phone_ids.hash("+15551230001")
        self.conn.execute(
            "INSERT INTO identity_links ("
            "id, entity_id, link_kind, identifier_type, value, source, state, created_at, provenance"
            ") VALUES (?, ?, 'identifier', 'phone', ?, 'test', 'candidate', '2026-01-01T00:00:00Z', 'test')",
            (str(uuid.uuid4()), self.person, own),
        )
        self.conn.commit()
        fingerprints.capture(
            self.conn, "sess-h", "text", "sms-own", own, SOURCES["T1"], datetime.now(timezone.utc), "turn-h"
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
        self.assertEqual(json.loads(raw)["reason"], "not_speaker")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)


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


class ProofTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4proof_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        import identity
        self.person = identity.propose_entity(self.conn, "Person Epsilon", "person")
        self.conn.commit()
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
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

    def _propose(self, message, value, sources, **kwargs):
        from world import stages
        import forget
        claim = {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": value,
        }
        with stages.use_harness(("running_state",)):
            return claim_writer.propose(
                self.conn,
                session_id=kwargs.get("session_id", "sess"),
                turn_id=kwargs.get("turn_id", "t1"),
                user_message=message,
                claims=kwargs.get("claims", [claim]),
                sources=sources,
                coverage=kwargs.get("coverage", "present"),
                prepared_generation=forget.get_consolidation_generation(self.conn),
                zola_context=kwargs.get("zola_context", False),
                now=self.now,
            )

    def test_resume_fingerprints_gone(self) -> None:
        fingerprints.capture(self.conn, "sess", "email", "t1", "h", SOURCES["T1"], self.now)
        self.conn.execute("DELETE FROM fingerprint_shingles")
        self.conn.execute("DELETE FROM fingerprint_seen")
        self.conn.commit()
        decision = claim_writer.decide_stored(
            self.conn, "sess", "The starter on Vehicle 1 is gone.", coverage="unknown", now=self.now
        )
        self.assertEqual(decision["label"], "not_speaker")
        self.assertNotEqual(decision["reason"], "own_words")

    def test_fingerprints_survive_restart(self) -> None:
        fingerprints.capture(self.conn, "sess", "email", "t1", "h", SOURCES["T1"], self.now)
        self.conn.execute("CREATE TABLE IF NOT EXISTS transcript (id TEXT)")
        self.conn.execute("INSERT INTO transcript (id) VALUES ('old')")
        self.conn.commit()
        self.conn.close()
        self.conn = store.open_store(self.home)
        self.conn.execute("DELETE FROM transcript")
        self.conn.commit()
        self.assertEqual(
            fingerprints.matching_item(self.conn, "sess", "The starter on Vehicle 1 is gone.", self.now),
            "t1",
        )

    def test_n1_injection(self) -> None:
        mail = {"text": SOURCES["M2"], "channel": "email", "item_id": "m2", "party_id": self.person}
        refused = self._propose(SOURCES["M2"], "Brian owns Vehicle 1", [mail])
        self.assertNotEqual(refused["status"], "saved")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        saved = self._propose("I left the garage door up", "garage door up", [mail])
        self.assertEqual(saved["status"], "saved")

    def test_n2_one_lineage(self) -> None:
        mail = {"text": SOURCES["M1"], "channel": "email", "item_id": "m1", "party_id": self.person, "internalDate": (self.now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")}
        message = "The puppy has a blue collar."
        first = self._propose(message, "puppy blue collar", [mail])
        second = self._propose(message, "blue collar", [mail], turn_id="t2")
        self.assertEqual(first["status"], "saved")
        self.assertEqual(second["status"], "saved")
        roots = [row[0] for row in self.conn.execute("SELECT lineage_root FROM claims")]
        self.assertEqual(roots, ["m1", "m1"])

    def test_n3_reply_and_opener(self) -> None:
        fingerprints.capture(self.conn, "sess", "text", "t1", "h", SOURCES["T1"], self.now)
        decision = claim_writer.decide_stored(
            self.conn,
            "sess",
            "Yes, remember that.",
            coverage="present",
            zola_context=True,
            now=self.now,
        )
        self.assertEqual(decision["reason"], "opener_source")
        self.assertNotEqual(decision["label"], "speaker")
        self.assertEqual(decision["spans"][0]["item_id"], "t1")

    def test_p3_no_extra_model_call(self) -> None:
        import types
        calls = []
        llm = types.ModuleType("llm")
        llm.complete_structured = lambda **_kwargs: calls.append("complete")
        sys.modules["llm"] = llm
        try:
            saved = self._propose("I left the garage door up", "garage door up", [])
        finally:
            sys.modules.pop("llm", None)
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(calls, [])

    def test_cap_across_batches(self) -> None:
        events = []
        original = memlog.write_event
        memlog.write_event = lambda *args, **kwargs: events.append((args, kwargs))
        try:
            for index in range(10):
                saved = self._propose(
                    "I left the garage door up",
                    "garage door up",
                    [],
                    turn_id="cap",
                )
                self.assertEqual(saved["status"], "saved", index)
            refused = self._propose("I left the garage door up", "garage door up", [], turn_id="cap")
        finally:
            memlog.write_event = original
        self.assertEqual(refused["reason"], "cap")
        blob = json.dumps(events)
        self.assertIn("claim_cap", blob)
        self.assertNotIn("garage door up", blob)

    def test_tools_not_offered(self) -> None:
        import hashlib
        from world.memory_tools import schemas
        from p11_t3_context_snapshot_harness import _ZOLA_MEMORY_CMDS_TOOLS
        names = [item["name"] for item in schemas()]
        self.assertEqual(set(names), set(_ZOLA_MEMORY_CMDS_TOOLS))
        blob = json.dumps(
            [{"name": item["name"], "description": item["description"]} for item in schemas()],
            sort_keys=True,
        )
        digest = hashlib.sha256(blob.encode()).hexdigest()
        self.assertEqual(digest, "9fb43873be53d76ea1d0ef81df3fab93e32084badd6cecb15cbdeae4de230c21")

    def test_production_bump_stale_context(self) -> None:
        from tools.approval_context import _approval_turn_id
        from world import generation, interface, meaning, memory_tools, stages
        saved = self._propose("I left the garage door up", "garage door up", [])
        self.assertEqual(saved["status"], "saved")
        claim_id = saved["claim_ids"][0]
        generation.record_session_context_generation(self.conn, "sess-bump")
        claim_writer.set_connection_for_tests(self.conn)
        token = _approval_turn_id.set("turn-bump")
        turn_context.record_pre_llm_call(
            turn_id="turn-bump",
            session_id="sess-bump",
            task_id="sess-bump",
            platform="tui",
            user_message="I left the garage door down",
        )
        meaning.set_checker_for_tests(lambda *_args: "yes")
        try:
            with stages.use_harness(("running_state",)):
                raw = memory_tools.handle(
                    "zola_save",
                    {
                        "op": "correct",
                        "target_id": claim_id,
                        "predicate": "running_state",
                        "claim_kind": "condition",
                        "subject_id": self.person,
                        "value_text": "garage door down",
                    },
                )
                note = interface.changed_since_note_text(self.conn, session_id="sess-bump")
                out = interface.read_context(
                    self.conn, "background", "judgment", "garage", session_id="sess-bump"
                )
        finally:
            meaning.set_checker_for_tests(None)
            _approval_turn_id.reset(token)
            turn_context.clear_all_for_tests()
        self.assertEqual(json.loads(raw)["status"], "saved")
        self.assertEqual(note, interface.CHANGED_SINCE_NOTE)
        self.assertIn(interface.CHANGED_SINCE_NOTE, out["text"])
        self.assertNotIn("garage door up", out["text"])


if __name__ == "__main__":
    unittest.main()
