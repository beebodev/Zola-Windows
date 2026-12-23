"""P11-T6: discovery's hooks run on the turn the model actually sees.

Serve order, Hermes pin 345cd2b: ``discover_plugins`` returns before
``start_server`` (``hermes_cli/main.py:2510`` then ``:2569``). The agent
then builds, and the gateway calls ``load_memory_provider`` again on the
first inbound message. The turn context is ``_collect_pre_llm_call_context``
plus ``compose_user_api_content``, which is the user-message sidecar.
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

_EXPECTED = [
    "pre_llm_call:forward_time_context",
    "pre_llm_call:forward_adapter",
    "on_session_end:forward_session_end",
    "post_tool_call:forward_post_tool",
    "pre_tool_call:forward_pre_tool",
    "transform_tool_result:forward_transform",
    "post_llm_call:forward_post_llm",
]

_SCRIPT = textwrap.dedent(
    r"""
    import importlib
    import json
    import logging
    import os
    import sys
    from pathlib import Path

    home = Path(sys.argv[1])
    mode = sys.argv[2]
    report_path = Path(sys.argv[3])
    os.environ["HERMES_HOME"] = str(home)
    sys.path.insert(0, sys.argv[4])
    os.chdir(home)

    def finish(payload):
        report_path.write_text(json.dumps(payload), encoding="utf-8")

    from agent.turn_context import _collect_pre_llm_call_context, compose_user_api_content
    from agent.turn_finalizer import _invoke_hook_safely
    from hermes_cli.plugins import _dispatch_pre_tool_call_hooks, discover_plugins, get_plugin_manager
    from model_tools import handle_function_call
    from plugins.memory import load_memory_provider
    from run_agent import AIAgent
    from tui_gateway.server import _load_enabled_toolsets

    MARKER = "brass"
    LINE = "old conversation transcripts"
    SECRET = "forgotten-token"
    QUERY = "What about the porch hinge?"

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
    package_name = type(live).__module__.rsplit(".", 1)[0]
    load_memory_provider("zola_memory", register_skills=False)

    manager = get_plugin_manager()
    registered = []
    invoked = []
    for hook_name, callbacks in list(manager._hooks.items()):
        wrapped = []
        for callback in callbacks:
            module_name = getattr(callback, "__module__", "") or ""
            if "zola_memory" not in module_name:
                wrapped.append(callback)
                continue
            key = hook_name + ":" + getattr(callback, "__name__", "")
            registered.append(key)

            def _wrap(*args, _callback=callback, _key=key, **kwargs):
                invoked.append(_key)
                return _callback(*args, **kwargs)

            _wrap.__name__ = getattr(callback, "__name__", "hook")
            _wrap.__module__ = module_name
            wrapped.append(_wrap)
        manager._hooks[hook_name] = wrapped

    forget_mod = importlib.import_module(package_name + ".forget")
    forget_mod.set_client_origin_override_for_tests(True)
    session_id = agent.session_id or ""

    def context_for(text, turn_id):
        block = _collect_pre_llm_call_context(
            agent,
            effective_task_id="task-live",
            turn_id=turn_id,
            original_user_message=text,
            messages=[{"role": "user", "content": text}],
            conversation_history=None,
        )
        wire = compose_user_api_content(text, "", block or "") or ""
        return wire

    if mode == "restart":
        wire = context_for(QUERY, "turn-restart")
        finish({
            "mode": "restart",
            "has_line": LINE in wire,
            "has_time": "[Time:" in wire,
            "line_has_secret": SECRET.encode("utf-8") in wire.encode("utf-8"),
        })
        raise SystemExit(0)

    import types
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
    hinge = "The porch hinge pin is brass."
    _turns["turn-save"] = _Rec(hinge, session_id)

    saved_raw = handle_function_call(
        "zola_save",
        {"text": hinge, "said": hinge, "about": "world", "sensitivity": "ordinary"},
        session_id=session_id,
        turn_id="turn-save",
    )
    try:
        saved = json.loads(saved_raw) if isinstance(saved_raw, str) else {}
    except json.JSONDecodeError:
        saved = {}
    first = context_for(QUERY, "turn-1")
    live._conn.execute(
        "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
        "VALUES ('hook-live-1', 'source', 1, ?, '2026-12-16T00:00:00Z')",
        (json.dumps({"forgotten": SECRET}),),
    )
    live._conn.commit()
    generation = importlib.import_module(package_name + ".world.generation")
    generation.set_assemble_mid_hook_for_tests(generation.harness_bump_read_generation_for_tests)
    second = context_for(QUERY, "turn-2")
    _dispatch_pre_tool_call_hooks(
        "zola_save",
        {"text": "again", "about": "world", "sensitivity": "ordinary"},
        session_id=session_id,
        turn_id="turn-3",
    )
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    def _reply(text):
        message = SimpleNamespace(
            content=text,
            tool_calls=None,
            role="assistant",
            reasoning=None,
            reasoning_content=None,
            reasoning_details=None,
        )
        choice = SimpleNamespace(message=message, finish_reason="stop")
        return SimpleNamespace(choices=[choice], model="test-model", usage=None)

    after_save = importlib.import_module(package_name + ".world.after_save")
    after_save.set_model_for_tests(
        lambda message, previous: {
            "proposals": [
                {
                    "said": hinge,
                    "about": "world",
                    "sensitivity": "ordinary",
                    "topic": "",
                }
            ]
        }
    )
    agent.client = MagicMock()
    agent.client.chat.completions.create.return_value = _reply("The hinge pin is brass.")
    agent.compression_enabled = False
    agent.save_trajectories = False
    reply = agent.run_conversation(hinge)
    agent._memory_manager.flush_pending(5)
    job = live._conn.execute(
        "SELECT pending_id, coverage, state FROM after_saves ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    import sqlite3
    import threading
    import time
    state_path = home / "state.db"
    state = sqlite3.connect(str(state_path))
    state.execute(
        "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, parent_session_id TEXT, ended_at TEXT)"
    )
    state.commit()
    state.close()
    live._conn.execute(
        "INSERT INTO fingerprint_seen ("
        "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, "
        "lineage_key, signature_blob, key_id) "
        "VALUES ('finished-session', 'old-item', 'web', '-', '', 'present', "
        "'2020-01-01T00:00:00Z', '9999-12-31T00:00:00Z', 'finished-session', X'aabbccdd', 'deadbeef')"
    )
    live._conn.execute(
        "INSERT INTO fingerprint_membership (session_id, root_at_capture, captured_at) "
        "VALUES ('finished-session', 'finished-session', '2020-01-01T00:00:00Z')"
    )
    live._conn.commit()
    fps = importlib.import_module(package_name + ".world.fingerprints")
    forward = None
    for callback in manager._hooks.get("on_session_end", []):
        module_name = getattr(callback, "__module__", "") or ""
        if getattr(callback, "__name__", "") == "forward_session_end" and "zola_memory" in module_name:
            forward = sys.modules.get(module_name)
            break
    if forward is not None:
        prior = forward._MAINTAIN_THREAD
        if prior is not None:
            prior.join(3)
        forward._MAINTAIN_LAST = 0.0
    release_maintain = threading.Event()
    started_maintain = threading.Event()
    real_maintain = fps.maintain_off_turn

    def slow_maintain(*args, **kwargs):
        started_maintain.set()
        release_maintain.wait(2)
        return real_maintain(*args, **kwargs)

    fps.maintain_off_turn = slow_maintain
    began = time.perf_counter()
    _invoke_hook_safely(
        "on_session_end",
        logging.getLogger("hook-live"),
        session_id=session_id,
        turn_id="turn-3",
        completed=True,
        failed=False,
        interrupted=False,
    )
    hook_seconds = time.perf_counter() - began
    release_maintain.set()
    deadline = time.time() + 3
    rows_left = 1
    db_path = home / "zola_memory" / "zola_memory.db"
    while time.time() < deadline:
        check = sqlite3.connect(str(db_path))
        try:
            rows_left = check.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = 'finished-session'"
            ).fetchone()[0]
        finally:
            check.close()
        if rows_left == 0 and started_maintain.is_set():
            break
        time.sleep(0.05)
    log_path = home / "logs" / "zola_memory.log"
    before = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    before_count = before.count("zola_memory.hook_unavailable")
    missing_agent = agent
    missing_agent.session_id = "missing-session"
    missing = context_for("hello", "turn-missing")
    after = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
    finish({
        "mode": "full",
        "save_state": saved.get("state"),
        "save_reason": saved.get("reason"),
        "reply_completed": bool(reply.get("completed")) and bool(reply.get("final_response")),
        "snapshot_coverage": None if job is None else job["coverage"],
        "job_queued": job is not None,
        "job_state": None if job is None else job["state"],
        "has_marker": MARKER in first,
        "has_time": "[Time:" in first,
        "has_line": LINE in second,
        "withheld": MARKER not in second,
        "line_has_secret": SECRET.encode("utf-8") in second.encode("utf-8"),
        "registered": registered,
        "missing_hooks": [key for key in registered if key not in invoked],
        "no_provider_context": LINE not in missing and "[Time:" not in missing and MARKER not in missing,
        "unavailable_events": after.count("zola_memory.hook_unavailable") - before_count,
        "maintain": "fingerprint_maintain" in before,
        "maintain_live": started_maintain.is_set(),
        "rows_gone": rows_left == 0,
        "hook_seconds": hook_seconds,
    })
    """
)


class HookLiveOrderTests(unittest.TestCase):
    def test_discovery_hooks_reach_the_model_request(self) -> None:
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
            env = os.environ.copy()
            env["HERMES_HOME"] = str(home)

            def run(mode: str) -> dict:
                report = home / ("hook-live-%s.json" % mode)
                completed = subprocess.run(
                    [str(_PYTHON), "-c", _SCRIPT, str(home), mode, str(report), str(_HERMES)],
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
                return json.loads(detail)

            full = run("full")
            restart = run("restart")
        self.assertEqual(full["registered"], _EXPECTED, full)
        self.assertEqual(full["missing_hooks"], [], full)
        self.assertTrue(full["reply_completed"], full)
        self.assertTrue(full["job_queued"], full)
        self.assertNotEqual(full["snapshot_coverage"], "unknown", full)
        self.assertEqual(full["save_state"], "complete", full)
        self.assertTrue(full["has_marker"], full)
        self.assertTrue(full["has_time"], full)
        self.assertTrue(full["has_line"], full)
        self.assertTrue(full["withheld"], full)
        self.assertFalse(full["line_has_secret"], full)
        self.assertTrue(full["no_provider_context"], full)
        self.assertGreaterEqual(full["unavailable_events"], 1, full)
        self.assertTrue(full["maintain"], full)
        self.assertTrue(full["maintain_live"], full)
        self.assertTrue(full["rows_gone"], full)
        self.assertLess(full["hook_seconds"], 0.3, full)
        self.assertTrue(restart["has_line"], restart)
        self.assertTrue(restart["has_time"], restart)
        self.assertFalse(restart["line_has_secret"], restart)
