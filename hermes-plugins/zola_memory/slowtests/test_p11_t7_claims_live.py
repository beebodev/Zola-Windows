"""P11-T7 R15: a real agent writes the two claims, then corrects, ends and undoes.

The stage table stays off. The harness is on only inside this process.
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

_SCRIPT = textwrap.dedent(
    r"""
    import json
    import os
    import sys
    import threading
    from pathlib import Path

    home = Path(sys.argv[1])
    report_path = Path(sys.argv[2])
    os.environ["HERMES_HOME"] = str(home)
    sys.path.insert(0, sys.argv[3])
    os.chdir(home)

    def finish(payload):
        report_path.write_text(json.dumps(payload), encoding="utf-8")

    from hermes_cli.plugins import discover_plugins
    from plugins.memory import load_memory_provider
    from run_agent import AIAgent
    from tui_gateway.server import _load_enabled_toolsets
    from model_tools import handle_function_call
    from tools.daemon_pool import DaemonThreadPoolExecutor
    import importlib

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
    stages = importlib.import_module(package_name + ".world.stages")
    importlib.import_module("hermes_plugins.zola_workspace.taint")
    turn_context = importlib.import_module("hermes_plugins.zola_workspace.turn_context")
    session_id = agent.session_id or "s-claims"
    pool = DaemonThreadPoolExecutor(max_workers=1)

    def turn(turn_id, message):
        def _start():
            live.on_turn_start(1, message, turn_id=turn_id)
        thread = threading.Thread(target=_start, name="turn")
        thread.start()
        thread.join()
        turn_context.record_pre_llm_call(
            turn_id=turn_id, session_id=session_id, user_message=message, platform="tui"
        )

    def call(turn_id, args):
        def _run():
            with stages.use_harness(("parent_of", "owns", "uses")):
                return handle_function_call(
                    "zola_save", args, session_id=session_id, turn_id=turn_id
                )
        raw = pool.submit(_run).result(timeout=60)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": str(raw)}

    import sqlite3
    import time
    state = sqlite3.connect(home / "state.db")
    state.execute(
        "INSERT OR REPLACE INTO sessions (id, source, started_at, parent_session_id) VALUES (?, 'tui', ?, NULL)",
        (session_id, time.time()),
    )
    state.commit()
    state.close()
    SON = "My son's name is Tobin."
    DRIVE = "He drives a green 4Runner."
    turn("t-son", SON)
    son = call("t-son", {"text": SON, "said": SON, "who": "Tobin", "predicate": "parent_of", "what": "son"})
    turn("t-drive", DRIVE)
    drive = call(
        "t-drive",
        {"text": DRIVE, "said": DRIVE, "who": "Tobin", "what": "4Runner", "predicate": "uses", "resolved": True},
    )
    CORRECT = "He drives a Tacoma."
    turn("t-correct", CORRECT)
    corrected = call(
        "t-correct",
        {"op": "correct", "text": CORRECT, "said": CORRECT, "who": "Tobin", "what": "Tacoma", "predicate": "uses", "resolved": True},
    )
    END = "Tobin is my son."
    turn("t-end", END)
    ended = call(
        "t-end",
        {"op": "end", "text": END, "said": END, "who": "Tobin", "predicate": "parent_of", "what": "son"},
    )
    undo_raw = pool.submit(
        lambda: handle_function_call("zola_undo", {}, session_id=session_id, turn_id="t-end")
    ).result(timeout=60)
    try:
        undo = json.loads(undo_raw)
    except json.JSONDecodeError:
        undo = {"raw": str(undo_raw)}
    pool.shutdown(wait=True)
    rows = live._conn.execute(
        "SELECT c.predicate, sub.name, COALESCE(obj.name, ''), c.record_state "
        "FROM claims c JOIN entities sub ON sub.id = c.subject_id "
        "LEFT JOIN entities obj ON obj.id = c.object_entity_id"
    ).fetchall()
    finish({
        "son": son,
        "drive": drive,
        "corrected": corrected,
        "ended": ended,
        "undo": undo,
        "rows": [list(row) for row in rows],
        "stage_off": all(value is None for value in stages.PREDICATE_STAGE.values()),
    })
    """
)


class ClaimLiveTests(unittest.TestCase):
    def test_the_agent_saves_corrects_ends_and_undoes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="p11t7-claims-") as tmp:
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
            report = home / "claims-live.json"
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
                (completed.stderr or "")[-2000:] + "\n" + detail,
            )
            payload = json.loads(detail)
        self.assertTrue(payload["stage_off"], payload)
        self.assertEqual(payload["son"].get("stored_as"), "claim", payload["son"])
        self.assertEqual(payload["drive"].get("stored_as"), "claim", payload["drive"])
        self.assertEqual(payload["corrected"].get("state"), "complete", payload["corrected"])
        self.assertEqual(payload["ended"].get("state"), "complete", payload["ended"])
        self.assertTrue(payload["undo"].get("ok"), payload["undo"])
        predicates = {row[0] for row in payload["rows"]}
        self.assertIn("parent_of", predicates, payload["rows"])
        self.assertTrue(predicates & {"owns", "uses"}, payload["rows"])
        people = {row[1] for row in payload["rows"]} | {row[2] for row in payload["rows"]}
        self.assertIn("Tobin", people, payload["rows"])
        self.assertTrue("4Runner" in people or "Tacoma" in people, payload["rows"])
