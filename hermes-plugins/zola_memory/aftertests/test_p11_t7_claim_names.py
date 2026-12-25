"""Assemble shows names, never ids. Archived people stay out of what she is given."""

from __future__ import annotations

import os
import re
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
from world import after_save, assembler, meaning

_ID = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


class ClaimNameTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7names_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 400\n  memory_char_limit: 400\n"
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
        self.provider.initialize("s-names", hermes_home=str(self.home), platform="tui")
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
        turn_id = "t-names-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-names", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-names")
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

    def _assemble(self, query: str) -> str:
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=query,
                budget_chars=4000,
            )
            return shown.text or ""
        finally:
            conn.close()

    def _keep_son(self, name: str) -> None:
        line = "My son's name is %s." % name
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
                "proposals": [{"who": "I", "predicate": "parent_of", "what": name}]
            }
        )
        self._turn(line)

    def test_parent_of_is_given_as_a_name_never_an_id(self) -> None:
        self._keep_son("Corin")
        shown = self._assemble("What does Corin drive?")
        self.assertIn("Corin", shown)
        self.assertIsNone(_ID.search(shown), shown)

    def test_archived_person_is_absent_from_what_she_is_given(self) -> None:
        self._keep_son("Corin")
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT id FROM entities WHERE name = ?",
                ("Corin",),
            ).fetchone()
            self.assertIsNotNone(row)
            forget.journaled_apply(
                conn,
                {"scope_kind": "archive", "entity_id": str(row[0])},
                self.home,
            )
        finally:
            conn.close()
        for query in ("Who is Corin?", "What does Corin drive?"):
            shown = self._assemble(query)
            self.assertNotIn("Corin", shown, shown)
            self.assertIsNone(_ID.search(shown), shown)
