"""Full notebook: keep, facts, corrections, leftover recall, clear pronouns."""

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
    sys.path.insert(0, _entry)

import forget
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save, assembler, meaning, notebook, save_gate


class NotebookFullTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7full_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 280\n  memory_char_limit: 280\n"
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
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
        self.provider.initialize("s-full", hermes_home=str(self.home), platform="tui")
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
        turn_id = "t-full-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-full", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-full")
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

    def _fill(self) -> None:
        conn = store.open_store(self.home)
        try:
            for index in range(16):
                saved = notebook.save_entry(
                    conn,
                    self.home,
                    "Filler note %s about the hall shelf." % index,
                    "ordinary",
                    about="brian_or_people",
                    session_id="s-fill",
                    task_id="s-fill",
                )
                self.assertEqual(saved.get("state"), "complete", saved)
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

    def test_full_notebook_keeps_saves_facts_and_corrections(self) -> None:
        self._fill()
        asked = "Remember that my son Corin drives a green Outback."
        conn = store.open_store(self.home)
        try:
            result = json.loads(
                save_gate.handle(
                    {
                        "said": asked,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    },
                    {
                        "conn": conn,
                        "session_id": "s-full",
                        "turn_id": "t-asked",
                        "user_message": asked,
                        "previous_user_message": "",
                        "coverage": "none",
                        "lineage_key": "",
                        "sources": [],
                        "zola_context": False,
                    },
                )
            )
        finally:
            conn.close()
        self.assertEqual(result.get("state"), "complete", result)
        self.assertNotEqual(result.get("reason"), "notebook_full")
        self.assertIn("My son Corin drives a green Outback.", self._notes())
        self.assertNotIn(asked, self._notes())

        keep = "My son Corin starts work on Monday."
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
                    else [{"who": "I", "predicate": "parent_of", "what": "Corin"}]
                )
            }
        )
        self._turn(asked)
        self._turn(keep)
        self.assertIn(keep, self._notes())
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertIn(("parent_of", "principal", "Corin"), found)
        self.assertTrue(any(row[0] == "uses" and row[1] == "Corin" for row in found), found)

        correction = "Actually Corin drives the Tacoma now."
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "Corin", "predicate": "uses", "what": "the Tacoma", "ended": True}]
            }
        )
        self._turn(correction)
        self.assertIn(correction, self._notes())
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 280)
        self.assertIn("Tacoma", user)
        self.assertNotIn("Outback", user)
        self.assertTrue(any("Outback" in text for text in self._notes()))
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(any(row[0] == "uses" and "Tacoma" in str(row[2]) for row in found), found)

    def test_left_out_line_is_found_by_a_matching_question(self) -> None:
        hidden = "The kiln thermometer sits on the blue tin."
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(
                conn, self.home, hidden, "ordinary",
                about="brian_or_people", session_id="s-full", task_id="s-full",
            )
        finally:
            conn.close()
        self._fill()
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn(hidden, user)
        self.assertIn(hidden, self._notes())
        conn = store.open_store(self.home)
        try:
            found = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Where is the kiln thermometer?",
                budget_chars=2000,
            )
        finally:
            conn.close()
        self.assertIn(hidden, found.text)

    def test_a_clear_pronoun_does_not_ask_and_two_people_still_ask(self) -> None:
        first = "My son's name is Corin."
        pronoun = "He drives a green Outback."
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
                    [{"who": "I", "predicate": "parent_of", "what": "Corin"}]
                    if "Corin" in said
                    else [{"who": "He", "predicate": "uses", "what": "a green Outback"}]
                )
            }
        )
        self._turn(first, reply="Corin is your son.")
        self.provider.on_turn_start(2, pronoun, turn_id="t-full-2")
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=pronoun,
                budget_chars=4000,
                session_id="s-full",
            )
        finally:
            conn.close()
        self.assertIn("Corin", shown.text)
        self.assertNotIn("Do you mean", shown.text)
        self.assertNotIn("ask which", shown.text.casefold())
        self._turn(pronoun, reply="All right.")
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertTrue(any(row[0] == "uses" and row[1] == "Corin" for row in found), found)

        two = "Corin and Hale are both here."
        self._turn(two, reply="Corin and Hale are both here.")
        follow = "He drives a red Ranger."
        self.provider.on_turn_start(4, follow, turn_id="t-full-4")
        conn = store.open_store(self.home)
        try:
            asked = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=follow,
                budget_chars=4000,
                session_id="s-full",
            )
        finally:
            conn.close()
        self.assertTrue(
            "ask which" in asked.text.casefold() or "which one" in asked.text.casefold(),
            asked.text,
        )
