"""A text already captured is not applied again when it is shown again."""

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


class RereadTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7rr_", ignore_cleanup_errors=True)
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
        guards = types.ModuleType("hermes_plugins.zola_workspace.guards")
        guards.evaluate_memory_taint = lambda *args, **kwargs: None
        sys.modules[taint.__name__] = taint
        sys.modules[ranker.__name__] = ranker
        sys.modules[guards.__name__] = guards
        self.session = "s-rr"
        self.provider = ZolaMemoryProvider()
        self.provider.initialize(self.session, hermes_home=str(self.home), platform="tui")
        self._turn_n = 0

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
        outside.clear_shown(self.session)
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
        turn_id = "t-rr-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        if shown is not None:
            outside.record_surfaced(self.session, [shown], turn_id=turn_id)
        after_save.note_turn_end(self.provider, self.session, turn_id, message)
        self.provider.sync_turn(message, reply, session_id=self.session)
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

    def _new_conversation(self) -> None:
        outside.clear_shown(self.session)
        self.provider.shutdown()
        after_save.reset_for_tests()
        self.session = "s-rr-2"
        self.provider = ZolaMemoryProvider()
        self.provider.initialize(self.session, hermes_home=str(self.home), platform="tui")
        self._turn_n = 0

    def _models(self) -> None:
        named = "My son's name is Pell."
        first = "He drives a green Outback."
        second = "He also drives a Ridge."

        def keep(message, previous):
            said = ""
            for line in (named, first, second):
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
            if "green Outback" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "Ridge" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a Ridge"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            if "fixed" in said:
                return {"proposals": [{
                    "who": "",
                    "predicate": "running_state",
                    "what": "Outback",
                    "ended": True,
                }]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)

    def _person(self, name):
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT id FROM entities WHERE name = ? AND kind = 'person' AND status = 'active'",
                (name,),
            ).fetchone()
            return None if row is None else str(row["id"])
        finally:
            conn.close()

    def _vehicle(self, fragment):
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT id FROM entities WHERE kind = 'vehicle' AND status = 'active' AND name LIKE ?",
                ("%" + fragment + "%",),
            ).fetchone()
            return None if row is None else str(row["id"])
        finally:
            conn.close()

    def _running(self):
        conn = store.open_store(self.home)
        try:
            return conn.execute(
                "SELECT subject_id, source_party_id, channel, value_text, record_state, valid_to "
                "FROM claims WHERE predicate = 'running_state'"
            ).fetchall()
        finally:
            conn.close()

    def _shown(self, item_id: str, body: str) -> dict:
        return {
            "source": "sms",
            "id": item_id,
            "body": body,
            "sender_hash": "phonehash-pell-rr",
            "sender_address_hash": "phonehash-pell-rr",
            "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
            "person_name": "Pell",
        }

    def test_a_text_shown_again_does_not_undo_the_correction(self) -> None:
        self._models()
        self._turn("My son's name is Pell.")
        self._turn("He drives a green Outback.", reply="Pell drives a green Outback.")
        self._turn("He also drives a Ridge.", reply="Pell also drives a Ridge.")
        son = self._person("Pell")
        self.assertIsNotNone(son)
        conn = store.open_store(self.home)
        try:
            identity._hold(conn, son)
            identity.add_identifier(
                conn, son, "phone", "phonehash-pell-rr", identity.SOURCE_CAME_FROM
            )
            conn.commit()
        finally:
            conn.close()

        start = "The Outback won't start."
        fixed = "The Outback is fixed."
        self._turn(
            "What's going on with Pell's car?",
            reply="I'll look.",
            shown=self._shown("sms-pell-rr-1", start),
        )
        self._turn(
            "Anything newer on Pell's car?",
            reply="I'll look.",
            shown=self._shown("sms-pell-rr-2", fixed),
        )
        self._turn("That was his other car.", reply="I'll put that with the other car.")

        ridge = self._vehicle("Ridge")
        outback = self._vehicle("Outback")
        before = [
            row for row in self._running()
            if str(row["record_state"]) == "active" and not str(row["valid_to"] or "")
        ]
        self.assertTrue(any(str(row["subject_id"]) == ridge for row in before), before)
        self.assertFalse(any(str(row["subject_id"]) == outback for row in before), before)

        self._new_conversation()
        self._models()
        self._turn(
            "What did that number text me?",
            reply="They texted that it was fixed.",
            shown=self._shown("sms-pell-rr-2", fixed),
        )

        after = self._running()
        open_rows = [
            row for row in after
            if str(row["record_state"]) == "active" and not str(row["valid_to"] or "")
        ]
        moved = [row for row in open_rows if str(row["subject_id"]) == ridge]
        self.assertTrue(moved, after)
        self.assertFalse(
            any(str(row["subject_id"]) == outback for row in open_rows),
            after,
        )
        for row in moved:
            self.assertEqual(str(row["source_party_id"]), son, after)
            self.assertEqual(str(row["channel"]), "text", after)
        for row in after:
            value = str(row["value_text"] or "")
            if value in {start, fixed}:
                self.assertNotEqual(str(row["source_party_id"]), "principal", after)
                self.assertEqual(str(row["channel"]), "text", after)
