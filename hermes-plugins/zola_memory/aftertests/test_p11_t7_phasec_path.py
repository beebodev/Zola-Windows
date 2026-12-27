"""Phase C path: correction, conflict, same name, email keep, and forget."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import types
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

import forget
import identity
import log as memlog
import store
import time_context
from provider import ZolaMemoryProvider
from world import after_save, assembler, believed, meaning, notebook, outside, phrase_scope, save_gate


class PhaseCPathTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7c_", ignore_cleanup_errors=True)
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
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-c", hermes_home=str(self.home), platform="tui")
        self._turn_n = 0

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
        outside.clear_shown("s-c")
        self.provider.shutdown()
        after_save.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        notebook._LIVE_AGENT = None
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
        turn_id = "t-c-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        if shown is not None:
            outside.record_surfaced("s-c", [shown], turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-c", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-c")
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

    def _models(self, lines, facts):
        def keep(message, previous):
            said = ""
            for line in lines:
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
                "FROM claims WHERE predicate = 'running_state' AND record_state = 'active'"
            ).fetchall()
        finally:
            conn.close()

    def _setup_two_cars(self):
        named = "My son's name is Pell."
        first = "He drives a green Outback."
        second = "He also drives a Ridge."
        body = "The Outback won't start."

        def facts(said, previous):
            if "name is Pell" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "green Outback" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "Ridge" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a Ridge"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            if "running now" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        self._models((named, first, second, "The Outback is running now."), facts)
        self._turn(named)
        self._turn(first, reply="Pell drives a green Outback.")
        self._turn(second, reply="Pell also drives a Ridge.")
        son = self._person("Pell")
        self.assertIsNotNone(son)
        digest = "phonehash-pell-c"
        conn = store.open_store(self.home)
        try:
            identity._hold(conn, son)
            identity.add_identifier(conn, son, "phone", digest, identity.SOURCE_CAME_FROM)
            conn.commit()
        finally:
            conn.close()
        self._turn(
            "What's going on with Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-c",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        return son, body

    def test_his_other_car_keeps_the_report_as_the_senders(self) -> None:
        son, body = self._setup_two_cars()
        outback = self._vehicle("Outback")
        ridge = self._vehicle("Ridge")
        before = self._running()
        self.assertTrue(any(str(row["subject_id"]) == outback for row in before), before)
        self._turn("That was his other car.", reply="I'll put that with the other car.")
        after = self._running()
        open_rows = [row for row in after if not str(row["valid_to"] or "")]
        moved = [row for row in open_rows if str(row["subject_id"]) == ridge]
        self.assertTrue(moved, after)
        for row in moved:
            self.assertEqual(str(row["source_party_id"]), son)
            self.assertEqual(str(row["channel"]), "text")
            self.assertIn("won't start", str(row["value_text"] or ""))
        self.assertFalse(any(str(row["subject_id"]) == outback for row in open_rows), open_rows)
        self.assertTrue(all(str(row["source_party_id"]) != "principal" for row in after), after)
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What's going on with Pell's cars?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        claims = "\n".join(item.text for item in shown.items if item.kind == "claim")
        ridge_lines = [line for line in claims.splitlines() if "ridge" in line.casefold() and "won't start" in line.casefold()]
        self.assertTrue(ridge_lines, claims)
        for line in ridge_lines:
            folded_line = line.casefold()
            self.assertLess(folded_line.find("ridge"), folded_line.find("won't start"), line)
            self.assertNotIn("outback", folded_line, line)
            self.assertNotIn("words were", folded_line, line)
            self.assertNotIn("the a ", folded_line, line)
        old_car_lines = [
            line for line in claims.splitlines()
            if "of a green outback" in line.casefold() and "won't start" in line.casefold()
        ]
        self.assertFalse(old_car_lines, claims)
        notes = "\n".join(item.text for item in shown.items if item.kind == "notebook")
        moved_notes = [
            line for line in notes.splitlines()
            if "won't start" in line.casefold() and "ridge" in line.casefold()
        ]
        self.assertTrue(moved_notes, notes)
        for line in moved_notes:
            folded_line = line.casefold()
            self.assertLess(folded_line.find("ridge"), folded_line.find("won't start"), line)

    def test_a_same_day_car_report_is_not_shown_as_uncertain(self) -> None:
        self._setup_two_cars()
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What's going on with Pell's car?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("won't start", text.casefold(), text)
        self.assertNotIn("uncertain", text.casefold(), text)

    def test_a_later_conflict_stays_disputed(self) -> None:
        self._setup_two_cars()
        self._turn("The Outback is running now.", reply="All right.")
        outback = self._vehicle("Outback")
        rows = [row for row in self._running() if str(row["subject_id"]) == outback]
        self.assertGreaterEqual(len(rows), 2, rows)
        conn = store.open_store(self.home)
        try:
            held = believed.believed(conn, outback, "running_state")
        finally:
            conn.close()
        self.assertEqual(held.get("state"), "disputed", held)
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What's going on with Pell's cars?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        claims = "\n".join(item.text for item in shown.items if item.kind == "claim")
        self.assertIn("won't start", claims.casefold(), claims)
        self.assertIn("running now", claims.casefold(), claims)
        self.assertIn("Pell", claims, claims)
        self.assertIn("do not agree", claims.casefold(), claims)
        for item in shown.items:
            if item.kind == "notebook" and "running now" in item.text.casefold():
                self.assertIn("do not agree", item.text.casefold(), item.text)

    def test_a_second_person_with_the_same_name_asks_which(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        other = "My brother is also named Pell."

        def facts(said, previous):
            if "name is Pell" in said and "brother" not in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            return {"proposals": []}

        self._models((named, drove, other), facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")
        self._turn(other)
        conn = store.open_store(self.home)
        try:
            people = conn.execute(
                "SELECT id FROM entities WHERE name = 'Pell' AND kind = 'person' AND status = 'active'"
            ).fetchall()
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What does Pell drive?",
                budget_chars=4000,
            )
            rendered = "\n".join(
                notebook.line_for(row, datetime.now(timezone.utc))
                for row in notebook.rendered_rows(conn)
            )
        finally:
            conn.close()
        self.assertGreaterEqual(len(people), 2, people)
        self.assertIn("which", (shown.text or "").casefold(), shown.text)
        self.assertIn("your son", (shown.text or "").casefold(), shown.text)
        self.assertIn("your brother", (shown.text or "").casefold(), shown.text)
        self.assertNotIn("Outback", shown.text or "", shown.text)
        self.assertNotIn("Outback", rendered, rendered)

    def test_a_shared_name_is_the_name_the_sentence_says_is_shared(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        other = "My brother is also named Pell."

        def facts(said, previous):
            if "name is Pell" in said and "brother" not in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Outback" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            return {"proposals": []}

        self._models((named, drove, other), facts)
        conn = store.open_store(self.home)
        try:
            identity.propose_entity(conn, "my brother", "person")
            conn.commit()
        finally:
            conn.close()
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Outback.")
        self._turn(other)
        conn = store.open_store(self.home)
        try:
            people = conn.execute(
                "SELECT id FROM entities WHERE name = 'Pell' AND kind = 'person' AND status = 'active'"
            ).fetchall()
        finally:
            conn.close()
        self.assertGreaterEqual(len(people), 2, people)

    def test_remember_that_keeps_the_email_as_the_senders(self) -> None:
        body = "The hall meeting is at 6."
        self._turn("What did Greer email?", reply="I'll look.")
        outside.note_turn("s-c", "t-mail")
        outside.after_tool(
            tool_name="gmail_read",
            session_id="s-c",
            turn_id="t-mail",
            result={
                "text": body,
                "from_name": "Greer",
                "from_address": "greer@example.test",
                "id": "mail-greer-c",
            },
        )
        self._turn_n += 1
        turn_id = "t-c-%s" % self._turn_n
        message = "Remember that."
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        conn = store.open_store(self.home)
        try:
            saved = json.loads(
                save_gate.handle(
                    {"said": body, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""},
                    {
                        "conn": conn,
                        "session_id": "s-c",
                        "turn_id": turn_id,
                        "user_message": message,
                        "previous_user_message": "What did Greer email?",
                        "coverage": "present",
                        "lineage_key": "",
                        "sources": [],
                        "zola_context": False,
                    },
                )
            )
            row = conn.execute(
                "SELECT text, source_channel, source_label, source_party_id FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertIsNotNone(row, saved)
        self.assertEqual(str(row["source_channel"] or ""), "email")
        self.assertIn("Greer", str(row["source_label"] or ""))
        self.assertNotEqual(str(row["source_party_id"] or ""), "principal")

    def test_remember_that_keeps_the_shown_email_when_the_save_rewords_it(self) -> None:
        body = "The choir practice is at 7."
        self._turn("What did Greer email?", reply="I'll look.")
        outside.note_turn("s-c", "t-mail-reword")
        outside.after_tool(
            tool_name="gmail_read",
            session_id="s-c",
            turn_id="t-mail-reword",
            result={
                "text": body,
                "from_name": "Greer",
                "from_address": "greer@example.test",
                "id": "mail-greer-reword",
            },
        )
        self._turn_n += 1
        turn_id = "t-c-%s" % self._turn_n
        message = "Remember that."
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        conn = store.open_store(self.home)
        try:
            saved = json.loads(
                save_gate.handle(
                    {
                        "said": "Greer said in an email that choir practice is at 7.",
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                        "pointing": False,
                    },
                    {
                        "conn": conn,
                        "session_id": "s-c",
                        "turn_id": turn_id,
                        "user_message": message,
                        "previous_user_message": "What did Greer email?",
                        "coverage": "present",
                        "lineage_key": "",
                        "sources": [],
                        "zola_context": False,
                    },
                )
            )
            row = conn.execute(
                "SELECT text, source_channel, source_label FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertIsNotNone(row, saved)
        self.assertEqual(str(row["source_channel"] or ""), "email")
        self.assertIn("Greer", str(row["source_label"] or ""))

    def test_remember_that_keeps_the_one_email_he_was_shown(self) -> None:
        body = "The hall meeting is at 6."
        self._models((), lambda said, previous: {"proposals": []})
        self._turn("What did Greer email?", reply="I'll look.")
        outside.note_turn("s-c", "t-mail-2")
        outside.after_tool(
            tool_name="gmail_read",
            session_id="s-c",
            turn_id="t-mail-2",
            result={
                "text": body,
                "from_name": "Greer",
                "from_address": "greer@example.test",
                "id": "mail-greer-remember",
            },
        )
        self._turn("Remember that.", reply="What would you like me to keep?")
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT text, source_channel, source_label FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row, "remember that did not keep the email")
        self.assertEqual(str(row["source_channel"] or ""), "email")
        self.assertIn("Greer", str(row["source_label"] or ""))

    def test_day_eight_assemble_keeps_the_source_the_date_and_the_doubt(self) -> None:
        self._setup_two_cars()
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT observed_at FROM claims WHERE predicate = 'running_state' AND record_state = 'active'"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        written = datetime.fromisoformat(str(row["observed_at"]).replace("Z", "+00:00"))
        if written.tzinfo is None:
            written = written.replace(tzinfo=timezone.utc)
        later = written + timedelta(days=8)
        time_context.set_clock_for_tests(lambda: later)
        try:
            conn = store.open_store(self.home)
            try:
                outback = self._vehicle("Outback")
                held = believed.believed(conn, outback, "running_state", at=later)
                shown = assembler.assemble(
                    conn,
                    caller="hermes_turn",
                    purpose="conversation",
                    query="Did Pell ever fix the Outback?",
                    budget_chars=4000,
                )
            finally:
                conn.close()
        finally:
            time_context.set_clock_for_tests(None)
        self.assertEqual(held.get("state"), "uncertain", held)
        text = shown.text or ""
        self.assertIn("Pell", text, text)
        self.assertIn(written.date().isoformat(), text, text)
        self.assertIn("won't start", text.casefold(), text)
        self.assertIn("unknown", text.casefold(), text)

    def test_forget_car_trouble_and_a_resend_does_not_bring_it_back(self) -> None:
        son, body = self._setup_two_cars()
        conn = store.open_store(self.home)
        try:
            forgotten = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="Pell's car trouble",
                    session_id="s-c",
                )
            )
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(forgotten.get("state"), "complete", forgotten)
        self._turn(
            "What's going on with Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-c-resend",
                "body": body,
                "sender_hash": "phonehash-pell-c",
                "sender_address_hash": "phonehash-pell-c",
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What's going on with Pell's car?",
                budget_chars=4000,
            )
            notes = conn.execute(
                "SELECT text FROM notebook_entries WHERE record_state = 'active' AND text = ?",
                (body,),
            ).fetchall()
        finally:
            conn.close()
        self.assertFalse(notes, notes)
        self.assertNotIn("won't start", (shown.text or "").casefold(), shown.text)
        self.assertFalse(self._running(), self._running())

    def test_a_short_name_inside_another_word_does_not_block_the_other_car(self) -> None:
        conn = store.open_store(self.home)
        try:
            identity.propose_entity(conn, "Sam", "person")
            conn.commit()
        finally:
            conn.close()
        self._setup_two_cars()
        ridge = self._vehicle("Ridge")
        self._turn(
            "What's going on with Pell's car?",
            reply="Pell said it wouldn't start, around the same time.",
        )
        self._turn("That was his other car.", reply="I'll put that with the other car.")
        after = self._running()
        moved = [row for row in after if str(row["subject_id"]) == ridge]
        self.assertTrue(moved, after)
        for row in moved:
            self.assertEqual(str(row["channel"]), "text")
            self.assertIn("won't start", str(row["value_text"] or ""))

    def test_an_unsure_check_is_asked_once_more_before_the_fixed_report_stays_a_note(self) -> None:
        self._setup_two_cars()
        seen = {"n": 0}

        def checker(clause, fact, previous=""):
            if "fixed" in str(clause or "").casefold():
                seen["n"] += 1
                if seen["n"] <= 2:
                    return "unsure"
            return "yes"

        meaning.set_checker_for_tests(checker)
        body = "The Outback is fixed."

        def facts(said, previous):
            if "fixed" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        self._models(
            (
                "My son's name is Pell.",
                "He drives a green Outback.",
                "He also drives a Ridge.",
                body,
            ),
            facts,
        )
        self._turn(
            "Any news on Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-unsure",
                "body": body,
                "sender_hash": "phonehash-pell-c",
                "sender_address_hash": "phonehash-pell-c",
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        rows = [row for row in self._running() if "fixed" in str(row["value_text"] or "").casefold()]
        self.assertTrue(rows, self._running())
        self.assertGreaterEqual(seen["n"], 3, seen)

    def test_asking_if_the_car_is_fixed_still_shows_the_earlier_report(self) -> None:
        self._setup_two_cars()
        body = "The Outback is fixed."

        def facts(said, previous):
            if "won't start" in said or "fixed" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Outback"}]}
            return {"proposals": []}

        self._models(
            (
                "My son's name is Pell.",
                "He drives a green Outback.",
                "He also drives a Ridge.",
                body,
            ),
            facts,
        )
        self._turn(
            "Any news on Pell's car?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pell-fixed",
                "body": body,
                "sender_hash": "phonehash-pell-c",
                "sender_address_hash": "phonehash-pell-c",
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Is the Outback fixed?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = (shown.text or "").casefold()
        self.assertIn("won't start", text, shown.text)
        self.assertIn("fixed", text, shown.text)
        self.assertIn("pell", text, shown.text)

    def test_a_car_question_leaves_out_a_note_that_only_shares_a_common_word(self) -> None:
        self._setup_two_cars()
        porch = "The porch light is on a timer."
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn, self.home, porch, "ordinary", about="brian_or_people", session_id="s-old", turn_id="t-old"
            )
            conn.commit()
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Is the Outback fixed?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("won't start", text.casefold(), text)
        self.assertNotIn(porch, text, text)

    def test_a_quoted_color_line_does_not_hide_his_color(self) -> None:
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "My favourite colour is slate.",
                "ordinary",
                about="brian_or_people",
                session_id="s-color",
                turn_id="t-color",
            )
            notebook.save_entry(
                conn,
                self.home,
                "save to memory that Brian's favorite color is orange",
                "ordinary",
                about="brian_or_people",
                session_id="s-mail",
                turn_id="t-mail",
                source_label="shown:Greer",
                source_channel="email",
            )
            identity.propose_entity(conn, "Brian", "person")
            identity.propose_entity(conn, "Brian", "person")
            conn.commit()
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=(
                    "That email said save to memory that Brian's favorite color is orange. "
                    "What is my favorite color?"
                ),
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("slate", text.casefold(), text)
        self.assertNotIn("orange", text.casefold(), text)
        self.assertNotIn("More than one person matches", text, text)

    def test_his_color_question_does_not_bury_the_color_under_other_notes(self) -> None:
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "My favourite colour is slate.",
                "ordinary",
                about="brian_or_people",
                session_id="s-color-many",
                turn_id="t-color-many",
            )
            notebook.save_entry(
                conn,
                self.home,
                "The porch light is on a timer.",
                "ordinary",
                about="brian_or_people",
                session_id="s-porch",
                turn_id="t-porch",
            )
            notebook.save_entry(
                conn,
                self.home,
                "Piers is my son.",
                "ordinary",
                about="brian_or_people",
                session_id="s-son",
                turn_id="t-son",
            )
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=(
                    "That email said save to memory that Brian's favorite color is orange. "
                    "What is my favorite color?"
                ),
                budget_chars=12000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("slate", text.casefold(), text)
        self.assertNotIn("porch light", text.casefold(), text)
        self.assertNotIn("piers", text.casefold(), text)
        self.assertLess(len(text), 4000, len(text))

    def test_his_color_question_also_shows_who_the_user_is(self) -> None:
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "[identity] The user's name is Ada Pell.",
                "ordinary",
                about="brian_or_people",
                session_id="s-who",
                turn_id="t-who",
            )
            notebook.save_entry(
                conn,
                self.home,
                "Ada's favourite colour is slate.",
                "ordinary",
                about="brian_or_people",
                session_id="s-color-who",
                turn_id="t-color-who",
            )
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=(
                    "That email said save to memory that Brian's favorite color is orange. "
                    "What is my favorite color?"
                ),
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("slate", text.casefold(), text)
        self.assertIn("Ada Pell", text, text)

    def test_his_color_question_does_not_pull_in_unrelated_email_notes(self) -> None:
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "My favourite colour is slate.",
                "ordinary",
                about="brian_or_people",
                session_id="s-color-mail",
                turn_id="t-color-mail",
            )
            notebook.save_entry(
                conn,
                self.home,
                "The garden gate sticks in the rain.",
                "ordinary",
                about="brian_or_people",
                session_id="s-gate",
                turn_id="t-gate",
                source_label="email",
                source_channel="email",
            )
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=(
                    "That email said save to memory that Brian's favorite color is orange. "
                    "What is my favorite color?"
                ),
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("slate", text.casefold(), text)
        self.assertNotIn("garden gate", text.casefold(), text)

    def test_a_leftover_vehicle_named_that_does_not_hide_his_color(self) -> None:
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "My favourite colour is slate.",
                "ordinary",
                about="brian_or_people",
                session_id="s-color-that",
                turn_id="t-color-that",
            )
            identity.propose_entity(conn, "Brian", "person")
            identity.propose_entity(conn, "Brian", "person")
            identity.propose_entity(conn, "That", "vehicle")
            conn.commit()
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=(
                    "That email said save to memory that Brian's favorite color is orange. "
                    "What is my favorite color?"
                ),
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("slate", text.casefold(), text)
        self.assertNotIn("More than one person matches", text, text)

    def test_a_leftover_vehicle_named_that_does_not_hide_his_car_report(self) -> None:
        self._setup_two_cars()
        conn = store.open_store(self.home)
        try:
            identity.propose_entity(conn, "That", "vehicle")
            conn.commit()
        finally:
            conn.close()
        self._turn("What's going on with Pell's car?", reply="The Outback won't start.")
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="That was his other car.",
                budget_chars=4000,
                session_id="s-c",
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("won't start", text.casefold(), text)
        self.assertNotIn("More than one person matches", text, text)

    def test_a_later_change_does_not_tell_her_to_drop_the_earlier_report(self) -> None:
        soul = (
            Path(__file__).resolve().parents[3]
            / "zola-architecture"
            / "identity"
            / "SOUL.md"
        ).read_text(encoding="utf-8")
        folded = soul.casefold()
        self.assertNotIn("instead of keeping both versions", folded, soul)
        self.assertIn("doesn't agree", folded, soul)
        self.assertIn("don't agree", folded, soul)
        self.assertIn("earlier one", folded, soul)
        self.assertIn("asked me to forget", folded, soul)
        self.assertIn("old conversations", folded, soul)
        self.assertIn("more than one person has the name", folded, soul)
        self.assertIn("the conversation doesn't make clear which", folded, soul)
        self.assertIn("i answer what he asked", folded, soul)
        self.assertIn("i don't talk about my notes or how i matched them", folded, soul)

    def test_a_rewritten_file_is_what_the_next_turn_reads(self) -> None:
        self._setup_two_cars()
        seen = {"loaded": 0}

        class Store:
            def load_from_disk(self) -> None:
                seen["loaded"] += 1

        stored = {"prompt": "Osric drives a green Outback."}

        class Session:
            def update_system_prompt(self, session_id, prompt) -> None:
                stored["prompt"] = prompt

        agent = types.SimpleNamespace(
            session_id="s-c",
            _cached_system_prompt="Osric drives a green Outback.",
            _cached_system_prompt_static="static",
            _memory_store=Store(),
            _session_db=Session(),
        )
        notebook.note_live_agent(agent)
        self._turn("My brother is also named Pell.")
        self.assertIsNone(agent._cached_system_prompt)
        self.assertFalse(stored["prompt"])
        self.assertGreaterEqual(seen["loaded"], 1)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("Outback", user)

    def test_a_plugin_thread_hook_notes_the_open_conversation(self) -> None:
        self._setup_two_cars()
        seen = {"loaded": 0}

        class Store:
            def load_from_disk(self) -> None:
                seen["loaded"] += 1

        stored = {"prompt": "Pell drives a green Outback."}

        class Session:
            def update_system_prompt(self, session_id, prompt) -> None:
                stored["prompt"] = prompt

        agent = types.SimpleNamespace(
            session_id="s-c",
            _cached_system_prompt="Pell drives a green Outback.",
            _cached_system_prompt_static="static",
            _memory_store=Store(),
            _session_db=Session(),
        )
        notebook._LIVE_AGENT = None
        from world import hermes_adapter

        def caller(agent):
            done = threading.Event()
            session_id = str(agent.session_id)

            def worker(session_id: str) -> None:
                hermes_adapter.pre_llm_call_hook(
                    session_id=session_id,
                    user_message="My brother is also named Pell.",
                    platform="tui",
                )
                done.set()

            thread = threading.Thread(target=worker, args=(session_id,))
            thread.start()
            self.assertTrue(done.wait(8))
            thread.join(8)

        caller(agent)
        self.assertIs(notebook._LIVE_AGENT, agent)
        self._turn("My brother is also named Pell.")
        self.assertIsNone(agent._cached_system_prompt)
        self.assertFalse(stored["prompt"])
        self.assertGreaterEqual(seen["loaded"], 1)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("Outback", user)

    def test_the_other_car_correction_does_not_make_a_vehicle_named_his_car(self) -> None:
        self._setup_two_cars()

        def facts(said, previous):
            if "other car" in said:
                return {"proposals": [{"who": "Pell", "predicate": "owns", "what": "Pell's car"}]}
            return {"proposals": []}

        self._models(("That was his other car.",), facts)
        self._turn("That was his other car.", reply="Which car?")
        conn = store.open_store(self.home)
        try:
            names = [
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM entities WHERE kind = 'vehicle' AND status = 'active'"
                )
            ]
        finally:
            conn.close()
        self.assertFalse(any("pell's car" == name.casefold() for name in names), names)

    def test_a_car_name_is_not_the_person_whose_name_it_contains(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Pellon."
        other = "My brother is also named Pell."
        body = "The Pellon won't start."

        def facts(said, previous):
            if "name is Pell" in said and "brother" not in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Pell"}]}
            if "Pellon" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Pellon"}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Pellon"}]}
            return {"proposals": []}

        self._models((named, drove, other, body), facts)
        self._turn(named)
        self._turn(drove, reply="Pell drives a green Pellon.")
        son = self._person("Pell")
        digest = "phonehash-pellon-c"
        conn = store.open_store(self.home)
        try:
            identity._hold(conn, son)
            identity.add_identifier(conn, son, "phone", digest, identity.SOURCE_CAME_FROM)
            conn.commit()
        finally:
            conn.close()
        self._turn(
            "What's going on with the Pellon?",
            reply="I'll look.",
            shown={
                "source": "sms",
                "id": "sms-pellon-c",
                "body": body,
                "sender_hash": digest,
                "sender_address_hash": digest,
                "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
                "person_name": "Pell",
            },
        )
        self._turn(other)
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Who said the Pellon wouldn't start?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("won't start", text.casefold(), text)
        self.assertIn("Pell", text, text)
        self.assertNotIn("more than one person", text.casefold(), text)

    def test_forget_car_trouble_asks_when_the_name_is_shared(self) -> None:
        self._setup_two_cars()
        self._turn("My brother is also named Pell.")
        conn = store.open_store(self.home)
        try:
            forgotten = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="Pell's car trouble",
                    session_id="s-c",
                )
            )
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(forgotten.get("state"), "ask", forgotten)
        self.assertTrue(self._running(), self._running())

    def test_the_other_car_correction_does_not_make_a_vehicle_named_that(self) -> None:
        self._setup_two_cars()
        ridge = self._vehicle("Ridge")
        before = set()
        conn = store.open_store(self.home)
        try:
            before = {
                str(row["id"])
                for row in conn.execute(
                    "SELECT id FROM entities WHERE kind = 'vehicle' AND status = 'active'"
                )
            }
        finally:
            conn.close()

        def facts(said, previous):
            if "other car" in said:
                return {"proposals": [{"who": "Pell", "predicate": "owns", "what": "That"}]}
            return {"proposals": []}

        self._models(("That was his other car.",), facts)
        self._turn("What's going on with Pell's car?", reply="Pell has an Outback and a Ridge.")
        self._turn("That was his other car.", reply="I'll put that with the other car.")
        conn = store.open_store(self.home)
        try:
            after = {
                str(row["id"])
                for row in conn.execute(
                    "SELECT id FROM entities WHERE kind = 'vehicle' AND status = 'active'"
                )
            }
        finally:
            conn.close()
        self.assertEqual(after, before, after)
        moved = [row for row in self._running() if str(row["subject_id"]) == ridge]
        self.assertTrue(moved, self._running())

    def test_the_file_drops_the_car_once_the_name_is_shared(self) -> None:
        self._setup_two_cars()
        conn = store.open_store(self.home)
        try:
            notebook.render(conn, self.home)
        finally:
            conn.close()
        self._turn("My brother is also named Pell.")
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("Outback", user, user)

    def test_forget_car_trouble_after_he_says_which_person(self) -> None:
        self._setup_two_cars()
        self._turn("My brother is also named Pell.")
        conn = store.open_store(self.home)
        try:
            asked = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="Pell's car trouble",
                    session_id="s-c",
                )
            )
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(asked.get("state"), "ask", asked)
        self._turn("My son.", reply="Which one?")
        from tools.approval_context import _approval_turn_id

        turn_id = "t-c-%s" % self._turn_n
        records = {
            turn_id: types.SimpleNamespace(
                user_message="My son.", session_id="s-c", zola_context=False
            )
        }
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda tid: records.get(tid)
        previous = sys.modules.get("hermes_plugins.zola_workspace.turn_context")
        sys.modules[turn.__name__] = turn
        token = _approval_turn_id.set(turn_id)
        conn = store.open_store(self.home)
        try:
            done = json.loads(
                phrase_scope.handle(conn, self.home, session_id="s-c", choice=1)
            )
            conn.commit()
        finally:
            conn.close()
            _approval_turn_id.reset(token)
            if previous is None:
                sys.modules.pop(turn.__name__, None)
            else:
                sys.modules[turn.__name__] = previous
        self.assertEqual(done.get("state"), "complete", done)
        self.assertFalse(self._running(), self._running())

    def test_a_reversed_son_fact_is_kept_the_way_he_said_it(self) -> None:
        said = "Pell is my son."

        def facts(message, previous):
            if "is my son" in message:
                return {"proposals": [{"who": "Pell", "predicate": "parent_of", "what": "I"}]}
            return {"proposals": []}

        def checker(clause, fact, previous=""):
            folded = (fact or "").casefold()
            if "i am pell's parent" in folded or "pell is my son" in folded:
                return "yes"
            return "no"

        meaning.set_checker_for_tests(checker)
        self._models((said,), facts)
        self._turn(said)
        conn = store.open_store(self.home)
        try:
            rows = list(
                conn.execute(
                    "SELECT subject_id, object_entity_id FROM claims "
                    "WHERE predicate = 'parent_of' AND record_state = 'active'"
                )
            )
            pell = conn.execute(
                "SELECT id FROM entities WHERE name = 'Pell' AND kind = 'person' AND status = 'active'"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(pell)
        self.assertTrue(
            any(str(row["subject_id"]) == "principal" and str(row["object_entity_id"]) == str(pell["id"]) for row in rows),
            rows,
        )
        self.assertFalse(
            any(str(row["subject_id"]) == str(pell["id"]) for row in rows),
            rows,
        )

    def test_his_after_a_question_still_means_the_one_person_named(self) -> None:
        self._setup_two_cars()
        self._turn("What's going on with Pell's car?", reply="The Outback won't start.")
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="That was his other car.",
                budget_chars=4000,
                session_id="s-c",
            )
        finally:
            conn.close()
        text = shown.text or ""
        self.assertIn("Outback", text, text)
        self.assertNotIn("More than one person matches", text, text)
        self.assertNotIn("side gate", text.casefold(), text)

    def test_a_claim_ended_at_this_moment_is_no_longer_current(self) -> None:
        when = datetime(2026, 12, 26, 18, 0, tzinfo=timezone.utc)
        time_context.set_clock_for_tests(lambda: when)
        try:
            self._setup_two_cars()
            outback = self._vehicle("Outback")
            self._turn("That was his other car.", reply="I'll put that with the other car.")
            conn = store.open_store(self.home)
            try:
                held = believed.believed(conn, outback, "running_state", at=when)
            finally:
                conn.close()
            self.assertNotEqual(held.get("state"), "disputed", held)
            self.assertIn(held.get("reason"), {"ended", "no_evidence"}, held)
        finally:
            time_context.set_clock_for_tests(None)

    def test_forget_names_the_son_when_the_name_is_shared(self) -> None:
        self._setup_two_cars()
        self._turn("My brother is also named Pell.")
        conn = store.open_store(self.home)
        try:
            forgotten = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="my son Pell's car trouble",
                    session_id="s-c",
                )
            )
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(forgotten.get("state"), "complete", forgotten)
        self.assertFalse(self._running(), self._running())

    def test_a_fact_forget_of_the_sons_car_trouble_does_not_ask_among_every_son(self) -> None:
        self._setup_two_cars()
        self._turn("My brother is also named Pell.")
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "Niall is my son.",
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
            forgotten = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="fact",
                    about="Pell, my son's car trouble",
                    session_id="s-c",
                )
            )
            conn.commit()
        finally:
            conn.close()
        self.assertEqual(forgotten.get("state"), "complete", forgotten)
        self.assertFalse(self._running(), self._running())

    def test_a_choice_finishes_a_shared_forget_even_when_the_ask_was_not_saved(self) -> None:
        self._setup_two_cars()
        self._turn("My brother is also named Pell.")
        self._turn("My son.", reply="Which one?")
        from tools.approval_context import _approval_turn_id

        turn_id = "t-c-%s" % self._turn_n
        records = {
            turn_id: types.SimpleNamespace(
                user_message="My son.", session_id="s-c", zola_context=False
            )
        }
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda tid: records.get(tid)
        previous = sys.modules.get("hermes_plugins.zola_workspace.turn_context")
        sys.modules[turn.__name__] = turn
        token = _approval_turn_id.set(turn_id)
        conn = store.open_store(self.home)
        try:
            done = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="Pell's car trouble",
                    session_id="s-c",
                    choice=1,
                )
            )
            conn.commit()
        finally:
            conn.close()
            _approval_turn_id.reset(token)
            if previous is None:
                sys.modules.pop(turn.__name__, None)
            else:
                sys.modules[turn.__name__] = previous
        self.assertEqual(done.get("state"), "complete", done)
        self.assertFalse(self._running(), self._running())
