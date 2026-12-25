"""Part 2 background path, through Hermes' turn order."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import consolidate
import forget
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save, assembler, meaning, memory_tools, notebook


class Part2PathTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7p2_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._saved = {}
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        ranker = types.ModuleType("hermes_plugins.zola_workspace.ranker")
        ranker._redact = lambda text: text
        for name, module in (
            ("hermes_plugins.zola_workspace.taint", taint),
            ("hermes_plugins.zola_workspace.ranker", ranker),
        ):
            self._saved[name] = sys.modules.get(name)
            sys.modules[name] = module
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-p2", hermes_home=str(self.home), platform="tui")
        self._turn_n = 0

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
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

    def _turn(self, message: str, reply: str = "All right.") -> None:
        self._turn_n += 1
        turn_id = "t-p2-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-p2", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-p2")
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

    def _claims(self):
        conn = store.open_store(self.home)
        try:
            return conn.execute(
                "SELECT c.predicate, sub.name, obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.record_state = 'active'"
            ).fetchall()
        finally:
            conn.close()

    def _notes(self):
        conn = store.open_store(self.home)
        try:
            return [
                row[0]
                for row in conn.execute(
                    "SELECT text FROM notebook_entries WHERE record_state = 'active'"
                )
            ]
        finally:
            conn.close()

    def test_one_sentence_can_keep_two_facts(self) -> None:
        line = "My son Corin drives a green Outback."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": line,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Corin"},
                    {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                ]
            }
        )
        self._turn(line)
        self.assertIn(line, self._notes())
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertIn(("parent_of", "principal", "Corin"), found)
        self.assertTrue(any(row[0] == "uses" and row[1] == "Corin" for row in found), found)

    def test_confirmation_uses_the_previous_message(self) -> None:
        first = "Ruth is my mom."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": (
                    [{
                        "said": first,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }]
                    if first in message
                    else []
                )
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "Ruth", "predicate": "parent_of", "what": "I"}]
            }
        )
        self._turn(first)
        self._turn("Yes, that's right.")
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertIn(("parent_of", "Ruth", "principal"), found)
        self.assertNotIn("Yes, that's right.", self._notes())

    def test_she_drives_it_is_not_kept_by_the_keep_step(self) -> None:
        after_save.set_model_for_tests(lambda message, previous: {"proposals": []})
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "She", "predicate": "uses", "what": "it"}]
            }
        )
        self._turn("Pia owns the Civic.")
        self._turn("She drives it.")
        self.assertEqual(self._notes(), [])
        self.assertEqual(self._claims(), [])

    def test_what_does_my_son_drive_walks_to_the_vehicle(self) -> None:
        line = "My son Corin drives a green Outback."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": line,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Corin"},
                    {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                ]
            }
        )
        self._turn(line)
        conn = store.open_store(self.home)
        try:
            recalled = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What does my son drive?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertIn("Outback", recalled.text)
        self.assertIn("Corin", recalled.text)
        self.assertIn("Corin uses", recalled.text)
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(any(row[0] == "uses" and row[1] == "Corin" for row in found), found)

    def test_two_sons_are_both_named_and_no_history_is_invented(self) -> None:
        first = "My son Corin drives a green Outback."
        second = "My son Pell drives a blue Leaf."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )

        def facts(said, previous):
            if "Pell" in said:
                return {
                    "proposals": [
                        {"who": "I", "predicate": "parent_of", "what": "Pell"},
                        {"who": "Pell", "predicate": "uses", "what": "a blue Leaf"},
                    ]
                }
            return {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Corin"},
                    {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                ]
            }

        after_save.set_fact_model_for_tests(facts)
        self._turn(first)
        self._turn(second)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                "Actually Corin drives the Tacoma now.",
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
            recalled = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What does my son drive?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        self.assertIn("Corin", recalled.text)
        self.assertIn("Pell", recalled.text)
        self.assertIn("Outback", recalled.text)
        self.assertIn("Leaf", recalled.text)
        lowered = recalled.text.lower()
        self.assertIn("more than one", lowered, recalled.text)
        self.assertTrue("which" in lowered or "name each" in lowered, recalled.text)
        self.assertNotIn("later corrected", lowered)
        self.assertNotIn("previously mentioned", lowered)
        self.assertNotIn("corrected it to", lowered)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("Corin", user)
        self.assertIn("Pell", user)
        self.assertNotIn("later corrected", user.lower())
        self.assertNotIn("corrected it to", user.lower())

    def test_a_correction_writes_the_new_vehicle_use(self) -> None:
        first = "My son Corin drives a green Outback."
        correction = "Actually Corin drives the Tacoma now."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": (
                    [
                        {"who": "I", "predicate": "parent_of", "what": "Corin"},
                        {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                    ]
                    if "Outback" in said
                    else [{"who": "Corin", "predicate": "uses", "what": "the Tacoma"}]
                )
            }
        )
        self._turn(first)
        conn = store.open_store(self.home)
        try:
            consolidate._upsert_entity(conn, None, "Corin", "person", None)
            consolidate._upsert_entity(conn, None, "a green Outback", "vehicle", None)
            conn.commit()
        finally:
            conn.close()
        self._turn(correction)
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(any(row[0] == "uses" and row[1] == "Corin" and "Tacoma" in str(row[2]) for row in found), found)

    def test_a_correction_ends_the_earlier_matching_vehicle(self) -> None:
        first = "My son Corin drives a green Outback."
        correction = "Actually Corin drives the Tacoma now."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": (
                    [
                        {"who": "I", "predicate": "parent_of", "what": "Corin"},
                        {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                    ]
                    if "Outback" in said
                    else [{"who": "Corin", "predicate": "uses", "what": "the Tacoma", "ended": True}]
                )
            }
        )
        self._turn(first)
        self._turn(correction)
        conn = store.open_store(self.home)
        try:
            current = conn.execute(
                "SELECT obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin' "
                "AND c.record_state = 'active' AND (c.valid_to IS NULL OR c.valid_to = '')"
            ).fetchall()
            history = conn.execute(
                "SELECT c.record_state, obj.name, c.valid_to FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin'"
            ).fetchall()
        finally:
            conn.close()
        current_names = [str(row[0]) for row in current]
        self.assertTrue(any("Tacoma" in name for name in current_names), current_names)
        self.assertFalse(any("Outback" in name for name in current_names), current_names)
        self.assertTrue(any("Outback" in str(row[1]) for row in history), history)
        self.assertTrue(
            any("Outback" in str(row[1]) and (row[0] != "active" or row[2]) for row in history),
            history,
        )

    def test_a_correction_with_two_earlier_vehicles_ends_every_match(self) -> None:
        first = "My son Corin drives a green Outback."
        second = "Corin also drives the Ridge."
        correction = "Actually Corin drives the Tacoma now."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )

        def facts(said, previous):
            if "Outback" in said:
                return {
                    "proposals": [
                        {"who": "I", "predicate": "parent_of", "what": "Corin"},
                        {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                    ]
                }
            if "Ridge" in said:
                return {"proposals": [{"who": "Corin", "predicate": "uses", "what": "the Ridge"}]}
            return {"proposals": [{"who": "Corin", "predicate": "uses", "what": "the Tacoma", "ended": True}]}

        after_save.set_fact_model_for_tests(facts)
        self._turn(first)
        self._turn(second)
        self._turn(correction)
        self.assertIn(correction, self._notes())
        conn = store.open_store(self.home)
        try:
            current = conn.execute(
                "SELECT obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin' "
                "AND c.record_state = 'active' AND (c.valid_to IS NULL OR c.valid_to = '')"
            ).fetchall()
            asked = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        names = [str(row[0]) for row in current]
        self.assertTrue(any("Tacoma" in name for name in names), names)
        self.assertFalse(any("Outback" in name for name in names), names)
        self.assertFalse(any("Ridge" in name for name in names), names)
        self.assertNotIn("Which one do you mean?", asked.text)

    def test_anymore_ends_the_named_vehicle_and_keeps_history(self) -> None:
        first = "My son Corin drives a green Outback."
        ending = "Corin does not drive the Outback anymore."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": (
                    [
                        {"who": "I", "predicate": "parent_of", "what": "Corin"},
                        {"who": "Corin", "predicate": "uses", "what": "a green Outback"},
                    ]
                    if "Outback" in said and "anymore" not in said
                    else [{"who": "Corin", "predicate": "uses", "what": "the Outback", "ended": True}]
                )
            }
        )

        def checker(clause, fact, previous=""):
            text = str(fact or "").lower()
            said = str(clause or "").lower()
            if "anymore" in said or "no longer" in said:
                return "yes" if "no longer" in text else "no"
            return "yes"

        meaning.set_checker_for_tests(checker)
        self._turn(first)
        self._turn(ending)
        conn = store.open_store(self.home)
        try:
            current = conn.execute(
                "SELECT obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin' "
                "AND c.record_state = 'active' AND (c.valid_to IS NULL OR c.valid_to = '')"
            ).fetchall()
            history = conn.execute(
                "SELECT c.record_state, obj.name, c.valid_to FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin'"
            ).fetchall()
        finally:
            conn.close()
        current_names = [str(row[0]) for row in current]
        self.assertFalse(any("Outback" in name for name in current_names), current_names)
        self.assertTrue(any("Outback" in str(row[1]) for row in history), history)
        self.assertTrue(
            any("Outback" in str(row[1]) and (row[0] != "active" or row[2]) for row in history),
            history,
        )

    def test_an_asked_save_writes_each_fact_once(self) -> None:
        line = "Remember that my daughter Nia drives a Civic."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": line,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Nia"},
                    {"who": "Nia", "predicate": "uses", "what": "a Civic"},
                ]
            }
        )
        self._turn_n += 1
        turn_id = "t-p2-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, line, turn_id=turn_id)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                line,
                "ordinary",
                about="brian_or_people",
                session_id="s-p2",
                turn_id=turn_id,
            )
        finally:
            conn.close()
        after_save.note_turn_end(self.provider, "s-p2", turn_id, line)
        self.provider.sync_turn(line, "Kept.", session_id="s-p2")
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
                break
            time.sleep(0.05)
        rows = list(self._claims())
        uses = [row for row in rows if row[0] == "uses" and row[1] == "Nia"]
        parents = [row for row in rows if row[0] == "parent_of" and row[2] == "Nia"]
        self.assertEqual(len(uses), 1, rows)
        self.assertEqual(len(parents), 1, rows)

    def test_unowned_van_asks_once_on_the_next_reply(self) -> None:
        line = "The van won't start."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": line,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "", "predicate": "running_state", "what": "the van"}]
            }
        )
        self._turn(line)
        self.assertIn(line, self._notes())
        self.assertEqual(self._claims(), [])
        conn = store.open_store(self.home)
        try:
            first = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
            second = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertIn("which van?", first.text)
        self.assertNotIn("which van?", second.text)

    def test_an_asked_save_still_gets_facts_when_keep_proposes_nothing(self) -> None:
        line = "My daughter Nia drives a Civic."
        after_save.set_model_for_tests(lambda message, previous: {"proposals": []})
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Nia"},
                    {"who": "Nia", "predicate": "uses", "what": "a Civic"},
                ]
            }
        )
        self._turn_n += 1
        turn_id = "t-p2-%s" % self._turn_n
        message = "Remember that my daughter Nia drives a Civic."
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                line,
                "ordinary",
                about="brian_or_people",
                session_id="s-p2",
                turn_id=turn_id,
            )
        finally:
            conn.close()
        after_save.note_turn_end(self.provider, "s-p2", turn_id, message)
        self.provider.sync_turn(message, "Kept.", session_id="s-p2")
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
                break
            time.sleep(0.05)
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(any(row[0] == "uses" and row[1] == "Nia" for row in found), found)

    def test_two_same_name_vehicles_ask_once_on_the_next_reply(self) -> None:
        import identity

        first = "Soren drives the Ridge."
        second = "Wren drives the Ridge."

        def keep(message, previous):
            said = second if "Wren" in message else first
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            who = "Wren" if "Wren" in said else "Soren"
            return {"proposals": [{"who": who, "predicate": "uses", "what": "the Ridge"}]}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._turn(first)
        conn = store.open_store(self.home)
        try:
            identity.propose_entity(conn, "the Ridge", "vehicle")
            conn.commit()
        finally:
            conn.close()
        self._turn(second)
        self.assertIn(second, self._notes())
        conn = store.open_store(self.home)
        try:
            asked = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
            again = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertIn("Which one do you mean?", asked.text)
        self.assertNotIn("Which one do you mean?", again.text)

    def test_a_repeated_sentence_still_writes_this_occasion_fact(self) -> None:
        earlier = "He drives a green 4Runner."
        name = "My son's name is Tobin."
        seen_previous = []

        def keep(message, previous):
            said = earlier if earlier in message else name
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            seen_previous.append(str((previous or {}).get("user") or ""))
            if "Tobin" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Tobin"}]}
            who = "Tobin" if "Tobin" in str((previous or {}).get("user") or "") else "He"
            return {"proposals": [{"who": who, "predicate": "uses", "what": "a green 4Runner"}]}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                earlier,
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
        finally:
            conn.close()
        self._turn(name)
        self._turn(earlier)
        notes = [text for text in self._notes() if text == earlier]
        self.assertEqual(len(notes), 1, self._notes())
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(
            any(row[0] == "uses" and row[1] == "Tobin" and "4Runner" in str(row[2]) for row in found),
            found,
        )
        self.assertIn(name, seen_previous)

    def test_a_repeated_sentence_with_two_same_vehicles_asks_once(self) -> None:
        import identity

        earlier = "He drives a green 4Runner."
        name = "My son's name is Tobin."

        def keep(message, previous):
            said = earlier if earlier in message else name
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "Tobin" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Tobin"}]}
            return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green 4Runner"}]}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                earlier,
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
            identity.propose_entity(conn, "a green 4Runner", "vehicle")
            identity.propose_entity(conn, "a green 4Runner", "vehicle")
            conn.commit()
        finally:
            conn.close()
        self._turn(name)
        self._turn(earlier)
        notes = [text for text in self._notes() if text == earlier]
        self.assertEqual(len(notes), 1, self._notes())
        conn = store.open_store(self.home)
        try:
            asked = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertTrue(
            "which 4runner?" in asked.text.lower() or "Which one do you mean?" in asked.text,
            asked.text,
        )

    def test_a_repeated_sentence_runs_facts_when_keep_proposes_nothing(self) -> None:
        earlier = "He drives a green 4Runner."
        name = "My son's name is Tobin."
        seen = []

        def keep(message, previous):
            if earlier in message:
                return {"proposals": []}
            return {
                "proposals": [{
                    "said": name,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            seen.append((said, str((previous or {}).get("user") or "")))
            if "Tobin" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Tobin"}]}
            return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green 4Runner"}]}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                earlier,
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
        finally:
            conn.close()
        self._turn(name)
        self._turn(earlier)
        notes = [text for text in self._notes() if text == earlier]
        self.assertEqual(len(notes), 1, self._notes())
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(
            any(row[0] == "uses" and row[1] == "Tobin" and "4Runner" in str(row[2]) for row in found),
            found,
        )
        self.assertTrue(any(said == earlier and prev == name for said, prev in seen), seen)

    def test_a_repeated_sentence_asks_when_two_vehicles_share_the_name(self) -> None:
        import identity

        earlier = "He drives a green 4Runner."
        name = "My son's name is Tobin."

        def keep(message, previous):
            said = earlier if earlier in message else name
            return {
                "proposals": [{
                    "said": said,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }

        def facts(said, previous):
            if "Tobin" in said:
                return {"proposals": [{"who": "I", "predicate": "parent_of", "what": "Tobin"}]}
            return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green 4Runner"}]}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn,
                self.home,
                earlier,
                "ordinary",
                about="brian_or_people",
                session_id="s-old",
                turn_id="t-old",
            )
            identity.propose_entity(conn, "Rowan", "person")
            identity.propose_entity(conn, "a green 4Runner", "vehicle")
            identity.propose_entity(conn, "a green 4Runner", "vehicle")
            conn.commit()
        finally:
            conn.close()
        self._turn(name)
        self._turn(earlier)
        notes = [text for text in self._notes() if text == earlier]
        self.assertEqual(len(notes), 1, self._notes())
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        wrote = any(row[0] == "uses" and row[1] == "Tobin" and "4Runner" in str(row[2]) for row in found)
        conn = store.open_store(self.home)
        try:
            asked = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What does my son drive?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        asked_once = (
            "which 4runner?" in asked.text.lower()
            or "Which one do you mean?" in asked.text
        )
        self.assertTrue(wrote or asked_once, (found, asked.text))
        again = None
        conn = store.open_store(self.home)
        try:
            again = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Anything else?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        if asked_once:
            self.assertNotIn("Which one do you mean?", again.text)
            self.assertNotIn("which 4runner?", again.text.lower())

    def _asked_save(self, line: str, turn_id: str) -> dict:
        from tools.approval_context import _approval_session_id, _approval_turn_id

        records = {
            turn_id: types.SimpleNamespace(
                user_message=line, session_id="s-p2", zola_context=False
            )
        }
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda tid: records.get(tid)
        previous = sys.modules.get("hermes_plugins.zola_workspace.turn_context")
        sys.modules["hermes_plugins.zola_workspace.turn_context"] = turn
        session_token = _approval_session_id.set("s-p2")
        turn_token = _approval_turn_id.set(turn_id)
        try:
            return json.loads(
                memory_tools.handle(
                    "zola_save",
                    {"said": line, "about": "brian_or_people", "sensitivity": "ordinary"},
                )
            )
        finally:
            _approval_turn_id.reset(turn_token)
            _approval_session_id.reset(session_token)
            if previous is None:
                sys.modules.pop("hermes_plugins.zola_workspace.turn_context", None)
            else:
                sys.modules["hermes_plugins.zola_workspace.turn_context"] = previous

    def test_an_asked_save_and_the_background_step_write_each_fact_once(self) -> None:
        line = "Remember that my daughter Liora drives a blue Hatch."
        kept = "my daughter Liora drives a blue Hatch."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": kept,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [
                    {"who": "I", "predicate": "parent_of", "what": "Liora"},
                    {"who": "Liora", "predicate": "uses", "what": "a blue Hatch"},
                ]
            }
        )
        self._turn_n += 1
        turn_id = "t-p2-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, line, turn_id=turn_id)
        saved = self._asked_save(line, turn_id)
        self.assertEqual(saved.get("state"), "complete", saved)
        after_save.note_turn_end(self.provider, "s-p2", turn_id, line)
        self.provider.sync_turn(line, "Kept.", session_id="s-p2")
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
                break
            time.sleep(0.05)
        rows = list(self._claims())
        uses = [row for row in rows if row[0] == "uses" and row[1] == "Liora"]
        parents = [row for row in rows if row[0] == "parent_of" and row[2] == "Liora"]
        self.assertEqual(len(uses), 1, rows)
        self.assertEqual(len(parents), 1, rows)

    def test_a_parent_link_said_today_is_not_rendered_uncertain(self) -> None:
        line = "My son's name is Corin."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": line,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "I", "predicate": "parent_of", "what": "Corin"}]
            }
        )
        self._turn(line)
        conn = store.open_store(self.home)
        try:
            recalled = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What does my son drive?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertIn("Related: Corin", recalled.text)
        self.assertNotIn("uncertain", recalled.text.lower(), recalled.text)
