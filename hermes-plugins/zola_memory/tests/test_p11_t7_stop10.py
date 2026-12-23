"""Blocked tools, briefing words, and shown text held for the conversation."""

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
_SENTENCE = "The porch swing is already fixed."
_GIST = "The crate has a green ribbon today."
_BODY = "The crate on the porch has a green ribbon."
_TEXT = "The side gate is latched."


def _plugin():
    name = "_zola_memory_pkg_init_stop10"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _MEMORY / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class Stop10Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7stop10_", ignore_cleanup_errors=True)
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
        self._plugin_fp = importlib.import_module(_plugin().__name__ + ".world.fingerprints")
        self._plugin_fp.set_capture_home(self.home)
        self._plugin_fp.set_capture_connection_for_tests(self.conn)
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
        outside.set_fail_for_tests(False)
        outside.set_timeout_for_tests(False)

    def tearDown(self) -> None:
        outside.set_fail_for_tests(False)
        outside.set_timeout_for_tests(False)
        outside.clear_turn_text_for_tests()
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        self._plugin_fp.set_capture_connection_for_tests(None)
        self._plugin_fp.set_capture_home(None)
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

    def _mail(self, session_id: str) -> None:
        outside.note_turn(session_id, "turn-mail")
        outside.record_surfaced(
            session_id,
            [{
                "source": "gmail",
                "id": "mail-1",
                "gist": _GIST,
                "subject": "Crate",
                "body": _BODY,
            }],
        )

    def _save(self, said: str, message: str, session_id: str, turn_id: str, pointing: bool = False) -> dict:
        from tools.approval_context import _approval_turn_id

        self._records[turn_id] = types.SimpleNamespace(
            user_message=message, session_id=session_id, zola_context=False
        )
        token = _approval_turn_id.set(turn_id)
        body = {"said": said, "about": "world", "sensitivity": "ordinary"}
        if pointing:
            body["pointing"] = True
        try:
            return json.loads(memory_tools.handle("zola_save", body))
        finally:
            _approval_turn_id.reset(token)

    def _coverage(self, session_id: str) -> str:
        now = datetime(2026, 6, 2, tzinfo=timezone.utc)
        return fingerprints.coverage(
            self.conn, session_id, tainted=True, now=now, lineage_key=session_id
        )

    def _pending(self, session_id: str) -> int:
        return int(
            self.conn.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = ? AND state = 'pending'",
                (session_id,),
            ).fetchone()[0]
        )

    def test_a_blocked_tool_does_not_leave_the_check_waiting(self) -> None:
        session = "sess-block"
        self._mail(session)
        call = {
            "tool_name": "skill_manage",
            "session_id": session,
            "task_id": session,
            "tool_call_id": "call-skill",
            "args": {"action": "create"},
        }
        outside.before_tool(**call)
        self.assertEqual(self._pending(session), 1)
        _plugin().post_tool_call_hook(
            tool_name="skill_manage",
            result='{"error": "Blocked"}',
            status="blocked",
            session_id=session,
            tool_call_id="call-skill",
            args={"action": "create"},
        )
        self.assertEqual(self._pending(session), 0)
        self.assertEqual(self._coverage(session), "present")
        saved = self._save(_SENTENCE, _SENTENCE, session, "turn-after")
        self.assertEqual(saved.get("state"), "complete", saved)
        row = self.conn.execute(
            "SELECT text, check_ran FROM notebook_entries WHERE text = ?",
            (_SENTENCE,),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(int(row["check_ran"]), 1)

    def test_a_background_review_block_closes_the_same_row(self) -> None:
        session = "sess-review"
        self._mail(session)
        outside.before_tool(
            tool_name="skill_manage",
            session_id=session,
            tool_call_id="call-review",
            args={},
        )
        _plugin().post_tool_call_hook(
            tool_name="skill_manage",
            status="blocked",
            session_id=session,
            tool_call_id="call-review",
            result="{}",
        )
        self.assertEqual(self._pending(session), 0)
        self.assertEqual(self._coverage(session), "present")

    def test_a_failed_or_timed_out_tool_stays_unknown(self) -> None:
        session = "sess-fail"
        self._mail(session)
        call = {
            "tool_name": "skill_manage",
            "session_id": session,
            "tool_call_id": "call-fail",
            "args": {},
            "result": {"ok": False},
        }
        outside.before_tool(**call)
        outside.set_fail_for_tests(True)
        with self.assertRaises(RuntimeError):
            outside.after_tool(**call)
        outside.set_fail_for_tests(False)
        _plugin().post_tool_call_hook(
            tool_name="skill_manage",
            status="error",
            session_id=session,
            tool_call_id="call-fail",
            result="{}",
        )
        self.assertEqual(self._pending(session), 1)
        self.assertEqual(self._coverage(session), "unknown")
        outside.before_tool(
            tool_name="skill_manage",
            session_id=session,
            tool_call_id="call-time",
            args={},
        )
        outside.set_timeout_for_tests(True)
        with self.assertRaises(TimeoutError):
            outside.after_tool(
                tool_name="skill_manage",
                session_id=session,
                tool_call_id="call-time",
                args={},
                result={},
            )
        outside.set_timeout_for_tests(False)
        _plugin().post_tool_call_hook(
            tool_name="skill_manage",
            status="timeout",
            session_id=session,
            tool_call_id="call-time",
            result="{}",
        )
        self.assertGreaterEqual(self._pending(session), 1)
        self.assertEqual(self._coverage(session), "unknown")

    def test_a_mail_gist_is_not_held_as_the_sender_words(self) -> None:
        session = "sess-gist"
        self._mail(session)
        held = outside.turn_text(session)
        self.assertNotIn(_GIST, held)
        self.assertNotIn(_BODY, held)
        self.assertEqual(self._coverage(session), "present")
        refused = self._save(_GIST, "Keep the line about the ribbon.", session, "turn-keep")
        self.assertNotEqual(refused.get("state"), "complete", refused)
        guidance = str(refused.get("guidance") or "")
        self.assertIn("Open that email", guidance)
        self.assertIn("exactly", guidance)
        self.assertIn("say so", guidance)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ?", (_GIST,)
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_a_briefing_keep_still_says_open_the_email_when_other_text_is_held(self) -> None:
        session = "sess-brief-held"
        self._mail(session)
        outside._remember(
            session,
            {"text": "A skill note that is not the email."},
            "turn-mail",
            channel="tool_result",
        )
        refused = self._save(
            "The hall clock stops at four.",
            "Keep the line about the hall clock.",
            session,
            "turn-brief-held",
        )
        self.assertNotEqual(refused.get("state"), "complete", refused)
        guidance = str(refused.get("guidance") or "")
        self.assertIn("Open that email", guidance)
        self.assertIn("exactly", guidance)
        self.assertIn("say so", guidance)

    def test_a_text_is_held_only_when_the_row_has_the_sender_words(self) -> None:
        session = "sess-text"
        outside.note_turn(session, "turn-text")
        outside.record_surfaced(
            session,
            [{
                "source": "sms",
                "id": "text-1",
                "body": _TEXT,
                "gist": "A gate note.",
            }],
        )
        self.assertIn(_TEXT, outside.turn_text(session))
        self.assertNotIn("A gate note.", outside.turn_text(session))
        outside.record_surfaced(
            session,
            [{
                "source": "sms",
                "id": "text-2",
                "gist": "Only a gist, no body.",
            }],
        )
        self.assertNotIn("Only a gist, no body.", outside.turn_text(session))

    def test_shown_text_stays_for_the_whole_conversation(self) -> None:
        session = "sess-hold"
        outside.note_turn(session, "t1")
        outside._remember(session, {"body": _BODY}, "t1", channel="email")
        for step in range(2, 8):
            outside.note_turn(session, "t%d" % step)
        self.assertIn(_BODY, outside.turn_text(session))
        outside.clear_shown(session)
        self.assertEqual(outside.turn_text(session), [])

    def test_a_full_hold_drops_the_oldest_text(self) -> None:
        session = "sess-cap"
        outside.note_turn(session, "t1")
        outside._remember(session, "OLDEST line stays until the hold is full.", "t1")
        outside._remember(session, "word " * 8000, "t1")
        held = "".join(outside.turn_text(session))
        self.assertLessEqual(len(held), outside.TURN_TEXT_CAP)
        self.assertNotIn("OLDEST line stays until the hold is full.", held)
        self.assertTrue(held)

    def test_two_matching_lines_ask_which(self) -> None:
        session = "sess-two"
        outside.note_turn(session, "t1")
        outside._remember(
            session,
            {"body": "The porch light stays on until ten. The porch light is on the left."},
            "t1",
            channel="email",
        )
        asked = self._save(
            "Keep the line about the porch light.",
            "Keep the line about the porch light.",
            session,
            "turn-two",
            pointing=True,
        )
        self.assertNotEqual(asked.get("state"), "complete", asked)
        self.assertIn("Open that email", str(asked.get("guidance") or ""))
        self.assertIsNone(
            self.conn.execute(
                "SELECT id FROM notebook_entries WHERE text = ?",
                ("Keep the line about the porch light.",),
            ).fetchone()
        )


if __name__ == "__main__":
    unittest.main()
