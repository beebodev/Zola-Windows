"""P11-T6: the gateway's second provider load, then a real tool thread.

Discovery, one agent (initialize opens the connection), then
``load_memory_provider`` again, which is what the gateway cache does on the
first inbound message. The module global's connection is then None. The turn
hook runs on its own thread. The three tools run on a
``DaemonThreadPoolExecutor`` worker through ``handle_function_call``, which is
the gateway path and sets the session id from the agent.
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

_SCRIPT = textwrap.dedent(
    r"""
    import json
    import os
    import sys
    import threading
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
    from plugins.memory import load_memory_provider
    from run_agent import AIAgent
    from tui_gateway.server import _load_enabled_toolsets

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
        platform="cli",
        enabled_toolsets=enabled,
        disabled_toolsets=["memory"],
    )
    live = agent._memory_manager._providers[0]
    package_name = type(live).__module__.rsplit(".", 1)[0]
    package = sys.modules[package_name]
    before_global_open = getattr(getattr(package, "_provider", None), "_conn", None) is not None
    before_live_open = live._conn is not None
    live_id = id(live)

    load_memory_provider("zola_memory", register_skills=False)
    after_global = getattr(package, "_provider", None)
    after_global_open = getattr(after_global, "_conn", None) is not None
    after_live_open = live._conn is not None
    same_live = id(live) == live_id and live is agent._memory_manager._providers[0]

    def _turn():
        live.on_turn_start(1, "cedar latch token", turn_id="turn-1")

    turn = threading.Thread(target=_turn, name="turn")
    turn.start()
    turn.join()

    guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
    guard.evaluate_memory_taint = lambda *_args, **_kwargs: None
    parent = sys.modules.get("hermes_plugins.zola_workspace")
    if parent is None:
        parent = types.ModuleType("hermes_plugins.zola_workspace")
        parent.__path__ = []
        sys.modules[parent.__name__] = parent
    sys.modules[guard.__name__] = guard
    taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
    taint.lineage_root = lambda session: session or None
    taint.is_tainted = lambda *_args, **_kwargs: False
    sys.modules[taint.__name__] = taint
    turn_mod = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
    _turns = {}

    class _Rec:
        def __init__(self, message, session):
            self.user_message = message
            self.session_id = session
            self.zola_context = 0

    def _get_record(turn_id):
        return _turns.get(turn_id)

    turn_mod.get_record = _get_record
    sys.modules[turn_mod.__name__] = turn_mod

    from model_tools import handle_function_call
    from tools.daemon_pool import DaemonThreadPoolExecutor

    session_id = agent.session_id or ""
    latch = "cedar latch token"
    _turns["turn-save"] = _Rec(latch, session_id)

    def _call(name, args, sid, turn_id=""):
        return handle_function_call(name, args, session_id=sid, turn_id=turn_id)

    def _parse(raw):
        if not isinstance(raw, str):
            return {}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {}

    pool = DaemonThreadPoolExecutor(max_workers=1)
    save_raw = pool.submit(
        _call,
        "zola_save",
        {"text": latch, "said": latch, "about": "world", "sensitivity": "ordinary"},
        session_id,
        "turn-save",
    ).result(timeout=60)
    save = _parse(save_raw)

    def _counts():
        active = live._conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE origin_class = 'save' AND record_state = 'active'"
        ).fetchone()[0]
        try:
            renders = live._conn.execute("SELECT COUNT(*) FROM render_records").fetchone()[0]
        except Exception:
            renders = -1
        return int(active), int(renders)

    active_after_save, renders_before_forget = _counts()
    forget_raw = pool.submit(
        _call,
        "zola_forget_scope",
        {"scope": "fact", "about": "cedar latch token"},
        session_id,
    ).result(timeout=60)
    forget = _parse(forget_raw)
    active_after_forget, renders_after_forget = _counts()
    undo_raw = pool.submit(_call, "zola_undo", {}, session_id).result(timeout=60)
    undo = _parse(undo_raw)
    claim_raw = pool.submit(
        _call,
        "zola_save",
        {"op": "propose", "claims": []},
        session_id,
    ).result(timeout=60)
    claim = _parse(claim_raw)
    log_path = Path(home) / "logs" / "zola_memory.log"
    log_text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    events_before = log_text.count("zola_memory.tool_unavailable")
    missing_raw = pool.submit(
        _call,
        "zola_save",
        {"text": "cedar latch token", "about": "world", "sensitivity": "ordinary"},
        "",
    ).result(timeout=60)
    missing = _parse(missing_raw)
    log_after = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    pool.shutdown(wait=True)

    finish({
        "before_global_open": before_global_open,
        "before_live_open": before_live_open,
        "after_global_open": after_global_open,
        "after_live_open": after_live_open,
        "global_is_other": after_global is not live,
        "same_live": same_live,
        "turn_alive": turn.is_alive(),
        "save_state": save.get("state"),
        "save_reason": save.get("reason"),
        "active_after_save": active_after_save,
        "forget_state": forget.get("state"),
        "forget_reason": forget.get("reason"),
        "active_after_forget": active_after_forget,
        "renders_before_forget": renders_before_forget,
        "renders_after_forget": renders_after_forget,
        "undo_state": undo.get("state") or undo.get("status"),
        "undo_reason": undo.get("reason"),
        "claim_reason": claim.get("reason"),
        "missing_reason": missing.get("reason"),
        "unavailable_events": log_after.count("zola_memory.tool_unavailable") - events_before,
    })
    """
)


class LiveOrderTests(unittest.TestCase):
    def test_tools_use_the_session_provider_after_the_gateway_reloads(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            shutil.copytree(
                _MEMORY,
                home / "plugins" / "zola_memory",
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
                "    - zola_memory\n",
                encoding="utf-8",
            )
            report = home / "live-order.json"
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
            detail = report.read_text(encoding="utf-8") if report.is_file() else ""
            self.assertEqual(completed.returncode, 0, completed.stderr[-1500:] + "\n" + detail)
            payload = json.loads(detail)
        self.assertTrue(payload["before_global_open"])
        self.assertTrue(payload["before_live_open"])
        self.assertFalse(payload["after_global_open"])
        self.assertTrue(payload["after_live_open"])
        self.assertTrue(payload["global_is_other"])
        self.assertTrue(payload["same_live"])
        self.assertFalse(payload["turn_alive"])
        self.assertEqual(payload["save_state"], "complete", payload["save_reason"])
        self.assertEqual(payload["active_after_save"], 1)
        self.assertEqual(payload["forget_state"], "complete")
        self.assertEqual(payload["active_after_forget"], 0)
        self.assertGreater(payload["renders_after_forget"], payload["renders_before_forget"])
        self.assertEqual(payload["undo_reason"], "unsupported")
        self.assertEqual(payload["claim_reason"], "not_his_words")
        self.assertEqual(payload["missing_reason"], "memory_unavailable")
        self.assertEqual(payload["unavailable_events"], 1)
