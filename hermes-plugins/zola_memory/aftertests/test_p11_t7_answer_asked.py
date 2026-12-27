"""A question about his truck gets the condition, who said it, and when."""

from __future__ import annotations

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
from world import after_save, assembler, meaning, notebook


class AnswerAskedTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7ask_", ignore_cleanup_errors=True)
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
        self.provider.initialize("s-ask", hermes_home=str(self.home), platform="tui")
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
        turn_id = "t-ask-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-ask", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-ask")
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

    def test_his_truck_question_gets_the_condition_and_not_an_unused_note(self) -> None:
        named = "My son's name is Pell."
        first = "He drives a green Outback."
        correction = "Actually Pell drives the Ridge now."
        condition = "The Ridge won't start."
        tires = "The truck needs new tires."
        porch = "The porch light stays on until ten."

        def keep(message, previous):
            said = message
            for line in (named, first, correction, condition):
                if line in message:
                    said = line
                    break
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
            if "Outback" in said:
                return {"proposals": [{"who": "He", "predicate": "uses", "what": "a green Outback"}]}
            if "Ridge now" in said:
                return {"proposals": [{"who": "Pell", "predicate": "uses", "what": "the Ridge", "ended": True}]}
            if "won't start" in said:
                return {"proposals": [{"who": "", "predicate": "running_state", "what": "Ridge"}]}
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        conn = store.open_store(self.home)
        try:
            notebook.save_entry(conn, self.home, tires, "ordinary", about="brian_or_people", session_id="s-old", turn_id="t-old")
            notebook.save_entry(conn, self.home, porch, "ordinary", about="brian_or_people", session_id="s-old", turn_id="t-old2")
            conn.commit()
        finally:
            conn.close()
        self._turn(named)
        self._turn(first, reply="Pell drives a green Outback.")
        self._turn(correction, reply="Pell drives a Ridge now.")
        self._turn(condition)

        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="What's going on with Pell's truck?",
                budget_chars=4000,
            )
        finally:
            conn.close()

        text = shown.text or ""
        self.assertIn("won't start", text.casefold(), text)
        self.assertIn("Said ", text, text)
        self.assertNotIn(tires, text, text)
        self.assertNotIn(porch, text, text)
        self.assertNotIn("single_source", text, text)
        self.assertNotIn("wasn't specific", text.casefold(), text)

    def test_a_condition_that_names_the_vehicle_head_is_recalled(self) -> None:
        named = "My son's name is Pell."
        drove = "He drives a green Outback."
        condition = "The Outback won't start."

        def keep(message, previous):
            said = message
            for line in (named, drove, condition):
                if line in message:
                    said = line
                    break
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
        self._turn(condition)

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
        kept = [
            item.text for item in shown.items
            if item.kind == "notebook" and condition in (item.text or "")
        ]
        self.assertTrue(kept, shown.text)
