"""Outside content is tainted before the tool runs. A missed capture stays unknown."""

from __future__ import annotations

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
from world import fingerprints, outside

_TAINT = "hermes_plugins.zola_workspace.taint"


class OutsideTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7out_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        self.marked = []
        fake = types.ModuleType(_TAINT)

        def mark_tainted(session_id, task_id=None):
            self.marked.append(session_id)

        fake.mark_tainted = mark_tainted
        fake.lineage_root = lambda session_id: "root-1"
        fake.is_tainted = lambda *args, **kwargs: True
        self._previous = sys.modules.get(_TAINT)
        self._bare = sys.modules.pop("taint", None)
        sys.modules[_TAINT] = fake
        outside.set_fail_for_tests(False)
        outside.set_timeout_for_tests(False)

    def tearDown(self) -> None:
        outside.set_fail_for_tests(False)
        outside.set_timeout_for_tests(False)
        outside.clear_turn_text_for_tests()
        fingerprints.set_capture_connection_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._previous is None:
            sys.modules.pop(_TAINT, None)
        else:
            sys.modules[_TAINT] = self._previous
        if self._bare is not None:
            sys.modules["taint"] = self._bare
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _state(self) -> str:
        row = self.conn.execute("SELECT state FROM fingerprint_seen").fetchone()
        return "" if row is None else str(row["state"])

    def test_a_taint_exception_blocks_the_tool(self) -> None:
        import command_forward

        def boom(*args, **kwargs):
            raise RuntimeError("taint")

        original = command_forward._provider_hook
        command_forward._provider_hook = boom
        try:
            result = command_forward.forward_pre_tool(tool_name="web_search", session_id="s-web")
        finally:
            command_forward._provider_hook = original
        self.assertEqual(result["action"], "block")

    def test_missing_taint_raises_before_an_outside_tool(self) -> None:
        saved = {}
        for name in list(sys.modules):
            if name == "taint" or name.endswith(".taint"):
                saved[name] = sys.modules.pop(name)
        try:
            with self.assertRaises(RuntimeError):
                outside.before_tool(tool_name="web_search", session_id="s-web", args={"q": "x"})
        finally:
            sys.modules.update(saved)

    def test_a_successful_read_is_present_for_the_lineage(self) -> None:
        page = "The ferry schedule says the early boat leaves at seven."
        outside.before_tool(
            tool_name="web_extract", session_id="s-web", tool_call_id="page-a", args={}
        )
        outside.after_tool(
            tool_name="web_extract",
            session_id="s-web",
            tool_call_id="page-a",
            result={"id": "page-a-body", "text": page},
        )
        states = [row["state"] for row in self.conn.execute("SELECT state FROM fingerprint_seen")]
        self.assertEqual(states, ["present"])
        now = datetime(2026, 6, 2, tzinfo=timezone.utc)
        self.assertEqual(
            fingerprints.coverage(self.conn, "s-web", tainted=True, now=now, lineage_key="root-1"),
            "present",
        )
        self.assertIsNotNone(
            fingerprints.matching_item(self.conn, "s-other", page, now, "root-1")
        )
        self.assertIsNone(fingerprints.matching_item(self.conn, "s-other", page, now))

    def test_failed_and_timed_out_capture_stay_pending(self) -> None:
        outside.before_tool(
            tool_name="web_extract", session_id="s-web", tool_call_id="page-b", args={}
        )
        self.assertEqual(self._state(), "pending")
        outside.set_fail_for_tests(True)
        with self.assertRaises(RuntimeError):
            outside.after_tool(
                tool_name="web_extract",
                session_id="s-web",
                tool_call_id="page-b",
                result="page",
            )
        self.assertEqual(self._state(), "pending")
        now = datetime.now(timezone.utc)
        self.assertEqual(
            fingerprints.coverage(self.conn, "s-web", tainted=True, now=now), "unknown"
        )
        outside.set_fail_for_tests(False)
        outside.set_timeout_for_tests(True)
        with self.assertRaises(TimeoutError):
            outside.after_tool(
                tool_name="web_extract",
                session_id="s-web",
                tool_call_id="page-b",
                result="page",
            )
        self.assertEqual(self._state(), "pending")

    def test_session_search_of_his_turns_does_not_taint(self) -> None:
        outside.before_tool(
            tool_name="session_search", session_id="s-web", tool_call_id="search-1", args={}
        )
        self.assertEqual(self.marked, [])
        self.assertEqual(self._state(), "pending")
        outside.after_tool(
            tool_name="session_search",
            session_id="s-web",
            tool_call_id="search-1",
            result={"messages": [{"role": "user", "content": "my own turn"}]},
        )
        self.assertEqual(self.marked, [])
        self.assertEqual(self._state(), "")

    def test_coverage_follows_lineage_after_restart(self) -> None:
        now = datetime(2026, 6, 2, tzinfo=timezone.utc)
        fingerprints.capture(
            self.conn,
            "sess-a",
            "email",
            "m1",
            "abc",
            "The alternator on the green truck is bad today",
            now,
            lineage_key="root-1",
        )
        again = store.open_store(self.home)
        try:
            self.assertEqual(
                fingerprints.coverage(
                    again, "sess-b", tainted=True, now=now, lineage_key="root-1"
                ),
                "present",
            )
            self.assertEqual(
                fingerprints.coverage(again, "sess-b", tainted=True, now=now),
                "unknown",
            )
        finally:
            again.close()

    def test_inside_tool_is_not_marked(self) -> None:
        outside.before_tool(tool_name="calculate", session_id="s-web", args={})
        self.assertEqual(self.marked, [])
        self.assertEqual(self._state(), "")


if __name__ == "__main__":
    unittest.main()
