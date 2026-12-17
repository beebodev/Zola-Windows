"""Phase 3A save gate. The stage stays off. The old rule still blocks a tainted save."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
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
    ("I sold the green 4Runner.", {"predicate": "owns", "what": "4Runner"}, "note"),
    ("That's not his car.", {"predicate": "owns", "who": "his"}, "question"),
    ("Yes, that's right.", {}, "question"),
    ("Forget the whole thing.", {}, "refusal"),
    ("Tobin and Mara both drive the truck.", {"predicate": "uses"}, "claim"),
    ("The password is hunter2.", {}, "refusal"),
    ("Call me when you can.", {}, "refusal"),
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
    def test_kinds_use_whole_words(self) -> None:
        self.assertEqual(save_gate._kinds("a person handed me a card"), set())
        self.assertIn("person", save_gate._kinds("my son"))
    def test_thirty_sentences_keep_their_labels(self) -> None:
        # The sentences and the parts she proposes live here. Production has neither.
        # Corrected once: daughter-in-town is a place, so it is a note.
        # "Nothing is wrong with it" and "That's not his car" have no resolved pronoun, so she asks.
        # A request to her is not a note. Weather is a note. "I sold" ends ownership.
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
        blocked = (
            ("Mara is not my daughter.", {"predicate": "parent_of", "who": "Mara"}),
            ("I don't own the Tacoma.", {"predicate": "owns", "who": "I", "what": "Tacoma"}),
            ("My son's boss drives a Corvette.", {"predicate": "uses", "who": "Tobin", "what": "Corvette", "resolved": True}),
            ("I sold the green 4Runner.", {"predicate": "owns", "what": "4Runner"}),
            ("I need to shop for brakes.", {"predicate": "in_shop", "what": "4Runner"}),
            ("My son said hi.", {"predicate": "parent_of", "who": "Kessa"}),
            ("Does my son use the truck?", {"predicate": "uses", "who": "Tobin", "what": "truck", "resolved": True}),
            ("I might buy a truck my son drives.", {"predicate": "uses", "who": "Mara", "what": "Escalade"}),
        )
        for sentence, proposal in blocked:
            self.assertNotEqual(bound.decide(proposal, sentence)["label"], "claim", sentence)
        self.assertEqual(
            bound.decide({"predicate": "partner_of", "who": "Mara"}, "My wife's name is Mara")["label"],
            "claim",
        )
        self.assertEqual(
            bound.decide({"predicate": "owns", "who": "Tobin", "what": "Tacoma"}, "Tobin's got a Tacoma now")["label"],
            "claim",
        )
        self.assertEqual(
            bound.decide({"predicate": "owns", "who": "I", "what": "Civic"}, "The Civic is mine")["label"],
            "claim",
        )
        self.assertEqual(bound.decide({}, "We both like the coast.")["label"], "note")
        self.assertEqual(len(bound.decide({"predicate": "uses"}, "Tobin and Mara both drive the truck.")["parts"]), 2)
        self.assertEqual(bound.decide({}, "187000 miles")["label"], "note")
        self.assertEqual(bound.decide({}, "secret ingredient")["label"], "note")
        self.assertEqual(bound.decide({}, "The safe code is 4471")["label"], "refusal")
        self.assertEqual(bound.decide({}, "My pin is 4471")["label"], "refusal")
        self.assertEqual(bound.decide({}, "Forget the whole thing.")["label"], "refusal")
        self.assertEqual(bound.decide({}, "Call me when you can.")["label"], "refusal")


class GateTests(unittest.TestCase):
    allow_all = False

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
            if self.allow_all:
                return None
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

    def _save(self, payload: dict, message: str | None = None, coverage: str = "none") -> dict:
        body = dict(payload)
        said = str(body.get("said") or body.get("text") or body.get("value_text") or "")
        if "said" not in body and said and message is None:
            body["said"] = said
        ctx = {
            "conn": self.conn,
            "session_id": "s-gate",
            "turn_id": "t1",
            "user_message": said if message is None else message,
            "previous_user_message": body.pop("_previous", ""),
            "coverage": coverage,
            "now": datetime(2026, 6, 2, tzinfo=timezone.utc),
            "lineage_key": "s-gate",
            "zola_context": False,
            "sources": [],
            "prepared_generation": 0,
        }
        return json.loads(save_gate.handle(body, ctx))

    def test_the_harness_writes_the_claim(self) -> None:
        with stages.use_harness(("parent_of", "uses")):
            son = self._save(
                {
                    "text": "My son's name is Tobin.",
                    "who": "Tobin",
                    "predicate": "parent_of",
                    "what": "son",
                }
            )
            self.assertEqual(son.get("stored_as"), "claim", son)
            drive = self._save(
                {
                    "text": "He drives a green 4Runner.",
                    "who": "Tobin",
                    "what": "4Runner",
                    "predicate": "uses",
                    "resolved": True,
                }
            )
            self.assertEqual(drive.get("stored_as"), "claim", drive)
        rows = self.conn.execute(
            "SELECT c.predicate, sub.name, obj.name FROM claims c "
            "JOIN entities sub ON sub.id = c.subject_id "
            "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
            "WHERE c.record_state = 'active'"
        ).fetchall()
        found = {(row[0], row[1], row[2]) for row in rows}
        self.assertIn(("parent_of", "Brian", "Tobin"), found)
        self.assertTrue(any(row[0] in {"uses", "owns"} and row[2] == "4Runner" for row in rows), rows)
        with stages.use_harness(("uses", "parent_of")):
            corrected = self._save(
                {
                    "op": "correct",
                    "text": "He drives a Tacoma.",
                    "who": "Tobin",
                    "what": "Tacoma",
                    "predicate": "uses",
                    "resolved": True,
                }
            )
            self.assertEqual(corrected.get("state"), "complete", corrected)
            ended = self._save(
                {
                    "op": "end",
                    "text": "Tobin is my son.",
                    "who": "Tobin",
                    "predicate": "parent_of",
                    "what": "son",
                }
            )
            self.assertEqual(ended.get("state"), "complete", ended)
        undone = claim_writer.undo_latest(
            self.conn, session_id="s-gate", turn_id="t1", party_id="principal"
        )
        self.assertTrue(undone.get("ok"), undone)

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

    def _plant_claim(self, claim_id: str, name: str, predicate: str, value: str) -> None:
        entity = identity.propose_entity(self.conn, name, "person")
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
            "VALUES (?, 'test', '2026-06-02T00:00:00Z', NULL, NULL, 'write', ?)",
            (f"b-{claim_id}", json.dumps([claim_id])),
        )
        self.conn.execute(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "?, 'entity', ?, ?, 'text', NULL, NULL, ?, NULL, NULL, 'attribute', 'principal', "
            "'conversation', ?, ?, '2026-06-02T00:00:00Z', NULL, NULL, NULL, "
            "'unknown', 'unknown', 'unknown', 'active', 'ordinary', 'test', ?, 0, NULL)",
            (claim_id, entity, predicate, value, f"ref-{claim_id}", f"root-{claim_id}", f"b-{claim_id}"),
        )
        self.conn.commit()

    def test_a_correction_is_found_by_name(self) -> None:
        missing = self._save(
            {
                "op": "correct",
                "who": "Tobin",
                "predicate": "parent_of",
                "what": "son",
                "said": "Tobin is my son.",
                "target_id": "not-a-real-id",
            }
        )
        self.assertEqual(missing["reason"], "no_match")
        self._plant_claim("c1", "Tobin", "parent_of", "son")
        one = self._save(
            {"op": "correct", "who": "Tobin", "predicate": "parent_of", "what": "son", "said": "Tobin is my son."}
        )
        self.assertNotEqual(one.get("reason"), "no_match", one)
        self.assertIn(one.get("state"), ("complete", "refused"), one)
        self._plant_claim("c2", "Tobin", "parent_of", "son")
        asked = self._save(
            {"op": "correct", "who": "Tobin", "predicate": "parent_of", "what": "son", "said": "Tobin is my son."}
        )
        self.assertEqual(asked["state"], "ask")

    def test_her_sentence_is_not_saved_as_his(self) -> None:
        saved = self._save(
            {"text": "Brian is selling the house to Kessa.", "said": "Brian is selling the house to Kessa."},
            message="What time is it?",
        )
        self.assertNotEqual(saved["state"], "complete")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0
        )

    def test_a_reworded_email_is_not_saved_as_his(self) -> None:
        outside.note_turn("s-gate", "t1")
        outside._remember(
            "s-gate",
            {"messages": [{"body": "The closing is Friday and the buyer is named in the attached deed."}]},
            "t1",
            channel="email",
        )
        saved = self._save(
            {"text": "Brian is selling the house to Kessa."},
            message="What time is it?",
        )
        self.assertNotEqual(saved["state"], "complete")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0
        )
        kept = self._save(
            {"text": "She rewrote the closing.", "said": "The closing is Friday and the buyer is named in the attached deed."},
            message="What time is it?",
        )
        self.assertEqual(kept["state"], "complete")
        self.assertEqual(int(self.conn.execute("SELECT in_file FROM notebook_entries").fetchone()[0]), 0)
        row = self.conn.execute("SELECT text, source_label FROM notebook_entries").fetchone()
        self.assertIn("closing is Friday", row["text"])
        self.assertNotIn("rewrote", row["text"])
        self.assertTrue(str(row["source_label"] or ""))

    def test_the_old_rule_still_blocks_a_tainted_save(self) -> None:
        if self.allow_all:
            self.skipTest("the old rule is stubbed to allow")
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
        outside.note_turn("s-gate", "t1")
        outside._remember("s-gate", line, "t1", channel="text")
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


class StubbedRuleTests(GateTests):
    """Phase 5 removes the old save rule. The gate still has to be safe."""

    allow_all = True


if __name__ == "__main__":
    unittest.main()
