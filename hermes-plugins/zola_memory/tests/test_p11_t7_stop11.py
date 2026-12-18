"""Inline session_search capture, and briefing keeps that do not start with keep."""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import log as memlog
import store
from world import claim_writer, fingerprints, memory_tools, notebook, outside

_TAINT = "hermes_plugins.zola_workspace.taint"
_HIS = "The spare key stays under the blue pot."
_EMAIL = "The hall clock stops at four."
_NEW = "The kettle is on the back burner."
_GIST = "The crate has a green ribbon today."
_BODY = "The crate on the porch has a green ribbon."


def _plugin():
    name = "_zola_memory_pkg_init_stop11"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _MEMORY / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class _Agent:
    def __init__(self, session_id, db):
        self.session_id = session_id
        self._db = db
        self._current_turn_id = "turn-search"
        self._current_api_request_id = ""
        self._memory_manager = None
        self.valid_tool_names = {"session_search"}
        self.enabled_toolsets = None
        self.disabled_toolsets = None

    def _get_session_db_for_recall(self):
        return self._db


class Stop11Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7stop11_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        from world import notebook_import

        notebook_import.run_import(self.conn, self.home)
        claim_writer.set_connection_for_tests(self.conn)
        fingerprints.set_capture_home(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        plugin = _plugin()
        self._plugin_fp = importlib.import_module(plugin.__name__ + ".world.fingerprints")
        self._plugin_outside = importlib.import_module(plugin.__name__ + ".world.outside")
        self._plugin_tools = importlib.import_module(plugin.__name__ + ".world.memory_tools")
        self._plugin_writer = importlib.import_module(plugin.__name__ + ".world.claim_writer")
        self._plugin_notebook = importlib.import_module(plugin.__name__ + ".world.notebook")
        self._plugin_fp.set_capture_home(self.home)
        self._plugin_fp.set_capture_connection_for_tests(self.conn)
        self._plugin_writer.set_connection_for_tests(self.conn)
        self._plugin_notebook.set_home_for_tests(self.home)
        self._tainted = set()
        fake = types.ModuleType(_TAINT)

        def mark_tainted(session_id, task_id=None):
            self._tainted.add(str(session_id or ""))

        def is_tainted(session_id=None, task_id=None, *args, **kwargs):
            sid = session_id if session_id is not None else kwargs.get("session_id")
            return str(sid or "") in self._tainted

        fake.mark_tainted = mark_tainted
        fake.lineage_root = lambda session_id: str(session_id or "")
        fake.is_tainted = is_tainted
        self._previous = sys.modules.get(_TAINT)
        self._bare = sys.modules.pop("taint", None)
        sys.modules[_TAINT] = fake
        self._records = {}
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda turn_id: self._records.get(turn_id)
        self._saved_turn = sys.modules.get("hermes_plugins.zola_workspace.turn_context")
        sys.modules["hermes_plugins.zola_workspace.turn_context"] = turn
        guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
        guard.evaluate_memory_taint = lambda *args, **kwargs: None
        self._saved_guard = sys.modules.get("hermes_plugins.zola_workspace.guards")
        sys.modules["hermes_plugins.zola_workspace.guards"] = guard
        outside.clear_turn_text_for_tests()
        self._plugin_outside.clear_turn_text_for_tests()
        self._transform_calls = 0
        self._install_hooks()

    def tearDown(self) -> None:
        self._remove_hooks()
        outside.clear_turn_text_for_tests()
        self._plugin_outside.clear_turn_text_for_tests()
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        self._plugin_fp.set_capture_connection_for_tests(None)
        self._plugin_fp.set_capture_home(None)
        self._plugin_writer.set_connection_for_tests(None)
        self._plugin_notebook.set_home_for_tests(None)
        notebook.set_home_for_tests(None)
        if self._previous is None:
            sys.modules.pop(_TAINT, None)
        else:
            sys.modules[_TAINT] = self._previous
        if self._bare is not None:
            sys.modules["taint"] = self._bare
        if self._saved_turn is None:
            sys.modules.pop("hermes_plugins.zola_workspace.turn_context", None)
        else:
            sys.modules["hermes_plugins.zola_workspace.turn_context"] = self._saved_turn
        if self._saved_guard is None:
            sys.modules.pop("hermes_plugins.zola_workspace.guards", None)
        else:
            sys.modules["hermes_plugins.zola_workspace.guards"] = self._saved_guard
        self.conn.close()
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _install_hooks(self) -> None:
        from hermes_cli.plugins import get_plugin_manager

        manager = get_plugin_manager()
        manager._discovered = True
        plugin = _plugin()
        outside_mod = self._plugin_outside

        def pre(**kwargs):
            outside_mod.before_tool(**kwargs)
            return None

        def post(**kwargs):
            plugin.post_tool_call_hook(**kwargs)
            return None

        def transform(**kwargs):
            self._transform_calls += 1
            outside_mod.after_tool(**kwargs)
            return None

        self._hooks = {
            "pre_tool_call": pre,
            "post_tool_call": post,
            "transform_tool_result": transform,
        }
        for name, callback in self._hooks.items():
            manager._hooks.setdefault(name, []).append(callback)

    def _remove_hooks(self) -> None:
        from hermes_cli.plugins import get_plugin_manager

        manager = get_plugin_manager()
        for name, callback in getattr(self, "_hooks", {}).items():
            bucket = manager._hooks.get(name) or []
            manager._hooks[name] = [item for item in bucket if item is not callback]

    def _search_db(self):
        from hermes_state import SessionDB

        path = self.home / "session-search" / "state.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        return SessionDB(path)

    def _inline_search(self, session_id: str, db, call_id: str, **args) -> str:
        from agent.agent_runtime_helpers import invoke_tool

        self._plugin_outside.note_turn(session_id, "turn-search")
        agent = _Agent(session_id, db)
        return invoke_tool(agent, "session_search", args, session_id, tool_call_id=call_id)

    def _save(self, said: str, message: str, session_id: str, turn_id: str) -> dict:
        from tools.approval_context import _approval_turn_id

        self._records[turn_id] = types.SimpleNamespace(
            user_message=message, session_id=session_id, zola_context=False
        )
        token = _approval_turn_id.set(turn_id)
        try:
            return json.loads(
                self._plugin_tools.handle(
                    "zola_save",
                    {"said": said, "about": "world", "sensitivity": "ordinary"},
                )
            )
        finally:
            _approval_turn_id.reset(token)

    def _pending(self, session_id: str) -> int:
        return int(
            self.conn.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = ? AND state = 'pending'",
                (session_id,),
            ).fetchone()[0]
        )

    def _check_ran(self, text: str) -> int:
        row = self.conn.execute(
            "SELECT check_ran FROM notebook_entries WHERE text = ?",
            (text,),
        ).fetchone()
        self.assertIsNotNone(row)
        return int(row["check_ran"])

    def _mail(self, session_id: str) -> None:
        self._plugin_outside.note_turn(session_id, "turn-mail")
        self._plugin_outside.record_surfaced(
            session_id,
            [{
                "source": "gmail",
                "id": "mail-1",
                "gist": _GIST,
                "subject": "Crate",
                "body": _BODY,
            }],
        )

    def test_inline_search_of_his_words_lets_the_next_sentence_save(self) -> None:
        session = "sess-his"
        db = self._search_db()
        try:
            db.create_session("past-his", source="cli")
            db.append_message("past-his", role="user", content=_HIS)
            db._conn.commit()
            result = self._inline_search(
                session, db, "call-his", query="spare key", detail="full", limit=3
            )
            self.assertIn(_HIS, result)
            self.assertEqual(self._transform_calls, 0)
            self.assertEqual(self._pending(session), 0)
            saved = self._save(_NEW, _NEW, session, "turn-after-his")
            self.assertEqual(saved.get("state"), "complete", saved)
            self.assertEqual(self._check_ran(_NEW), 1)
        finally:
            db.close()

    def test_inline_search_of_an_email_line_is_captured(self) -> None:
        session = "sess-email"
        db = self._search_db()
        try:
            db.create_session("past-email", source="cli")
            db.append_message("past-email", role="user", content="What did the note say?")
            db.append_message("past-email", role="assistant", content=_EMAIL)
            db._conn.commit()
            result = self._inline_search(
                session, db, "call-email", query="hall clock", detail="full", limit=3
            )
            self.assertIn(_EMAIL, result)
            self.assertEqual(self._transform_calls, 0)
            self.assertEqual(self._pending(session), 0)
            now = datetime(2026, 6, 2, tzinfo=timezone.utc)
            self.assertIsNotNone(
                self._plugin_fp.matching_item(self.conn, session, _EMAIL, now, session)
            )
            saved = self._save(_NEW, _NEW, session, "turn-after-email")
            self.assertEqual(saved.get("state"), "complete", saved)
            self.assertEqual(self._check_ran(_NEW), 1)
            echoed = self._save(_EMAIL, _EMAIL, session, "turn-echo")
            self.assertNotEqual(echoed.get("state"), "complete", echoed)
            count = self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE text = ?",
                (_EMAIL,),
            ).fetchone()[0]
            self.assertEqual(count, 0)
        finally:
            db.close()

    def test_inline_search_with_no_results_lets_the_next_sentence_save(self) -> None:
        session = "sess-none"
        db = self._search_db()
        try:
            db.create_session("past-none", source="cli")
            db.append_message("past-none", role="user", content=_HIS)
            db._conn.commit()
            result = self._inline_search(
                session, db, "call-none", query="zzzxqv", detail="full", limit=3
            )
            self.assertIn("No matching sessions", result)
            self.assertEqual(self._transform_calls, 0)
            self.assertEqual(self._pending(session), 0)
            saved = self._save(_NEW, _NEW, session, "turn-after-none")
            self.assertEqual(saved.get("state"), "complete", saved)
            self.assertEqual(self._check_ran(_NEW), 1)
        finally:
            db.close()

    def test_a_failed_inline_search_stays_pending(self) -> None:
        session = "sess-fail"
        self._inline_search(session, None, "call-fail", query="spare key")
        self.assertEqual(self._transform_calls, 0)
        self.assertEqual(self._pending(session), 1)

    def test_write_down_gets_the_open_email_guidance(self) -> None:
        session = "sess-write"
        self._mail(session)
        refused = self._save(
            "Write down the part about the clock.",
            "Write down the part about the clock.",
            session,
            "turn-write",
        )
        self.assertNotEqual(refused.get("state"), "complete", refused)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ?",
            ("Write down the part about the clock.",),
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_add_to_notes_is_not_stored_as_his_note(self) -> None:
        session = "sess-notes"
        self._mail(session)
        refused = self._save(
            "Add that to my notes.",
            "Add that to my notes.",
            session,
            "turn-notes",
        )
        self.assertNotEqual(refused.get("state"), "complete", refused)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ?",
            ("Add that to my notes.",),
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_a_line_that_is_not_his_and_not_held_opens_the_email(self) -> None:
        session = "sess-open"
        self._mail(session)
        refused = self._save(
            "The hall clock stops at four.",
            "Keep the line about the hall clock.",
            session,
            "turn-open",
        )
        self.assertNotEqual(refused.get("state"), "complete", refused)
        guidance = str(refused.get("guidance") or "")
        self.assertIn("Open that email", guidance)
        self.assertIn("gmail_search", guidance)
        self.assertIn("gmail_read", guidance)
        self.assertIn("pending list or a summary is not the email", guidance)
        self.assertIn("exactly", guidance)
        self.assertIn("say so", guidance)


if __name__ == "__main__":
    unittest.main()
