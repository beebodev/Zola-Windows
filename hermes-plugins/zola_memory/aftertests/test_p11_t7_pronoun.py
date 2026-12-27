"""A person's pronoun follows what Brian said about them."""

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


class PronounFromWhatHeSaidTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7pro_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 4000\n  memory_char_limit: 4400\n"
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
        self.provider.initialize("s-pro", hermes_home=str(self.home), platform="tui")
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
        turn_id = "t-pro-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-pro", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-pro")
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

    def _keep(self, line: str, facts) -> None:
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
        after_save.set_fact_model_for_tests(lambda said, previous: {"proposals": facts(said)})
        self._turn(line)

    def _shown(self, query: str) -> str:
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=query,
                budget_chars=4000,
                session_id="s-pro",
            )
        finally:
            conn.close()
        return shown.text or ""

    def test_a_son_is_given_as_he(self) -> None:
        name = "Corin"
        named = "My son's name is %s." % name
        drives = "%s drives a green Outback." % name
        self._keep(named, lambda said: [{"who": "I", "predicate": "parent_of", "what": name}])
        self._keep(drives, lambda said: [{"who": name, "predicate": "uses", "what": "a green Outback"}])
        text = self._shown("What's going on with %s's car?" % name)
        self.assertIn(name, text, text)
        self.assertRegex(text, r"(?i)\b%s\b[^\n]{0,48}\bhe\b" % re.escape(name), text)
        self.assertNotRegex(text, r"(?i)\b%s\b[^\n]{0,48}\bshe\b" % re.escape(name), text)

    def test_a_daughter_is_given_as_she(self) -> None:
        name = "Mira"
        named = "My daughter's name is %s." % name
        drives = "%s drives a blue Leaf." % name
        self._keep(named, lambda said: [{"who": "I", "predicate": "parent_of", "what": name}])
        self._keep(drives, lambda said: [{"who": name, "predicate": "uses", "what": "a blue Leaf"}])
        text = self._shown("What's going on with %s's car?" % name)
        self.assertIn(name, text, text)
        self.assertRegex(text, r"(?i)\b%s\b[^\n]{0,48}\bshe\b" % re.escape(name), text)
        self.assertNotRegex(text, r"(?i)\b%s\b[^\n]{0,48}\bhe\b" % re.escape(name), text)


if __name__ == "__main__":
    unittest.main()
