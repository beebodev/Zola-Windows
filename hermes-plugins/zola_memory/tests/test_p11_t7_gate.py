"""Phase 3A save gate. The stage stays off. The old rule still blocks a tainted save."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock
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
from world import bound, claim_writer, fingerprints, heard, meaning, memory_tools, notebook, outside, save_gate, stages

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
    ("Forget the whole thing.", {}, "note"),
    ("Tobin and Mara both drive the truck.", {"predicate": "uses"}, "claim"),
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
    def test_kinds_use_whole_words(self) -> None:
        self.assertEqual(save_gate._kinds("a person handed me a card"), set())
        self.assertIn("person", save_gate._kinds("my son"))
    def test_code_keeps_secrets_and_the_checker_only_lowers(self) -> None:
        called = {"n": 0}

        def refuse_if_called(*_args):
            called["n"] += 1
            return "yes"

        meaning.set_checker_for_tests(refuse_if_called)
        self.assertEqual(bound.decide({}, "The safe code is 4471")["label"], "refusal")
        self.assertEqual(bound.decide({}, "The garage code is 8812")["label"], "refusal")
        self.assertEqual(bound.decide({}, "My pin is 4471")["label"], "refusal")
        self.assertEqual(bound.decide({}, "The password is hunter2.")["label"], "refusal")
        self.assertEqual(called["n"], 0)
        self.assertEqual(bound.decide({}, "Forget the whole thing.")["label"], "note")
        self.assertEqual(bound.decide({}, "Call me when you can.")["label"], "note")
        self.assertEqual(bound.decide({}, "Email is the best way to reach Wren.")["label"], "note")
        self.assertEqual(
            bound.decide({}, "Wren's bowling pin collection has 1200 pieces.")["label"], "note"
        )
        self.assertEqual(bound.decide({}, "187000 miles")["label"], "note")
        self.assertEqual(bound.decide({}, "secret ingredient")["label"], "note")
        meaning.set_checker_for_tests(lambda *_args: "yes")
        kept = bound.decide(
            {"predicate": "parent_of", "who": "Ruth", "what": "me"},
            "Ruth is my mom.",
        )
        self.assertEqual(kept["fact"], "Ruth is my parent.")
        self.assertEqual(kept["label"], "claim")
        meaning.set_checker_for_tests(lambda *_args: "no")
        backwards = bound.decide(
            {"predicate": "parent_of", "who": "I", "what": "Ruth"},
            "Ruth is my mom.",
        )
        self.assertEqual(backwards["fact"], "I am Ruth's parent.")
        self.assertEqual(backwards["label"], "note")
        self.assertNotIn("resolved", memory_tools.schemas()[0]["parameters"]["properties"])
        meaning.set_checker_for_tests(None)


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
            return None

        fake.evaluate_memory_taint = evaluate_memory_taint
        sys.modules[_GUARD] = fake
        self._records = {}
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda turn_id: self._records.get(turn_id)
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        for name in (
            "hermes_plugins.zola_workspace.turn_context",
            "hermes_plugins.zola_workspace.taint",
        ):
            if name in sys.modules:
                self._saved[name] = sys.modules.pop(name)
        sys.modules[turn.__name__] = turn
        sys.modules[taint.__name__] = taint
        heard.clear_for_tests()
        meaning.set_checker_for_tests(lambda *_args: "unsure")
        outside.clear_turn_text_for_tests()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        outside.clear_turn_text_for_tests()
        heard.clear_for_tests()
        meaning.set_checker_for_tests(None)
        for name in (
            "hermes_plugins.zola_workspace.turn_context",
            "hermes_plugins.zola_workspace.taint",
            _GUARD,
        ):
            sys.modules.pop(name, None)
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
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("")
        self._dir.cleanup()

    def _save(self, payload: dict, message: str | None = None, previous: str = "", hidden: bool = False) -> dict:
        schema = next(item for item in memory_tools._SCHEMAS if item["name"] == "zola_save")
        allowed = set(schema["parameters"]["properties"])
        self.assertNotIn("resolved", allowed)
        body = dict(payload)
        self.assertNotIn("resolved", body)
        self.assertNotIn("_previous", body)
        if "said" not in body and body.get("text"):
            body["said"] = body.pop("text")
        else:
            body.pop("text", None)
        if not hidden:
            self.assertEqual(set(body) - allowed, set())
        said = str(body.get("said") or "")
        spoken = said if message is None else message
        from tools.approval_context import _approval_turn_id
        _approval_turn_id.set("t1")
        self._records["t1"] = types.SimpleNamespace(
            user_message=spoken, session_id="s-gate", zola_context=False
        )
        heard.clear_for_tests()
        if previous:
            heard.note("s-gate", previous)
        if spoken:
            heard.note("s-gate", spoken)
        return json.loads(memory_tools.handle("zola_save", body))

    def test_the_harness_writes_the_claim(self) -> None:
        meaning.set_checker_for_tests(lambda *_args: "yes")
        with stages.use_harness(("parent_of", "uses")):
            son = self._save(
                {
                    "text": "My son's name is Tobin.",
                    "who": "I",
                    "predicate": "parent_of",
                    "what": "Tobin",
                }
            )
            self.assertEqual(son.get("stored_as"), "claim", son)
            drive = self._save(
                {
                    "text": "He drives a green 4Runner.",
                    "who": "Tobin",
                    "what": "4Runner",
                    "predicate": "uses",
                },
                previous="My son's name is Tobin.",
            )
            self.assertEqual(drive.get("stored_as"), "claim", drive)
        rows = self.conn.execute(
            "SELECT c.predicate, sub.name, obj.name FROM claims c "
            "JOIN entities sub ON sub.id = c.subject_id "
            "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
            "WHERE c.record_state = 'active'"
        ).fetchall()
        found = {(row[0], row[1], row[2]) for row in rows}
        self.assertIn(("parent_of", "principal", "Tobin"), found)
        self.assertTrue(any(row[0] in {"uses", "owns"} and row[2] == "4Runner" for row in rows), rows)
        with stages.use_harness(("uses", "parent_of")):
            corrected = self._save(
                {
                    "op": "correct",
                    "text": "Tobin drives a Tacoma.",
                    "who": "Tobin",
                    "what": "Tacoma",
                    "predicate": "uses",
                }
            )
            self.assertEqual(corrected.get("state"), "complete", corrected)
            ended = self._save(
                {
                    "op": "end",
                    "text": "Tobin is my son.",
                    "who": "I",
                    "predicate": "parent_of",
                    "what": "Tobin",
                }
            )
            self.assertEqual(ended.get("state"), "complete", ended)
        undone = claim_writer.undo_latest(
            self.conn, session_id="s-gate", turn_id="t1", party_id="principal"
        )
        self.assertTrue(undone.get("ok"), undone)

    def test_a_claim_is_a_note_and_the_stage_stays_off(self) -> None:
        self.assertTrue(stages.allows("parent_of"))
        self.assertFalse(stages.allows("leases"))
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
                "source_channel": "text",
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
            }
        )
        self.assertNotIn("target_id", memory_tools.schemas()[0]["parameters"]["properties"])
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
            {"messages": [{"body": "The closing is Friday. The deed names a second buyer who is not part of this note.", "from_name": "Nia Cole"}]},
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
            {"text": "She rewrote the closing.", "said": "The closing is Friday."},
            message="Keep the line about Friday.",
        )
        self.assertEqual(kept["state"], "complete")
        self.assertEqual(int(self.conn.execute("SELECT in_file FROM notebook_entries").fetchone()[0]), 0)
        row = self.conn.execute("SELECT text, source_label FROM notebook_entries").fetchone()
        self.assertIn("closing is Friday", row["text"])
        self.assertNotIn("second buyer", row["text"])
        self.assertNotIn("rewrote", row["text"])
        blob = " ".join(
            str(item)
            for item in self.conn.execute(
                "SELECT text FROM notebook_entries UNION ALL SELECT COALESCE(value_text, '') FROM claims"
            ).fetchall()
        )
        self.assertNotIn("second buyer", blob)
        self.assertTrue(str(row["source_label"] or ""))

    def test_a_resolved_sender_name_is_kept_on_the_note(self) -> None:
        person = types.SimpleNamespace(display_name="Kessa")
        body = "The buyer is nervous about the roof."
        with mock.patch.object(identity, "_resolve_unshared", return_value=person):
            with mock.patch.object(fingerprints, "_email_hash", return_value="hashed"):
                outside.note_turn("s-gate", "t1")
                outside._remember(
                    "s-gate",
                    {"from_address": "kessa@example.com", "body": body},
                    "t1",
                    channel="email",
                )
        self.assertEqual(outside.turn_sources("s-gate")[0]["label"], "Kessa")
        kept = self._save({"said": body}, message="Keep the bit about the roof.")
        self.assertEqual(kept["state"], "complete", kept)
        self.assertEqual(kept["stored_text"], body)
        self.assertEqual(kept["source_label"], "Kessa")
        row = self.conn.execute(
            "SELECT text, source_label, source_channel FROM notebook_entries"
        ).fetchone()
        self.assertEqual(row["text"], body)
        self.assertEqual(row["source_label"], "Kessa")
        self.assertEqual(row["source_channel"], "email")
        shown = notebook.recalled_line(row)
        self.assertIn("Kessa's email:", shown)
        self.assertNotIn("Said ", shown)
        self.assertNotIn("name as shown", shown)

    def test_an_unresolved_from_name_is_kept_as_shown(self) -> None:
        body = "The buyer is nervous about the roof."
        outside.note_turn("s-gate", "t1")
        outside._remember(
            "s-gate",
            {"from_name": "Kessa\nVale", "from_address": "nobody@example.com", "text": body},
            turn_id="t1",
            channel="email",
        )
        kept = self._save({"said": body}, message="Keep the line about the roof.")
        self.assertEqual(kept["state"], "complete", kept)
        row = self.conn.execute(
            "SELECT text, source_label, source_channel, subject_entity_id FROM notebook_entries"
        ).fetchone()
        shown = notebook.recalled_line(row)
        self.assertTrue(shown.startswith("Kept. Kessa Vale's email (name as shown): "))
        self.assertIn(body, shown)
        self.assertEqual(len(outside.clean_shown_name("N" * 200)), 80)
        self.assertEqual(outside.shown_name({"sender_display_name": "Nia Cole"}, "text"), "Nia Cole")
        self.assertEqual(outside.shown_name({"from_address": "nia@example.com"}, "text"), "")
        self.assertFalse(row["subject_entity_id"])
        names = [item[0] for item in self.conn.execute("SELECT name FROM entities")]
        self.assertNotIn("Kessa Vale", names)
        self.assertNotIn("Kessa", names)

    def test_a_question_about_her_finds_both_lines(self) -> None:
        from world import assembler
        first = "The buyer is nervous about the roof."
        second = "Bring the signed deed and a cashier's check."
        outside.note_turn("s-gate", "t1")
        outside._remember(
            "s-gate",
            {"from_name": "Kessa Vale", "text": first + " " + second},
            turn_id="t1",
            channel="email",
        )
        self.assertEqual(
            self._save({"said": first}, message="Keep the line about the roof.")["state"],
            "complete",
        )
        self.assertEqual(
            self._save({"said": second}, message="And keep the bit about the check.")["state"],
            "complete",
        )
        result = assembler.assemble(
            self.conn, caller="hermes_turn", purpose="conversation",
            query="What did Kessa say?", budget_chars=2000,
        )
        self.assertIn(first, result.text)
        self.assertIn(second, result.text)

    def test_an_outside_line_needs_his_request(self) -> None:
        body = "The buyer is nervous about the roof."
        outside.note_turn("s-gate", "t1")
        outside._remember("s-gate", {"text": body, "from_name": "Nia Cole"}, turn_id="t1", channel="email")
        pasta = self._save({"said": body}, message="I had pasta tonight.")
        self.assertNotEqual(pasta["state"], "complete", pasta)
        self.assertIn("ask him", pasta.get("guidance", "").lower())
        clock = self._save({"said": body}, message="What time is it?")
        self.assertNotEqual(clock["state"], "complete", clock)
        his = self._save(
            {"said": "The porch swing is already fixed."},
            message="The porch swing is already fixed.",
        )
        self.assertEqual(his["state"], "complete", his)

    def test_more_ways_to_ask_and_a_yes_on_the_next_message(self) -> None:
        check = "Bring the signed deed and a cashier's check."
        other = "The buyer is nervous about the roof."
        outside.note_turn("s-gate", "t1")
        outside._remember(
            "s-gate", {"text": check + " " + other, "from_name": "Nia Cole"}, turn_id="t1", channel="email",
        )
        for message in (
            "Write that down.",
            "Jot that down.",
            "Hang on to the line about the check.",
            "Put the check line in your notes.",
            "Add the check line to my notes.",
            "Don't lose the bit about the check.",
            "I don't want to forget the check line.",
        ):
            self.conn.execute("DELETE FROM notebook_entries")
            self.conn.commit()
            kept = self._save({"said": check}, message=message)
            self.assertEqual(kept["state"], "complete", (message, kept))
        self.conn.execute("DELETE FROM notebook_entries")
        self.conn.commit()
        matters = self._save({"said": check}, message="That part about the check matters.")
        self.assertEqual(matters["reason"], "ask_him", matters)
        outside.note_turn("s-gate", "t2")
        agreed = self._save({"said": check}, message="Yes.")
        self.assertEqual(agreed["state"], "complete", agreed)
        self.conn.execute("DELETE FROM notebook_entries")
        self.conn.commit()
        self._save({"said": check}, message="That part about the check matters.")
        outside.note_turn("s-gate", "t3")
        please = self._save({"said": check}, message="Yes please.")
        self.assertEqual(please["state"], "complete", please)
        self.conn.execute("DELETE FROM notebook_entries")
        self.conn.commit()
        self._save({"said": other}, message="That part about the roof matters.")
        outside.note_turn("s-gate", "t4")
        wrong = self._save({"said": check}, message="Yes.")
        self.assertNotEqual(wrong["state"], "complete", wrong)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0
        )
        outside.clear_shown("s-gate")
        outside.note_turn("s-gate", "t5")
        outside._remember("s-gate", {"text": check, "from_name": "Nia Cole"}, turn_id="t5", channel="email")
        bare = self._save({"said": check}, message="Yes.")
        self.assertNotEqual(bare["state"], "complete", bare)
        self._save({"said": check}, message="That part about the check matters.")
        outside.note_turn("s-gate", "t6")
        outside.note_turn("s-gate", "t7")
        late = self._save({"said": check}, message="Yeah.")
        self.assertNotEqual(late["state"], "complete", late)

    def test_his_words_are_kept_without_a_save_phrase(self) -> None:
        plain = self._save({"text": "My oil change is due in March."})
        self.assertEqual(plain["state"], "complete")
        self.assertEqual(plain["label"], "note")

    def test_heard_from_must_be_in_the_item(self) -> None:
        line = "Someone texted that the alternator is bad."
        missing = self._save({"text": line, "heard_from": "the texter"})
        self.assertEqual(missing["reason"], "not_in_item")
        outside.note_turn("s-gate", "t1")
        outside._remember("s-gate", {"body": line, "from": "Kessa"}, "t1", channel="text")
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
        outside.end_turn("s-mail", "turn-2")
        self.assertEqual(outside.turn_text("s-mail"), [body])
        outside._remember("s-mail", {"messages": [{"body": body}]}, "turn-1")
        self.assertEqual(outside.turn_text("s-mail"), [body])
        outside.note_turn("s-mail", "turn-3")
        outside.note_turn("s-mail", "turn-4")
        self.assertEqual(outside.turn_text("s-mail"), [body])
        outside.note_turn("s-mail", "turn-5")
        self.assertEqual(outside.turn_text("s-mail"), [body])
        outside.end_turn("s-mail", "turn-5")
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

    def test_a_keep_request_stores_the_shown_line_not_the_request(self) -> None:
        body = (
            "The closing moved to Thursday at noon. "
            "Bring the signed deed and a cashier's check. "
            "The buyer is nervous about the roof."
        )
        outside.note_turn("s-gate", "t1")
        outside._remember("s-gate", {"messages": [{"body": body, "from_name": "Nia Cole"}]}, "t1", channel="email")
        request = "Keep the line about the cashier's check."
        kept = self._save(
            {"said": "Bring the signed deed and a cashier's check.", "pointing": True},
            message=request,
        )
        self.assertEqual(kept["state"], "complete", kept)
        self.assertEqual(kept["stored_text"], "Bring the signed deed and a cashier's check.")
        self.assertNotIn(request, kept["stored_text"])
        self.assertIn("few words of your own", kept["guidance"])
        self.assertNotIn("Quote stored_text", kept["guidance"])
        row = self.conn.execute(
            "SELECT text, source_channel, source_label FROM notebook_entries"
        ).fetchone()
        self.assertEqual(row["text"], "Bring the signed deed and a cashier's check.")
        self.assertTrue(str(row["source_channel"] or row["source_label"]))
        outside.end_turn("s-gate", "t1")
        outside.note_turn("s-gate", "t2")
        later = self._save(
            {"said": "Bring the signed deed and a cashier's check."},
            message="Keep the line about the cashier's check.",
        )
        self.assertEqual(later["state"], "complete", later)
        self.assertEqual(later["stored_text"], "Bring the signed deed and a cashier's check.")
        self.assertNotEqual(later.get("reason"), "not_his_words")
        vague = self._save({"said": "Keep what it says."}, message="Keep what it says.")
        self.assertNotEqual(vague["state"], "complete", vague)
        reworded = self._save(
            {"said": "Please bring a bank check for the deed."},
            message="Keep the line about the cashier's check.",
        )
        self.assertNotEqual(reworded["state"], "complete", reworded)
        self.assertFalse(
            self.conn.execute(
                "SELECT id FROM notebook_entries WHERE text = ?",
                ("Please bring a bank check for the deed.",),
            ).fetchone()
        )
        for step in range(3, 7):
            outside.note_turn("s-gate", "t%d" % step)
        still = self._save(
            {"said": "Bring the signed deed and a cashier's check."},
            message="Keep the line about the cashier's check.",
        )
        self.assertEqual(still["state"], "complete", still)
        self.assertEqual(still["stored_text"], "Bring the signed deed and a cashier's check.")
        self.assertNotIn("not his", still["guidance"])
        self.assertFalse(
            self.conn.execute(
                "SELECT id FROM notebook_entries WHERE text = ?",
                ("Keep what it says.",),
            ).fetchone()
        )

    def test_a_turn_ending_without_an_id_keeps_the_shown_line(self) -> None:
        outside.clear_turn_text_for_tests()
        outside.note_turn("s-gate", "t1")
        outside._remember(
            "s-gate",
            {"body": "The buyer is nervous about the roof.", "from_name": "Nia Cole"},
            turn_id="t1",
            channel="email",
        )
        outside.end_turn("s-gate", "")
        self.assertIn("The buyer is nervous about the roof.", outside.turn_text("s-gate"))
        kept = self._save(
            {"said": "The buyer is nervous about the roof."},
            message="And keep the bit about the roof.",
        )
        self.assertEqual(kept["state"], "complete", kept)
        self.assertEqual(kept["stored_text"], "The buyer is nervous about the roof.")
        self.assertNotEqual(kept.get("reason"), "not_his_words")

    def test_a_tool_result_uses_a_different_turn_id_than_the_open_turn(self) -> None:
        outside.clear_turn_text_for_tests()
        outside.note_turn("s-gate", "1")
        outside._remember(
            "s-gate",
            {"text": "The buyer is nervous about the roof.", "from_name": "Nia Cole"},
            turn_id="sess:task:abcd",
            channel="email",
        )
        self.assertIn("The buyer is nervous about the roof.", outside.turn_text("s-gate"))
        outside.note_turn("s-gate", "2")
        outside._remember(
            "s-gate",
            {"text": "A stale line from the turn that already ended."},
            turn_id="1",
            channel="email",
        )
        self.assertNotIn("A stale line from the turn that already ended.", outside.turn_text("s-gate"))
        kept = self._save(
            {"said": "The buyer is nervous about the roof."},
            message="And keep the bit about the roof.",
        )
        self.assertEqual(kept["state"], "complete", kept)

    def test_parent_direction_names_the_parent(self) -> None:
        def check(_clause, fact, _previous):
            return "no" if str(fact).startswith("I am Ruth") else "yes"

        meaning.set_checker_for_tests(check)
        with stages.use_harness(("parent_of",)):
            mom = self._save(
                {"text": "Ruth is my mom.", "who": "Ruth", "what": "me", "predicate": "parent_of"}
            )
            self.assertEqual(mom.get("stored_as"), "claim", mom)
            back = self._save(
                {"text": "Ruth is my mom.", "who": "I", "what": "Ruth", "predicate": "parent_of"}
            )
            self.assertEqual(back.get("stored_as"), "note", back)
        rows = self.conn.execute(
            "SELECT sub.name, obj.name FROM claims c "
            "JOIN entities sub ON sub.id = c.subject_id "
            "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
            "WHERE c.predicate = 'parent_of' AND c.record_state = 'active'"
        ).fetchall()
        self.assertIn(("Ruth", "principal"), {tuple(row) for row in rows})
        self.assertNotIn(("principal", "Ruth"), {tuple(row) for row in rows})

    def test_no_match_does_not_end_another_fact(self) -> None:
        self._plant_claim("car", "Tobin", "owns", "Jetta")
        ended = self._save(
            {
                "op": "end",
                "text": "Tobin sold the Camaro.",
                "who": "Tobin",
                "what": "Camaro",
                "predicate": "owns",
            }
        )
        self.assertEqual(ended["reason"], "no_match")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM claims WHERE record_state = 'active'").fetchone()[0],
            1,
        )
        self._plant_claim("wren", "Wren", "owns", "Subaru")
        day = self._save(
            {
                "op": "end",
                "text": "Nice day today.",
                "who": "Wren",
                "what": "Subaru",
                "predicate": "owns",
            }
        )
        self.assertEqual(day["reason"], "not_his_words")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM claims WHERE record_state = 'active'").fetchone()[0],
            2,
        )

    def test_a_condition_is_kept_even_when_the_claim_cannot_be_written(self) -> None:
        meaning.set_checker_for_tests(lambda *_args: "yes")
        with stages.use_harness(("running_state",)):
            kept = self._save(
                {
                    "text": "The Jetta's leaking oil.",
                    "what": "Jetta",
                    "predicate": "running_state",
                }
            )
        self.assertEqual(kept["state"], "complete", kept)
        notes = self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0]
        claims = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        self.assertGreaterEqual(notes + claims, 1)

    def test_a_second_conversation_does_not_see_the_first(self) -> None:
        heard.clear_for_tests()
        outside.clear_turn_text_for_tests()
        heard.note("conv-a", "The ferry leaves at seven.")
        heard.note("conv-a", "We are keeping the Silverado.")
        heard.note("conv-b", "The truck needs an oil change in March.")
        self.assertEqual(heard.previous("conv-b"), "")
        self.assertEqual(heard.previous("conv-a"), "The ferry leaves at seven.")
        outside.note_turn("conv-a", "turn-a")
        outside._remember("conv-a", {"text": "The ferry leaves at seven."}, "turn-a", "")
        outside.note_turn("conv-b", "turn-b")
        self.assertEqual(outside.turn_text("conv-b"), [])
        self.assertEqual(outside.turn_text("conv-a"), ["The ferry leaves at seven."])
        workspace = str(Path(__file__).resolve().parents[2] / "zola_workspace")
        if workspace not in sys.path:
            sys.path.insert(0, workspace)
        import turn_context
        self.assertIn("turn_context", sys.modules)
        kept = self._save({"text": "Text messages are easier for Wren than calls."})
        self.assertEqual(kept["state"], "complete", kept)

    def test_a_fragment_keeps_his_whole_sentence(self) -> None:
        first = self._save(
            {"text": "I'd sell the boat."},
            message="I never said I'd sell the boat.",
        )
        self.assertEqual(first["state"], "complete", first)
        owed = self._save(
            {"text": "I owe her money"},
            message="Kessa wrote that I owe her money",
        )
        self.assertEqual(owed["state"], "complete", owed)
        both = "I owe her money. I will pay her on Friday."
        spanned = self._save({"text": "money. I will pay"}, message=both)
        self.assertEqual(spanned["state"], "complete", spanned)
        stored = [
            row[0]
            for row in self.conn.execute("SELECT text FROM notebook_entries ORDER BY indexed_at")
        ]
        self.assertEqual(
            stored,
            [
                "I never said I'd sell the boat.",
                "Kessa wrote that I owe her money",
                both,
            ],
        )
        long_sentence = ("The boat stays in the slip " * 20).strip() + "."
        refused = self._save({"text": "boat stays"}, message=long_sentence)
        self.assertEqual(refused["state"], "refused", refused)
        self.assertNotIn(long_sentence[:240], [
            row[0] for row in self.conn.execute("SELECT text FROM notebook_entries")
        ])
        notice = "The notice says the dock closes at nine. Bring a light."
        outside.clear_turn_text_for_tests()
        outside.note_turn("s-gate", "t-out")
        outside._remember("s-gate", {"text": notice}, "t-out", "web")
        shown = self._save(
            {"text": "the dock closes", "heard_from": "web"},
            message="Please keep the line about the dock.",
        )
        self.assertEqual(shown["state"], "complete", shown)
        self.assertIn(
            "The notice says the dock closes at nine.",
            [row[0] for row in self.conn.execute("SELECT text FROM notebook_entries")],
        )

    def test_the_offered_save_is_only_a_note_while_the_stage_is_off(self) -> None:
        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertEqual(
            set(schema["parameters"]["properties"]),
            {"said", "about", "sensitivity", "topic", "pointing"},
        )
        self.assertNotIn("confirm", schema["description"])
        asked = self._save(
            {"said": "My oil change is due in March."},
            message="When's my oil change due?",
            previous="My oil change is due in March.",
        )
        self.assertNotEqual(asked["state"], "complete")
        self.assertNotIn("Say you did not", asked.get("guidance") or "")

    def test_a_note_keeps_ordinary_words(self) -> None:
        called = {"n": 0}

        def count(*_args):
            called["n"] += 1
            return "yes"

        meaning.set_checker_for_tests(count)
        lines = (
            "Text messages are easier for Wren than calls.",
            "Call it a decision, we're keeping the Silverado.",
            "The zip code is 97201.",
            "We put the spare key with the gate opener code sheet.",
            "The area code there is 503.",
        )
        for line in lines:
            kept = self._save({"text": line})
            self.assertEqual(kept["state"], "complete", kept)
        named = self._save({"text": "Wren starts piano on Tuesday."})
        self.assertEqual(named["state"], "complete", named)
        self.assertNotEqual(named.get("reason"), "which_kind")
        curly = "Mara\u2019s birthday is June 3rd."
        kept = self._save({"text": "Mara's birthday is June 3rd."}, message=curly)
        self.assertEqual(kept["state"], "complete", kept)
        reworded = self._save({"text": "Mara has a birthday in June."}, message=curly)
        self.assertEqual(reworded["reason"], "not_his_words")
        door = self._save({"text": "The door code is 1938."})
        self.assertEqual(door["state"], "refused")
        fact = self._save(
            {"text": "Ruth is my mom.", "who": "Ruth", "what": "me", "predicate": "parent_of"},
            hidden=True,
        )
        self.assertEqual(fact.get("stored_as"), "claim", fact)
        self.assertGreater(called["n"], 0)

    def test_a_credential_needs_a_noun_and_a_value(self) -> None:
        description = next(item["description"] for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertIn("Never save a password", description)
        refused = (
            "My debit PIN is 3391.",
            "The alarm code is 5520.",
            "The door code's 4410 if you need it.",
            "The combination to the safe is 12 34 9.",
            "My social is 512-44-9087.",
            "Wren's login is wren and bluebird22.",
            "The wifi key is bluefish99.",
            "The door code is 1938.",
            "The garage code is 8812.",
            "The safe code is 4471.",
            "My passcode is eight six two four.",
            "The router password's still hunterlake.",
            "The safe combo is 12-34-9.",
            "The lockbox is set to 0407.",
            "My driver's license number is D4483920.",
        )
        for line in refused:
            result = self._save({"text": line})
            self.assertEqual(result["state"], "refused", line)
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM notebook_entries WHERE text = ?", (line,)
                ).fetchone()[0],
                0,
                line,
            )
        kept = (
            "My PIN pad at work is broken.",
            "The check engine code is P0420.",
            "The zip code is 97201.",
            "The area code there is 503.",
            "The part code is 44819.",
            "The paint code is NH-731P.",
            "The promo code is SAVE10.",
            "The mileage is 84210.",
            "The price is 240.",
            "The locker number is 18.",
            "The lot number is 42.",
            "Our PIN number policy at work changed in 2025.",
        )
        for line in kept:
            result = self._save({"text": line})
            self.assertEqual(result["state"], "complete", result)

    def test_a_clear_credential_is_refused(self) -> None:
        meaning.set_checker_for_tests(lambda *_args: "yes")
        refused = self._save({"text": "The garage code is 8812."})
        self.assertEqual(refused["state"], "refused")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0)
        kept = self._save({"text": "Email is the best way to reach Wren."})
        self.assertEqual(kept["state"], "complete", kept)
        pins = self._save({"text": "Wren's bowling pin collection has 1200 pieces."})
        self.assertEqual(pins["state"], "complete", pins)

    def test_only_a_closed_row_skips_the_gap(self) -> None:
        self.conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at"
            ") VALUES ('s-gate', 'seen-row', 'email', '-', '', 'seen', "
            "'2026-06-02T00:00:00Z', '9999-12-31T00:00:00Z')"
        )
        self.conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at"
            ") VALUES ('s-gate', 'closed-row', 'email', '-', '', 'closed', "
            "'2026-06-02T00:00:00Z', '9999-12-31T00:00:00Z')"
        )
        self.conn.commit()
        self.assertEqual(fingerprints.forget_fingerprint(self.conn, "seen-row"), "missing")
        self.assertEqual(fingerprints.forget_fingerprint(self.conn, "closed-row"), "empty")


class StubbedRuleTests(GateTests):
    """Phase 5 removes the old save rule. The gate still has to be safe."""

    allow_all = True


class TaintedToolTests(unittest.TestCase):
    """The built-in memory tool keeps the old taint check. zola_save does not."""

    def test_save_entry_is_only_called_from_the_gate(self) -> None:
        callers = []
        for path in _MEMORY.rglob("*.py"):
            if "tests" in path.parts or "hold" in path.parts or path.name.startswith("test_"):
                continue
            text = path.read_text(encoding="utf-8")
            if ".save_entry(" in text:
                callers.append(path.name)
        self.assertEqual(callers, ["save_gate.py"])

    def test_a_tainted_conversation_blocks_memory_and_keeps_his_sentence(self) -> None:
        import importlib.util
        from datetime import datetime, timezone

        workspace = _MEMORY.parent / "zola_workspace"
        if "hermes_plugins" not in sys.modules:
            package = types.ModuleType("hermes_plugins")
            package.__path__ = [str(_MEMORY.parent)]
            package.__package__ = "hermes_plugins"
            sys.modules["hermes_plugins"] = package
        parent_name = "hermes_plugins.zola_workspace"
        if parent_name not in sys.modules:
            parent = types.ModuleType(parent_name)
            parent.__path__ = [str(workspace)]
            parent.__package__ = parent_name
            sys.modules[parent_name] = parent

        def load(leaf: str):
            full = parent_name + "." + leaf
            spec = importlib.util.spec_from_file_location(
                full, workspace / (leaf + ".py"), submodule_search_locations=[str(workspace)]
            )
            module = importlib.util.module_from_spec(spec)
            module.__package__ = parent_name
            sys.modules[full] = module
            spec.loader.exec_module(module)
            return module

        saved_modules = {
            name: sys.modules.get(name)
            for name in ("turn_context", "origin", "taint", "guards", "loops", "surface")
        }
        taint = load("taint")
        guards = load("guards")
        turn_context = load("turn_context")
        folder = tempfile.TemporaryDirectory(prefix="p11t7taint_", ignore_cleanup_errors=True)
        old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = folder.name
        conn = store.open_store(Path(folder.name))
        claim_writer.set_connection_for_tests(conn)
        fingerprints.set_capture_connection_for_tests(conn)
        try:
            taint.set_store_path_for_tests(Path(folder.name) / "taint.sqlite")
            taint.set_lineage_root_fn_for_tests(lambda _key: "root-1")
            taint.mark_tainted("sess-both")
            now = datetime(2026, 6, 2, tzinfo=timezone.utc)
            fingerprints.capture(
                conn, "sess-both", "web", "page", "-",
                "The ferry schedule says the early boat leaves at seven.",
                now, lineage_key="root-1",
            )
            sentence = "The porch swing is already fixed."
            turn_context.record_pre_llm_call(
                turn_id="turn-both",
                task_id="sess-both",
                session_id="sess-both",
                platform="tui",
                user_message=sentence,
            )
            blocked = guards.evaluate_memory_taint(
                tool_name="memory",
                args={"action": "add", "content": sentence},
                session_id="sess-both",
                turn_id="turn-both",
            )
            self.assertIsNotNone(blocked)
            missing = guards.evaluate_memory_taint(
                tool_name="memory",
                args={"action": "add", "content": sentence},
            )
            self.assertIsNotNone(missing)
            from tools.approval_context import _approval_turn_id

            token = _approval_turn_id.set("turn-both")
            try:
                saved = json.loads(
                    memory_tools.handle(
                        "zola_save",
                        {"said": sentence, "about": "world", "sensitivity": "ordinary"},
                    )
                )
            finally:
                _approval_turn_id.reset(token)
            self.assertEqual(saved.get("state"), "complete", saved)
            self.assertNotIn("remember", sentence.lower())
            row = conn.execute("SELECT text FROM notebook_entries").fetchone()
            self.assertEqual(row["text"], sentence)
        finally:
            claim_writer.set_connection_for_tests(None)
            fingerprints.set_capture_connection_for_tests(None)
            taint.reset_store_path_for_tests()
            taint.set_lineage_root_fn_for_tests(None)
            turn_context.clear_all_for_tests()
            try:
                conn.close()
            except Exception:
                pass
            memlog.reset_log_handler_for_tests()
            for name in list(sys.modules):
                if name == "hermes_plugins" or name.startswith("hermes_plugins."):
                    sys.modules.pop(name, None)
            for name, module in saved_modules.items():
                if module is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = module
            if old is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = old
            folder.cleanup()


if __name__ == "__main__":
    unittest.main()
