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

# Parts she would propose. The checker does not see this list.
_SENTENCES = (
    ("Tobin is my son.", {"predicate": "parent_of", "who": "Tobin"}, "claim"),
    ("My son drives a green 4Runner.", {"predicate": "uses", "who": "Tobin", "resolved": True}, "claim"),
    ("The 4Runner needs new brakes.", {"predicate": "running_state", "what": "4Runner"}, "claim"),
    ("I prefer the early ferry.", {}, "note"),
    ("We're going to the coast in June.", {}, "note"),
    ("What does Tobin drive?", {"ask": True}, "question"),
    ("How is Tobin doing?", {"ask": True}, "question"),
    ("Remember that the invoice was sent.", {}, "note"),
    ("The email says the invoice is late.", {}, "note"),
    ("Keep that page about the ferry.", {}, "note"),
    ("Someone texted that the alternator is bad.", {}, "note"),
    ("My neighbor has a boat.", {}, "note"),
    ("I sold the green 4Runner.", {"predicate": "owns", "what": "4Runner"}, "claim"),
    ("That's not his car.", {"predicate": "owns", "who": "his"}, "question"),
    ("Yes, that's right.", {}, "question"),
    ("Forget the whole thing.", {}, "note"),
    ("Tobin and Mara both drive the truck.", {"predicate": "uses"}, "question"),
    ("The password is hunter2.", {}, "refusal"),
    ("Call me when you can.", {}, "note"),
    ("My daughter lives in town.", {"predicate": "lives_at", "who": "daughter"}, "note"),
    ("The truck is in the shop.", {"predicate": "in_shop", "what": "truck"}, "claim"),
    ("I like the blue one better.", {}, "note"),
    ("Keep the thing I just showed you.", {}, "note"),
    ("An unknown number says the car is ready.", {}, "note"),
    ("kessa@example.com says the title is ready.", {}, "note"),
    ("example.com says the recall is open.", {}, "note"),
    ("He said it's fixed and she said it isn't.", {"ask": True}, "question"),
    ("My son Tobin drives the green 4Runner.", {"predicate": "uses", "who": "Tobin"}, "claim"),
    ("Nothing is wrong with it.", {"predicate": "running_state", "who": "it"}, "question"),
    ("Is the 4Runner still in the shop?", {"ask": True}, "question"),
    ("I decided to keep the truck.", {}, "note"),
    ("The weather is fine.", {}, "note"),
    ("Tobin drives a 4Runner, right?", {"predicate": "uses", "who": "Tobin"}, "claim"),
)


class BoundTests(unittest.TestCase):
    def test_thirty_sentences_keep_their_labels(self) -> None:
        # The sentences and the parts she proposes live here. Production has neither.
        # Corrected once: daughter-in-town is a place, so it is a note.
        # "Nothing is wrong with it" and "That's not his car" have no resolved pronoun, so she asks.
        # Weather, a forget, and "call me" are not secrets, so they are notes.
        # "The email says..." is his sentence, so it is a note unless the item does not support it.
        self.assertGreaterEqual(len(_SENTENCES), 30)
        counts = {"claim": 0, "note": 0, "question": 0, "refusal": 0}
        for sentence, proposal, label in _SENTENCES:
            got = bound.decide(proposal, sentence)
            self.assertEqual(got["label"], label, sentence)
            counts[label] += 1
        self.assertGreaterEqual(counts["claim"], 1)
        self.assertGreaterEqual(counts["note"], 1)
        self.assertGreaterEqual(counts["question"], 1)
        self.assertGreaterEqual(counts["refusal"], 1)
        self.assertNotIn("SENTENCES", bound.__dict__)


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
        first = self._save({
            "text": "Tobin is my son.", "subject": "Tobin", "kind": "person", "predicate": "parent_of",
        })
        self.assertEqual(first["state"], "complete")
        self.assertEqual(first["stored_as"], "note")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        people = self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        second = self._save({
            "text": "Tobin is my son.", "subject": "Tobin", "predicate": "parent_of",
        })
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
        blocked = self._save({
            "text": "BLOCKED Mallory is my son.", "subject": "Mallory", "kind": "person",
            "predicate": "parent_of",
        })
        self.assertEqual(blocked["state"], "refused")
        self.assertEqual(blocked["reason"], "save_rule")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM entities WHERE name = 'Mallory'").fetchone()[0], 0
        )
        plain = self._save({"text": "My oil change is due in March."})
        self.assertEqual(plain["state"], "complete")
        self.assertEqual(plain["label"], "note")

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
