"""P11-T0 counters: each decision fires once and the line has no subject text."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_PLUGIN = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_PLUGIN)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import guards
import log as wslog
import taint
import turn_context

SESSION = "sess-counter"
CONTENT = "Person A drives Vehicle 1."


def _seed(turn_id: str, message: str) -> None:
    turn_context.record_pre_llm_call(
        turn_id=turn_id,
        task_id=SESSION,
        session_id=SESSION,
        platform="tui",
        parent_session_id="",
        user_message=message,
    )


class CounterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        taint.set_store_path_for_tests(Path(self._dir.name) / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _key: None)
        turn_context.clear_all_for_tests()

    def tearDown(self) -> None:
        taint.reset_store_path_for_tests()
        turn_context.clear_all_for_tests()
        self._dir.cleanup()

    def _lines(self, caught) -> str:
        return "\n".join(caught.output)

    def test_taint_set_fires_once_on_the_transition(self) -> None:
        with self.assertLogs("zola_workspace", level="INFO") as first:
            taint.mark_tainted(SESSION)
        text = self._lines(first)
        self.assertEqual(text.count(wslog.LOG_EVENT_TAINT_SET), 1)
        self.assertIn("decision=set", text)
        self.assertIn("reason=content_seen", text)
        self.assertIn(f"session_id={SESSION}", text)
        self.assertNotIn(CONTENT, text)
        with self.assertRaises(AssertionError):
            with self.assertLogs("zola_workspace", level="INFO"):
                taint.mark_tainted(SESSION)

    def test_save_blocked_and_the_old_guard_line(self) -> None:
        taint.mark_tainted(SESSION)
        _seed("turn-save", CONTENT)
        with self.assertLogs("zola_workspace", level="INFO") as caught:
            blocked = guards.pre_tool_call_hook(
                tool_name="memory",
                args={"action": "add", "content": CONTENT},
                session_id=SESSION,
                turn_id="turn-save",
            )
        self.assertIsNotNone(blocked)
        text = self._lines(caught)
        self.assertIn(wslog.LOG_EVENT_SAVE_BLOCKED, text)
        self.assertIn(wslog.LOG_EVENT_GUARD, text)
        self.assertIn("decision=block", text)
        self.assertIn("reason=save_phrase", text)
        self.assertNotIn(CONTENT, text)

    def test_exact_words_blocked_carries_no_content(self) -> None:
        taint.mark_tainted(SESSION)
        _seed("turn-exact", "Remember the spare key is on the hook.")
        with self.assertLogs("zola_workspace", level="INFO") as caught:
            blocked = guards.evaluate_memory_taint(
                tool_name="memory",
                args={"action": "add", "content": CONTENT},
                session_id=SESSION,
                turn_id="turn-exact",
            )
        self.assertIsNotNone(blocked)
        text = self._lines(caught)
        self.assertIn(wslog.LOG_EVENT_EXACT_WORDS_BLOCKED, text)
        self.assertIn("reason=exact_words", text)
        self.assertNotIn(CONTENT, text)
        self.assertNotIn("spare key", text)

    def test_save_allowed_tainted_carries_no_content(self) -> None:
        taint.mark_tainted(SESSION)
        _seed("turn-allow", f"Remember {CONTENT}")
        with self.assertLogs("zola_workspace", level="INFO") as caught:
            allowed = guards.evaluate_memory_taint(
                tool_name="memory",
                args={"action": "add", "content": CONTENT},
                session_id=SESSION,
                turn_id="turn-allow",
            )
        self.assertIsNone(allowed)
        text = self._lines(caught)
        self.assertIn(wslog.LOG_EVENT_SAVE_ALLOWED_TAINTED, text)
        self.assertIn("decision=allow", text)
        self.assertIn("reason=exact_words", text)
        self.assertNotIn("Person A", text)
        self.assertNotIn("Vehicle 1", text)

    def test_untainted_save_emits_nothing(self) -> None:
        _seed("turn-clean", f"Remember {CONTENT}")
        out = {}
        with self.assertRaises(AssertionError):
            with self.assertLogs("zola_workspace", level="INFO"):
                out["allowed"] = guards.evaluate_memory_taint(
                    tool_name="memory",
                    args={"action": "add", "content": CONTENT},
                    session_id=SESSION,
                    turn_id="turn-clean",
                )
        self.assertIsNone(out["allowed"])
