"""Phase 3A save gate. The stage stays off. The old rule still blocks a tainted save."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import identity
import log as memlog
import store
from world import bound, claim_writer, outside, save_gate, stages

_GUARD = "hermes_plugins.zola_workspace.guards"


class BoundTests(unittest.TestCase):
    def test_thirty_sentences_keep_their_labels(self) -> None:
        self.assertGreaterEqual(len(bound.SENTENCES), 30)
        counts = {"claim": 0, "note": 0, "question": 0, "refusal": 0}
        for sentence, label in bound.SENTENCES:
            got = bound.classify(sentence)
            self.assertEqual(got, label, sentence)
            counts[got] += 1
        self.assertEqual(counts["claim"], 9)
        self.assertEqual(counts["note"], 12)
        self.assertEqual(counts["question"], 6)
        self.assertEqual(counts["refusal"], 5)


class GateTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7gate_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        self._saved = {}
        for name in list(sys.modules):
            if name == "guards" or name.endswith(".guards"):
                self._saved[name] = sys.modules.pop(name)
        fake = types.ModuleType(_GUARD)

        def evaluate_memory_taint(tool, args, session_id="", task_id="", turn_id=""):
            if "BLOCKED" in str((args or {}).get("content") or ""):
                return {
                    "action": "block",
                    "message": "ask for it at the start of a clean conversation",
                }
            return None

        fake.evaluate_memory_taint = evaluate_memory_taint
        sys.modules[_GUARD] = fake
        outside.clear_turn_text_for_tests()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        outside.clear_turn_text_for_tests()
        sys.modules.pop(_GUARD, None)
        sys.modules.update(self._saved)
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

    def _save(self, payload: dict) -> dict:
        return json.loads(save_gate.handle(payload, claim_writer.live_context()))

    def test_a_claim_is_a_note_and_the_stage_stays_off(self) -> None:
        self.assertTrue(all(value is None for value in stages.PREDICATE_STAGE.values()))
        first = self._save({"text": "Tobin is my son.", "subject": "Tobin", "kind": "person"})
        self.assertEqual(first["state"], "complete")
        self.assertEqual(first["stored_as"], "note")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        people = self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        second = self._save({"text": "Tobin is my son.", "subject": "Tobin"})
        self.assertEqual(second["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0], people)
        row = self.conn.execute(
            "SELECT sensitivity FROM notebook_entries WHERE record_state = 'active'"
        ).fetchone()
        self.assertEqual(row["sensitivity"], "personal")

    def test_two_matches_ask_which_one(self) -> None:
        identity.propose_entity(self.conn, "Tobin", "person")
        identity.propose_entity(self.conn, "Tobin", "person")
        self.conn.commit()
        asked = self._save({"text": "Tobin is my son.", "subject": "Tobin"})
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(asked["guidance"], "Which Tobin do you mean?")

    def test_unknown_source_stays_out_of_the_file(self) -> None:
        kept = self._save(
            {
                "text": "An unknown number says the car is ready.",
                "source_label": "an unknown number",
                "channel": "text",
            }
        )
        self.assertEqual(kept["state"], "complete")
        row = self.conn.execute("SELECT in_file, source_label FROM notebook_entries").fetchone()
        self.assertEqual(int(row["in_file"]), 0)
        self.assertEqual(row["source_label"], "an unknown number")
        body = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("unknown number", body)

    def test_the_old_rule_still_blocks_a_tainted_save(self) -> None:
        blocked = self._save({"text": "BLOCKED My son is here.", "subject": "Tobin", "kind": "person"})
        self.assertEqual(blocked["state"], "refused")
        self.assertEqual(blocked["reason"], "save_rule")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0
        )

    def test_heard_from_must_be_in_the_item(self) -> None:
        line = "Someone texted that the alternator is bad."
        missing = self._save({"text": line, "heard_from": "the texter"})
        self.assertEqual(missing["reason"], "not_in_item")
        outside._remember("", line)
        kept = self._save({"text": line, "heard_from": "the texter"})
        self.assertEqual(kept["state"], "complete")
        self.assertEqual(int(self.conn.execute("SELECT in_file FROM notebook_entries").fetchone()[0]), 0)

    def test_shown_text_is_the_message_body_for_this_turn(self) -> None:
        body = "The early ferry leaves at seven and the late boat leaves at nine."
        outside.note_turn("s-mail", "turn-1")
        outside._remember(
            "s-mail",
            {"messages": [{"body": body, "status": "unread"}]},
            "turn-1",
        )
        distilled = "the early ferry leaves at seven and the late boat"
        self.assertTrue(save_gate._in_shown(distilled, outside.turn_text("s-mail")))
        self.assertFalse(save_gate._in_shown("the shop opens Monday morning", outside.turn_text("s-mail")))
        self.assertFalse(save_gate._in_shown("unread", outside.turn_text("s-mail")))
        outside.note_turn("s-mail", "turn-2")
        self.assertEqual(outside.turn_text("s-mail"), [])
        outside._remember("s-mail", {"messages": [{"body": body}]}, "turn-1")
        self.assertEqual(outside.turn_text("s-mail"), [])
        outside.end_turn("s-mail", "turn-2")
        outside.note_turn("s-other", "turn-9")
        outside._remember("s-other", "The spare key is under the mat.", "turn-9")
        outside.clear_shown("s-other")
        self.assertEqual(outside.turn_text("s-other"), [])
        outside.note_turn("s-cap", "turn-c")
        for index in range(20):
            outside._remember("s-cap", "word " * 4000, "turn-c")
        stored = "".join(outside.turn_text("s-cap"))
        self.assertLessEqual(len(stored), outside.TURN_TEXT_CAP)
        self.assertTrue(stored)


if __name__ == "__main__":
    unittest.main()
