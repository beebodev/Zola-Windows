"""A shown text becomes the sender's fact, never his."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import types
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

import forget
import identity
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save, meaning, outside


class SenderFactTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7snd_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._saved = {}
        for name in list(sys.modules):
            if name == "taint" or name.endswith(".taint") or name == "ranker" or name.endswith(".ranker"):
                self._saved[name] = sys.modules.pop(name)
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        taint.mark_tainted = lambda session_id, task_id=None: None
        ranker = types.ModuleType("hermes_plugins.zola_workspace.ranker")
        ranker._redact = lambda text: text
        sys.modules[taint.__name__] = taint
        sys.modules[ranker.__name__] = ranker
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-snd", hermes_home=str(self.home), platform="tui")
        self._turn_n = 0

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
        outside.clear_shown("s-snd")
        self.provider.shutdown()
        after_save.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        for name, module in self._saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _turn(self, message: str, reply: str = "All right.", shown=None) -> None:
        self._turn_n += 1
        turn_id = "t-snd-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        if shown is not None:
            outside.record_surfaced("s-snd", [shown], turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-snd", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-snd")
        deadline = time.perf_counter() + 4
        while time.perf_counter() < deadline:
            conn = store.open_store(self.home)
            try:
                pending = conn.execute(
                    "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
                ).fetchone()[0]
            finally:
                conn.close()
            if pending == 0:
                return
            time.sleep(0.05)

    def test_a_shown_text_is_the_senders_fact(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        body = "The Outback won't start."
        digest = "phonehash-pell-1"

        def keep(message, previous):
            said = ""
            for line in (named, drove):
                if line in message:
                    said = line
                    break
            if not said:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said and "won't start" not in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")

        conn = store.open_store(self.home)
        try:
            son = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person'",
                ("Pell",),
            ).fetchone()
            self.assertIsNotNone(son)
            identity._hold(conn, son["id"])
            identity.add_identifier(conn, son["id"], "phone", digest, identity.SOURCE_CAME_FROM)
            conn.commit()
            son_id = str(son["id"])
        finally:
            conn.close()

        self._turn(
            "What's going on with Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-1",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )

        conn = store.open_store(self.home)
        try:
            note = conn.execute(
                "SELECT text, source_channel, source_label, in_file FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchone()
            claims = conn.execute(
                "SELECT source_party_id, channel FROM claims "
                "WHERE record_state = 'active' AND predicate = 'running_state'"
            ).fetchall()
        finally:
            conn.close()

        self.assertIsNotNone(note, "the shown text was not kept")
        self.assertEqual(str(note["source_channel"] or ""), "text")
        self.assertEqual(int(note["in_file"] or 0), 0)
        self.assertTrue(claims, "the text did not become a fact")
        for row in claims:
            self.assertNotEqual(str(row["source_party_id"]), "principal")
            self.assertEqual(str(row["source_party_id"]), son_id)
            self.assertEqual(str(row["channel"]), "text")

    def test_a_shown_text_becomes_a_fact_when_the_fact_call_returns_none(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        body = "The Outback won't start."
        digest = "phonehash-pell-empty"

        def keep(message, previous):
            said = ""
            for line in (named, drove):
                if line in message:
                    said = line
                    break
            if not said:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said and "won't start" not in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")
        conn = store.open_store(self.home)
        try:
            son = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person'",
                ("Pell",),
            ).fetchone()
            self.assertIsNotNone(son)
            identity._hold(conn, son["id"])
            identity.add_identifier(conn, son["id"], "phone", digest, identity.SOURCE_CAME_FROM)
            conn.commit()
            son_id = str(son["id"])
        finally:
            conn.close()
        self._turn(
            "What's going on with Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-empty",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        conn = store.open_store(self.home)
        try:
            claims = conn.execute(
                "SELECT source_party_id, channel FROM claims "
                "WHERE record_state = 'active' AND predicate = 'running_state'"
            ).fetchall()
        finally:
            conn.close()
        self.assertTrue(claims, "the shown text did not become a fact")
        for row in claims:
            self.assertEqual(str(row["source_party_id"]), son_id)
            self.assertEqual(str(row["channel"]), "text")

    def test_a_text_with_no_contact_name_is_still_the_senders_fact(self) -> None:
        import phone_ids
        import proactive_store

        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        body = "The Outback won't start."
        kind, canonical = phone_ids.normalize("5550100299")
        digest = phone_ids.hash(canonical) if kind else ""

        def keep(message, previous):
            said = ""
            for line in (named, drove):
                if line in message:
                    said = line
                    break
            if not said:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said and "won't start" not in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")

        pconn = proactive_store.connect(self.home / "proactive" / "proactive.db")
        try:
            proactive_store.set_ticket_override_for_tests(True)
            inserted = proactive_store.ingest_phone_item(
                pconn,
                kind="sms",
                device_id="dev-test",
                provider_id="sms-pell-bare",
                revision=1,
                completeness="complete",
                received_at=datetime.now(timezone.utc),
                sender_raw="5550100299",
                sender_display_name="Pell",
                body=body,
                now=datetime.now(timezone.utc),
            )
            self.assertTrue(inserted.get("ok"), inserted)
        finally:
            proactive_store.set_ticket_override_for_tests(None)
            pconn.close()

        conn = store.open_store(self.home)
        try:
            son = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person'",
                ("Pell",),
            ).fetchone()
            self.assertIsNotNone(son)
            son_id = str(son["id"])
            cars = conn.execute(
                "SELECT id, name FROM entities WHERE kind = 'vehicle' AND status = 'active'"
            ).fetchall()
        finally:
            conn.close()

        self._turn(
            "What did that number text?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-bare",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
            },
        )

        conn = store.open_store(self.home)
        try:
            claims = conn.execute(
                "SELECT subject_id, source_party_id, channel FROM claims "
                "WHERE record_state = 'active' AND predicate = 'running_state'"
            ).fetchall()
            vehicles = conn.execute(
                "SELECT id, name FROM entities WHERE kind = 'vehicle' AND status = 'active'"
            ).fetchall()
        finally:
            conn.close()

        self.assertTrue(claims, "the text did not become a fact")
        self.assertEqual(len(vehicles), len(cars), vehicles)
        for row in claims:
            self.assertEqual(str(row["source_party_id"]), son_id)
            self.assertEqual(str(row["channel"]), "text")
            self.assertEqual(str(row["subject_id"]), str(cars[0]["id"]))
        conn = store.open_store(self.home)
        try:
            note = conn.execute(
                "SELECT source_label FROM notebook_entries WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(note)
        self.assertEqual(str(note["source_label"] or ""), "Pell")

    def test_a_phone_identity_id_still_becomes_the_senders_fact(self) -> None:
        import phone_ids
        import proactive_store

        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        body = "The Outback won't start."
        kind, canonical = phone_ids.normalize("5550100299")
        digest = phone_ids.hash(canonical) if kind else ""
        item_id = proactive_store._phone_identity(
            kind="sms",
            device_id="dev-test",
            provider_id="sms-pell-phone",
            package="",
            notification_key="",
            newest_message_timestamp="",
        )
        self.assertTrue(item_id)
        self.assertIn("\x1f", item_id)

        def keep(message, previous):
            said = ""
            for line in (named, drove):
                if line in message:
                    said = line
                    break
            if not said:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said and "won't start" not in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")

        pconn = proactive_store.connect(self.home / "proactive" / "proactive.db")
        try:
            proactive_store.set_ticket_override_for_tests(True)
            inserted = proactive_store.ingest_phone_item(
                pconn,
                kind="sms",
                device_id="dev-test",
                provider_id="sms-pell-phone",
                revision=1,
                completeness="complete",
                received_at=datetime.now(timezone.utc),
                sender_raw="5550100299",
                sender_display_name="Pell",
                body=body,
                now=datetime.now(timezone.utc),
            )
            self.assertTrue(inserted.get("ok"), inserted)
        finally:
            proactive_store.set_ticket_override_for_tests(None)
            pconn.close()

        conn = store.open_store(self.home)
        try:
            son = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person'",
                ("Pell",),
            ).fetchone()
            self.assertIsNotNone(son)
            son_id = str(son["id"])
        finally:
            conn.close()

        self._turn(
            "What did that number text?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": item_id,
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
            },
        )

        conn = store.open_store(self.home)
        try:
            claims = conn.execute(
                "SELECT source_party_id, channel, source_ref FROM claims "
                "WHERE record_state = 'active' AND predicate = 'running_state'"
            ).fetchall()
        finally:
            conn.close()

        self.assertTrue(claims, "the phone text did not become a fact")
        for row in claims:
            self.assertEqual(str(row["source_party_id"]), son_id)
            self.assertEqual(str(row["channel"]), "text")
            self.assertEqual(str(row["source_ref"]), item_id)

    def test_a_text_that_names_the_vehicle_is_checked_in_those_words(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        body = "The Outback won't start."
        digest = "phonehash-pell-words"

        def keep(message, previous):
            said = ""
            for line in (named, drove):
                if line in message:
                    said = line
                    break
            if not said:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said and "won't start" not in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "The Outback"}]}
            return {"proposals": []}

        def checker(clause, fact, previous):
            if "won't start" in clause and "green" in fact.casefold() and "green" not in clause.casefold():
                return "no"
            return "yes"

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        meaning.set_checker_for_tests(checker)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")

        conn = store.open_store(self.home)
        try:
            son = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person'",
                ("Pell",),
            ).fetchone()
            self.assertIsNotNone(son)
            identity._hold(conn, son["id"])
            identity.add_identifier(conn, son["id"], "phone", digest, identity.SOURCE_CAME_FROM)
            conn.commit()
            son_id = str(son["id"])
        finally:
            conn.close()

        self._turn(
            "What did that number text?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-words",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )

        conn = store.open_store(self.home)
        try:
            claims = conn.execute(
                "SELECT source_party_id, channel FROM claims "
                "WHERE record_state = 'active' AND predicate = 'running_state'"
            ).fetchall()
        finally:
            conn.close()

        self.assertTrue(claims, "the text did not become a fact")
        for row in claims:
            self.assertEqual(str(row["source_party_id"]), son_id)
            self.assertEqual(str(row["channel"]), "text")
