"""P11-T7 R8: recall follows the ticket in one call, in either plugin order.

A real agent, serve's collector, and a minted client ticket. The episode is in
that turn. The next turn does not receive it.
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

from tests.temp_home import assert_temp_home

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_PYTHON = _HERMES / ".venv" / "Scripts" / "python.exe"
_MARKER = "Harborlane"

_SCRIPT = textwrap.dedent(
    r"""
    import json
    import os
    import sys
    from pathlib import Path

    home = Path(sys.argv[1])
    report_path = Path(sys.argv[2])
    os.environ["HERMES_HOME"] = str(home)
    sys.path.insert(0, sys.argv[3])
    os.chdir(home)

    def finish(payload):
        report_path.write_text(json.dumps(payload), encoding="utf-8")

    from agent.turn_context import _collect_pre_llm_call_context, compose_user_api_content
    from hermes_cli.plugins import discover_plugins, get_plugin_manager
    from plugins.memory import load_memory_provider
    from run_agent import AIAgent
    from tui_gateway.server import _load_enabled_toolsets
    import tui_gateway.server as gateway

    FIRST = "What is Harborlane doing?"
    SECOND = "What is Weatherperson doing?"

    discover_plugins()
    enabled = _load_enabled_toolsets("cli")
    agent = AIAgent(
        model="test-model",
        api_key="test",
        base_url="http://127.0.0.1:9/v1",
        provider="openrouter",
        max_iterations=1,
        quiet_mode=True,
        skip_context_files=True,
        skip_memory=False,
        platform="tui",
        enabled_toolsets=enabled,
        disabled_toolsets=["memory"],
    )
    live = agent._memory_manager._providers[0]
    load_memory_provider("zola_memory", register_skills=False)
    package_name = type(live).__module__.rsplit(".", 1)[0]

    import importlib
    consolidate = importlib.import_module(package_name + ".consolidate")
    import uuid
    for name, summary in (
        ("Harborlane", "Harborlane token ALPHA."),
        ("Weatherperson", "Weatherperson token BETA."),
    ):
        entity = consolidate._upsert_entity(live._conn, None, name, "person", None)
        episode_id = str(uuid.uuid4())
        live._conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, summary, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        live._conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity),
        )
    live._conn.commit()

    import importlib
    origin = importlib.import_module("hermes_plugins.zola_workspace.origin")
    origin.install_wrap()
    session = {"session_key": agent.session_id or "s-recall"}
    gateway._current_runtime_session_record.set(session)
    gateway._sessions[agent.session_id or "s-recall"] = session

    manager = get_plugin_manager()

    def reorder(memory_first):
        hooks = list(manager._hooks.get("pre_llm_call") or [])
        def rank(callback):
            module_name = getattr(callback, "__module__", "") or ""
            if "zola_memory" in module_name:
                return 0 if memory_first else 1
            if "zola_workspace" in module_name:
                return 1 if memory_first else 0
            return 2
        manager._hooks["pre_llm_call"] = sorted(hooks, key=rank)

    def context_for(text, turn_id):
        origin.mint(session, text)
        block = _collect_pre_llm_call_context(
            agent,
            effective_task_id="task-recall",
            turn_id=turn_id,
            original_user_message=text,
            messages=[{"role": "user", "content": text}],
            conversation_history=None,
        )
        return compose_user_api_content(text, "", block or "") or ""

    def names():
        found = []
        for callback in manager._hooks.get("pre_llm_call") or []:
            module_name = getattr(callback, "__module__", "") or ""
            if "zola_" in module_name:
                found.append(getattr(callback, "__name__", "") + "@" + module_name.split(".")[1])
        return found

    reorder(False)
    order_workspace_first = names()
    workspace_first = context_for(FIRST, "turn-ws-first")
    followed = context_for(SECOND, "turn-ws-second")
    reorder(True)
    order_memory_first = names()
    memory_first = context_for(FIRST, "turn-mem-first")
    finish({
        "order_workspace_first": order_workspace_first,
        "order_memory_first": order_memory_first,
        "workspace_first_alpha": "ALPHA" in workspace_first,
        "workspace_first_alpha_count": workspace_first.count("ALPHA"),
        "followed_alpha": "ALPHA" in followed,
        "followed_beta": "BETA" in followed,
        "memory_first_alpha": "ALPHA" in memory_first,
        "memory_first_alpha_count": memory_first.count("ALPHA"),
        "wrapped": bool(getattr(gateway._methods.get("prompt.submit"), "_p9_fix_arm_wrap", False)),
    })
    """
)


class RecallOrderLiveTests(unittest.TestCase):
    def test_both_plugin_orders_recall_this_turn_only(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p11t7-recall-") as tmp:
            home = assert_temp_home(Path(tmp))
            for source, name in ((_MEMORY, "zola_memory"), (_WORKSPACE, "zola_workspace")):
                shutil.copytree(
                    source,
                    home / "plugins" / name,
                    ignore=shutil.ignore_patterns("tests", "slowtests", "__pycache__", "*.pyc"),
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
                "    - zola_memory\n"
                "    - zola_workspace\n",
                encoding="utf-8",
            )
            report = home / "recall-order.json"
            env = os.environ.copy()
            env["HERMES_HOME"] = str(home)
            completed = subprocess.run(
                [str(_PYTHON), "-c", _SCRIPT, str(home), str(report), str(_HERMES)],
                cwd=str(home),
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            detail = report.read_text(encoding="utf-8") if report.is_file() else ""
            self.assertEqual(
                completed.returncode,
                0,
                (completed.stderr or "")[-2000:] + "\n" + (completed.stdout or "")[-500:] + "\n" + detail,
            )
            payload = json.loads(detail)
        self.assertTrue(payload["wrapped"], payload)
        self.assertTrue(payload["workspace_first_alpha"], payload)
        self.assertEqual(payload["workspace_first_alpha_count"], 1, payload)
        self.assertTrue(payload["followed_beta"], payload)
        self.assertFalse(payload["followed_alpha"], payload)
        self.assertTrue(payload["memory_first_alpha"], payload)
        self.assertEqual(payload["memory_first_alpha_count"], 1, payload)


if __name__ == "__main__":
    unittest.main()
