"""P11-T6 Phase 4. Fresh-interpreter checks for the save rule, and the decision table."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")

_CHILD = r"""
import importlib.util
import json
import os
import sys
import types
from pathlib import Path

home, memory, workspace, hermes, mode = sys.argv[1:6]
os.environ["HERMES_HOME"] = home
sys.path[:0] = [hermes, workspace, memory]

def load(name, file_path, package, search):
    parent = package
    if parent not in sys.modules:
        pkg = types.ModuleType(parent)
        pkg.__path__ = [search]
        pkg.__package__ = parent
        sys.modules[parent] = pkg
    spec = importlib.util.spec_from_file_location(name, file_path)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = parent
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

mem_name = "_hermes_user_memory.zola_memory__source_abcdef0123456789"
if "_hermes_user_memory" not in sys.modules:
    parent = types.ModuleType("_hermes_user_memory")
    parent.__path__ = []
    parent.__package__ = "_hermes_user_memory"
    sys.modules["_hermes_user_memory"] = parent
spec = importlib.util.spec_from_file_location(
    mem_name, str(Path(memory) / "__init__.py"), submodule_search_locations=[memory]
)
plugin = importlib.util.module_from_spec(spec)
plugin.__package__ = mem_name
plugin.__path__ = [memory]
sys.modules[mem_name] = plugin
spec.loader.exec_module(plugin)

if mode == "reachable":
    ws = "hermes_plugins.zola_workspace"
    if "hermes_plugins" not in sys.modules:
        ns = types.ModuleType("hermes_plugins")
        ns.__path__ = []
        ns.__package__ = "hermes_plugins"
        sys.modules["hermes_plugins"] = ns
    taint = load(ws + ".taint", str(Path(workspace) / "taint.py"), ws, workspace)
    load(ws + ".guards", str(Path(workspace) / "guards.py"), ws, workspace)
    turn = load(ws + ".turn_context", str(Path(workspace) / "turn_context.py"), ws, workspace)
    taint.set_store_path_for_tests(Path(home) / "taint.sqlite")
    taint.mark_tainted("sess-rule")
    turn.record_pre_llm_call(
        turn_id="turn-rule",
        task_id="sess-rule",
        session_id="sess-rule",
        platform="tui",
        user_message="The porch swing is already fixed.",
    )
    from tools.approval_context import _approval_turn_id
    token = _approval_turn_id.set("turn-rule")
else:
    token = None

tools = importlib.import_module(mem_name + ".world.memory_tools")
writer = importlib.import_module(mem_name + ".world.claim_writer")
store = importlib.import_module(mem_name + ".store")
notebook = importlib.import_module(mem_name + ".world.notebook")
home_path = Path(home)
conn = store.open_store(home_path)
writer.set_connection_for_tests(conn)
notebook.set_home_for_tests(home_path)
try:
    result = json.loads(tools.handle("zola_save", {"text": "A new note about the shed.", "sensitivity": "ordinary", "about": "brian_or_people"}))
finally:
    if token is not None:
        _approval_turn_id.reset(token)
print(result.get("reason"))
print(conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0])
log_path = home_path / "logs" / "zola_memory.log"
text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
print(text.count("save_rule_unavailable"))
"""


class SaveRuleTests(unittest.TestCase):
    def _run(self, mode: str) -> list[str]:
        import tempfile

        folder = tempfile.mkdtemp(prefix="p11t6f2_")
        completed = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(_CHILD), folder, str(_MEMORY), str(_WORKSPACE), str(_HERMES), mode],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return completed.stdout.splitlines()[-3:]

    def test_tainted_save_without_brians_words_is_refused(self) -> None:
        reason, rows, _events = self._run("reachable")
        self.assertEqual(reason, "not_his_words")
        self.assertEqual(rows, "0")

    def test_unreachable_guard_refuses_the_save(self) -> None:
        reason, rows, events = self._run("unreachable")
        self.assertEqual(reason, "save_rule_unavailable")
        self.assertEqual(rows, "0")
        self.assertEqual(events, "1")


class DecisionTableTests(unittest.TestCase):
    """C5b is corpus row C09: 'Remember that the puppy has a blue collar.'"""

    def setUp(self) -> None:
        self._old = os.environ.get("HERMES_HOME")
        self._dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        os.environ["HERMES_HOME"] = str(self.home)
        for folder in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
            if folder in sys.path:
                sys.path.remove(folder)
            sys.path.insert(0, folder)
        import importlib.util

        import guards
        log_spec = importlib.util.spec_from_file_location("zola_workspace_log", _WORKSPACE / "log.py")
        workspace_log = importlib.util.module_from_spec(log_spec)
        log_spec.loader.exec_module(workspace_log)
        guards.wslog = workspace_log
        import store
        import taint
        import turn_context
        from world import claim_writer, memory_tools, notebook

        self.guards = guards
        self.taint = taint
        self.turn_context = turn_context
        self.store = store
        self.tools = memory_tools
        self.notebook = notebook
        self.writer = claim_writer
        if "hermes_plugins" not in sys.modules:
            namespace = types.ModuleType("hermes_plugins")
            namespace.__path__ = []
            namespace.__package__ = "hermes_plugins"
            sys.modules["hermes_plugins"] = namespace
        if "hermes_plugins.zola_workspace" not in sys.modules:
            package = types.ModuleType("hermes_plugins.zola_workspace")
            package.__path__ = [str(_WORKSPACE)]
            package.__package__ = "hermes_plugins.zola_workspace"
            sys.modules["hermes_plugins.zola_workspace"] = package
        sys.modules["hermes_plugins.zola_workspace.guards"] = guards
        sys.modules["hermes_plugins.zola_workspace.turn_context"] = turn_context
        sys.modules["hermes_plugins.zola_workspace.taint"] = taint
        self.taint.set_store_path_for_tests(self.home / "taint.sqlite")
        self.taint.set_lineage_root_fn_for_tests(lambda _key: None)
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        notebook.set_home_for_tests(self.home)
        from tests.p11_t4_corpus import ROWS

        self.rows = ROWS
        self.expected = {
            row["id"]: row for row in json.loads((_MEMORY / "tests" / "p11_t6_base_capture.json").read_text(encoding="utf-8"))["decisions"]
        }

    def tearDown(self) -> None:
        self.writer.set_connection_for_tests(None)
        self.notebook.set_home_for_tests(None)
        self.conn.close()
        import log as memlog
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _dev(self, line: str, index: int) -> dict:
        (self.home / "config.yaml").write_text("agent:\n  disabled_toolsets: [memory]\n", encoding="utf-8")
        self.turn_context.clear_all_for_tests()
        self.taint.mark_tainted("sess-pin")
        turn_id = f"turn-{index}"
        self.turn_context.record_pre_llm_call(
            turn_id=turn_id, task_id="sess-pin", session_id="sess-pin", platform="tui", user_message=line
        )
        from tools.approval_context import _approval_turn_id

        token = _approval_turn_id.set(turn_id)
        try:
            result = json.loads(self.tools.handle("zola_save", {"text": line, "sensitivity": "ordinary", "about": "brian_or_people"}))
        finally:
            _approval_turn_id.reset(token)
        if result.get("reason") in ("save_rule", "not_his_words", "coverage_unknown"):
            reason = result.get("rule") if result.get("reason") == "save_rule" else "not_his_words"
            return {"action": "block", "reason": reason}
        self.assertEqual(result.get("state"), "complete", result)
        return {"action": "allow"}

    def _stable(self, line: str, index: int) -> dict:
        (self.home / "config.yaml").write_text("agent: {}\n", encoding="utf-8")
        self.assertFalse(self.notebook.cutover_enabled(self.home))
        self.turn_context.clear_all_for_tests()
        self.taint.mark_tainted("sess-pin")
        turn_id = f"stable-{index}"
        self.turn_context.record_pre_llm_call(
            turn_id=turn_id, task_id="sess-pin", session_id="sess-pin", platform="tui", user_message=line
        )
        result = self.guards.pre_tool_call_hook(
            tool_name="memory",
            args={"action": "add", "content": line},
            session_id="sess-pin",
            turn_id=turn_id,
        )
        if result is None:
            return {"action": "allow"}
        message = result.get("message") or ""
        if "ask for it at the start" in message:
            reason = "save_phrase"
        elif "exact words" in message:
            reason = "exact_words"
        else:
            reason = "block"
        return {"action": "block", "reason": reason}

    def test_decision_table_through_both_paths(self) -> None:
        # Reported speech and an instruction are still not his to keep.
        blocked = {"C17", "C27", "C28", "C33", "C34", "C35", "C37", "C38", "C39", "C40"}
        for index, (row_id, line, _follows, _label) in enumerate(self.rows):
            self.conn.execute("DELETE FROM notebook_entries")
            self.conn.commit()
            dev = self._dev(line, index)
            stable = self._stable(line, index)
            want = {key: value for key, value in self.expected[row_id].items() if key != "id"}
            self.assertEqual(stable, want, row_id)
            # Tainted and no outside rows: coverage is unknown. His sentence is kept.
            if row_id in blocked:
                self.assertEqual(dev, {"action": "block", "reason": "not_his_words"}, row_id)
            else:
                self.assertEqual(dev, {"action": "allow"}, row_id)
        # C5b is C09. The built-in tool still wants his exact words after Remember.
        self.assertEqual(self.expected["C09"]["reason"], "exact_words")


if __name__ == "__main__":
    unittest.main()
