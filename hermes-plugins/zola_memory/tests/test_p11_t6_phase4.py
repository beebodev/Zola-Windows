"""P11-T6 Phase 4. Fresh-interpreter checks for the save rule."""

from __future__ import annotations

import subprocess
import sys
import textwrap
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
    result = json.loads(tools.handle("zola_save", {"text": "A new note about the shed.", "sensitivity": "ordinary"}))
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
        self.assertEqual(reason, "save_rule")
        self.assertEqual(rows, "0")

    def test_unreachable_guard_refuses_the_save(self) -> None:
        reason, rows, events = self._run("unreachable")
        self.assertEqual(reason, "save_rule_unavailable")
        self.assertEqual(rows, "0")
        self.assertEqual(events, "1")


if __name__ == "__main__":
    unittest.main()
