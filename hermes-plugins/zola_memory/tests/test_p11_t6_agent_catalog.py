"""P11-T6: a real agent, built after discovery, in serve's order.

``hermes serve`` calls ``discover_plugins()`` before it accepts a session
(``hermes_cli/main.py:2510``). Each session then takes
``_load_enabled_toolsets`` and passes that list into ``AIAgent``
(``tui_gateway/server.py:2351``). The snapshot inside ``AIAgent`` cannot see a
toolset that did not exist yet.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_PYTHON = _HERMES / ".venv" / "Scripts" / "python.exe"

_APPROVED = {
    "zola_save": "42a6ed2ef96821fcff1e1eae22141fc661fc051dd352d262ce2b25438999fe76",
    "zola_kept_today": "ef557cd6b300d8f3c953727d67597a4659ef286f12293c99beaf11bfc28466d9",
    "zola_undo": "ebf5d1fa3d4ddec0a6e64e620783a6f38ff78f33036addcd1d3584f713413e65",
    "zola_forget_scope": "a9597841c2fd0f5d4ed55da24ad7b96855f5009ee8e9ef0a4a4f835d0ab01a13",
}

_SCRIPT = textwrap.dedent(
    r"""
    import hashlib
    import importlib
    import json
    import os
    import sqlite3
    import sys
    import types
    from pathlib import Path

    home = sys.argv[1]
    os.environ["HERMES_HOME"] = home
    hermes = sys.argv[2]
    report_path = sys.argv[3]
    sys.path.insert(0, hermes)
    os.chdir(home)

    def finish(payload):
        Path(report_path).write_text(json.dumps(payload), encoding="utf-8")

    from hermes_cli.plugins import discover_plugins
    from tui_gateway.server import _load_enabled_toolsets
    from run_agent import AIAgent
    from model_tools import get_tool_definitions, _dispatch_bridge_tool
    from tools.registry import registry

    discover_plugins()
    enabled = _load_enabled_toolsets("cli")
    names = ("zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope")

    def catalog_names(enabled_list):
        raw = get_tool_definitions(
            enabled_toolsets=enabled_list,
            disabled_toolsets=["memory"],
            quiet_mode=True,
            skip_tool_search_assembly=True,
        ) or []
        found = []
        for item in raw:
            fn = item.get("function") if isinstance(item, dict) else None
            name = fn.get("name") if isinstance(fn, dict) else None
            if name in names:
                found.append(name)
        return sorted(found)

    def search(query):
        bridged = _dispatch_bridge_tool(
            "tool_search",
            {"queries": [query], "limit": 20},
            enabled,
            ["memory"],
        )
        payload = json.loads(bridged[0]) if isinstance(bridged, tuple) else {}
        matches = []
        for group in payload.get("results") or []:
            matches.extend(group.get("matches") or [])
        return sorted(set(matches) & set(names))

    def description_hashes():
        out = {}
        for name in names:
            entry = registry.get_entry(name)
            text = ""
            if entry is not None:
                schema = getattr(entry, "schema", None) or {}
                text = str(schema.get("description") or getattr(entry, "description", "") or "")
            out[name] = hashlib.sha256(text.encode()).hexdigest() if text else ""
        return out

    boot_tools = sys.modules.get("hermes_plugins.zola_memory.world.memory_tools")
    boot_calls = {"n": 0}
    if boot_tools is not None:
        def _boot_handle(*_args, **_kwargs):
            boot_calls["n"] += 1
            return "boot"
        boot_tools.handle = _boot_handle

    before = catalog_names(enabled)
    first = types.ModuleType("_hermes_user_memory.zola_memory__source_" + ("ab" * 8))
    second = types.ModuleType("_hermes_user_memory.zola_memory__source_" + ("cd" * 8))
    sys.modules[first.__name__] = first
    sys.modules[second.__name__] = second
    ambiguous = registry.dispatch("zola_save", {"text": "probe", "about": "world", "sensitivity": "ordinary"})
    del sys.modules[first.__name__]
    del sys.modules[second.__name__]
    ambiguous_payload = {}
    if isinstance(ambiguous, str):
        try:
            ambiguous_payload = json.loads(ambiguous)
        except json.JSONDecodeError:
            ambiguous_payload = {}
    refused = registry.dispatch("zola_save", {"text": "probe", "about": "world", "sensitivity": "ordinary"})
    refused_payload = {}
    if isinstance(refused, str):
        try:
            refused_payload = json.loads(refused)
        except json.JSONDecodeError:
            refused_payload = {"raw": True}
    log_path = Path(home) / "logs" / "zola_memory.log"
    log_text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""

    agent_error = ""
    agent_enabled = []
    provider_state = {"initialized": False, "conn": False}
    try:
        agent = AIAgent(
            model="test-model",
            api_key="test",
            base_url="http://127.0.0.1:9/v1",
            provider="openrouter",
            max_iterations=1,
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=False,
            platform="cli",
            enabled_toolsets=enabled,
            disabled_toolsets=["memory"],
        )
        agent_enabled = list(agent.enabled_toolsets or [])
    except Exception as exc:
        agent_error = type(exc).__name__

    guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
    guard.evaluate_memory_taint = lambda *_args, **_kwargs: None
    parent = sys.modules.get("hermes_plugins.zola_workspace")
    if parent is None:
        parent = types.ModuleType("hermes_plugins.zola_workspace")
        parent.__path__ = []
        sys.modules[parent.__name__] = parent
    sys.modules[guard.__name__] = guard

    provider_name = ""
    for mod_name, mod in list(sys.modules.items()):
        if ".world." in mod_name or not mod_name.startswith("_hermes_user_memory.zola_memory__source_"):
            continue
        rest = mod_name.split("__source_", 1)[-1]
        if len(rest) == 16:
            provider_name = mod_name
            provider = getattr(mod, "_provider", None)
            provider_state["initialized"] = bool(getattr(provider, "_initialized", False))
            provider_state["conn"] = getattr(provider, "_conn", None) is not None
            break
    called = {"module": ""}
    if provider_name:
        provider_tools = importlib.import_module(provider_name + ".world.memory_tools")
        original = provider_tools.handle
        def _provider_handle(name, args=None, **kwargs):
            called["module"] = provider_tools.__name__
            return original(name, args, **kwargs)
        provider_tools.handle = _provider_handle

    after = catalog_names(agent_enabled or enabled)
    save_state = ""
    save_reason = ""
    if agent_enabled:
        session = getattr(agent, "session_id", "") or "sess-probe"
        loaded = [
            (name, mod)
            for name, mod in list(sys.modules.items())
            if name.endswith(".turn_context") and "zola_workspace" in name
            and callable(getattr(mod, "record_pre_llm_call", None))
        ]
        for name, _mod in loaded[1:]:
            sys.modules.pop(name, None)
        loaded = loaded[:1]
        if not loaded:
            turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
            turn._records = {}
            def _record(**kwargs):
                turn._records[str(kwargs.get("turn_id") or "")] = types.SimpleNamespace(**kwargs)
            def _get(turn_id):
                return turn._records.get(str(turn_id or ""))
            turn.record_pre_llm_call = _record
            turn.get_record = _get
            sys.modules[turn.__name__] = turn
            loaded = [(turn.__name__, turn)]
        loaded[0][1].record_pre_llm_call(
            turn_id="turn-probe",
            task_id=session,
            session_id=session,
            platform="tui",
            user_message="probe",
        )
        if not any(
            _name.endswith(".taint") and "zola_workspace" in _name
            for _name in sys.modules
        ):
            taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
            taint.is_tainted = lambda _session_id: False
            taint.lineage_root = lambda _session_id: None
            sys.modules[taint.__name__] = taint
        bridged = _dispatch_bridge_tool(
            "tool_call",
            {"name": "zola_save", "arguments": {"said": "probe", "about": "world", "sensitivity": "ordinary"}},
            agent_enabled,
            ["memory"],
        )
        if isinstance(bridged, tuple) and bridged[1]:
            tool_name, tool_args = bridged[1]
            from model_tools import handle_function_call
            result = handle_function_call(
                tool_name,
                tool_args,
                session_id=getattr(agent, "session_id", "") or "",
                turn_id="turn-probe",
            )
            if isinstance(result, str):
                try:
                    parsed = json.loads(result)
                except json.JSONDecodeError:
                    parsed = {}
                save_state = str(parsed.get("state") or "")
                save_reason = str(parsed.get("reason") or "")
        elif isinstance(bridged, tuple) and isinstance(bridged[0], str):
            save_reason = "bridge"

    db = Path(home) / "zola_memory" / "zola_memory.db"
    rows = 0
    if db.is_file():
        conn = sqlite3.connect(db)
        try:
            rows = int(conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE origin_class = 'save'"
            ).fetchone()[0])
        except sqlite3.OperationalError:
            rows = 0
        finally:
            conn.close()

    finish({
        "enabled": "zola_memory_cmds" in (enabled or []),
        "agent_enabled": "zola_memory_cmds" in agent_enabled,
        "agent_error": agent_error,
        "before": before,
        "after": after,
        "save_query": search("save"),
        "remember_query": search("remember"),
        "lasting_query": search("lasting"),
        "forget_query": search("forget"),
        "hashes": description_hashes(),
        "ambiguous_state": ambiguous_payload.get("state"),
        "ambiguous_reason": ambiguous_payload.get("reason"),
        "refused_state": refused_payload.get("state"),
        "refused_reason": refused_payload.get("reason"),
        "refused_guidance": refused_payload.get("guidance"),
        "boot_calls": boot_calls["n"],
        "event": log_text.count("zola_memory.tool_unavailable"),
        "provider_module": called["module"].split(".world.")[0],
        "initialized": provider_state["initialized"],
        "conn": provider_state["conn"],
        "save_state": save_state,
        "save_reason": save_reason,
        "rows": rows,
    })
    """
)


class AgentCatalogTests(unittest.TestCase):
    def test_forwarder_imports_nothing_retired(self) -> None:
        import ast

        tree = ast.parse((_MEMORY / "command_forward.py").read_text(encoding="utf-8"))
        banned = {"store", "forget", "journal", "notebook", "world"}
        for node in tree.body:
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            modules = []
            if isinstance(node, ast.ImportFrom):
                modules.append(node.module or "")
                modules.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.Import):
                modules.extend(alias.name for alias in node.names)
            for module in modules:
                self.assertTrue(banned.isdisjoint(module.split(".")))
        init = ast.parse((_MEMORY / "__init__.py").read_text(encoding="utf-8"))
        suffixes = []
        for node in ast.walk(init):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "_RETIRED_SUFFIXES":
                        suffixes = [elt.value for elt in node.value.elts if isinstance(elt, ast.Constant)]
        self.assertNotIn("command_forward", suffixes)

    def test_agent_built_after_discovery_offers_the_three_tools(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            plugin_dir = home / "plugins" / "zola_memory"
            shutil.copytree(
                _MEMORY,
                plugin_dir,
                ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"),
            )
            (home / "memories").mkdir()
            (home / "memories" / "USER.md").write_text("", encoding="utf-8")
            (home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
            (home / "config.yaml").write_text(
                "agent:\n"
                "  disabled_toolsets: [memory]\n"
                "memory:\n"
                "  provider: zola_memory\n"
                "plugins:\n"
                "  enabled:\n"
                "    - zola_memory\n",
                encoding="utf-8",
            )
            report = home / "agent-catalog.json"
            env = os.environ.copy()
            env["HERMES_HOME"] = str(home)
            completed = subprocess.run(
                [str(_PYTHON), "-c", _SCRIPT, str(home), str(_HERMES), str(report)],
                cwd=str(home),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            detail = ""
            if report.is_file():
                detail = report.read_text(encoding="utf-8")
            self.assertEqual(
                completed.returncode,
                0,
                completed.stderr[-1500:] + "\n" + detail,
            )
            payload = json.loads(detail)
        self.assertEqual(payload["agent_error"], "")
        self.assertTrue(payload["enabled"])
        self.assertTrue(payload["agent_enabled"])
        self.assertEqual(payload["before"], ["zola_forget_scope", "zola_kept_today", "zola_save", "zola_undo"])
        self.assertEqual(payload["after"], ["zola_forget_scope", "zola_kept_today", "zola_save", "zola_undo"])
        self.assertIn("zola_save", payload["save_query"])
        self.assertIn("zola_undo", payload["save_query"])
        self.assertIn("zola_save", payload["remember_query"])
        self.assertIn("zola_save", payload["lasting_query"])
        self.assertIn("zola_forget_scope", payload["forget_query"])
        self.assertEqual(payload["hashes"], _APPROVED)
        self.assertEqual(payload["ambiguous_state"], "refused")
        self.assertEqual(payload["ambiguous_reason"], "memory_unavailable")
        self.assertEqual(payload["refused_state"], "refused")
        self.assertEqual(payload["refused_reason"], "memory_unavailable")
        self.assertEqual(
            payload["refused_guidance"],
            "Say you can't do that right now; nothing was saved or removed.",
        )
        self.assertEqual(payload["boot_calls"], 0)
        self.assertGreaterEqual(payload["event"], 2)
        self.assertTrue(payload["provider_module"].startswith("_hermes_user_memory.zola_memory__source_"))
        self.assertTrue(payload["initialized"])
        self.assertTrue(payload["conn"])
        self.assertEqual(payload["save_state"], "complete", payload.get("save_reason"))
        self.assertEqual(payload["rows"], 1)
        self.assertEqual(payload["rows"], 1)
