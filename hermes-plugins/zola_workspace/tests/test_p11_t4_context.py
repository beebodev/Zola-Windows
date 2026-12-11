"""N-3: an injection block marks the turn. Her text is not the user message."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

_PLUGIN = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_PLUGIN)):
    if _entry not in sys.path:
        sys.path.insert(0, _entry)

import surface
import turn_context


class ZolaContextTests(unittest.TestCase):
    def tearDown(self) -> None:
        turn_context.clear_all_for_tests()

    def test_injection_block_sets_the_mark(self) -> None:
        with mock.patch.object(surface, "pre_llm_call_hook", return_value="untrusted block"):
            returned = turn_context.pre_llm_call_hook(
                turn_id="turn-z",
                task_id="sess",
                session_id="sess",
                platform="tui",
                parent_session_id="",
                user_message="Yes, remember that.",
            )
        self.assertEqual(returned, "untrusted block")
        record = turn_context.get_record("turn-z")
        self.assertIsNotNone(record)
        self.assertEqual(record.zola_context, 1)
        self.assertEqual(record.user_message, "Yes, remember that.")
        self.assertNotIn("untrusted", record.user_message)

    def test_no_block_leaves_the_mark_clear(self) -> None:
        with mock.patch.object(surface, "pre_llm_call_hook", return_value=None):
            returned = turn_context.pre_llm_call_hook(
                turn_id="turn-b",
                task_id="sess",
                session_id="sess",
                platform="tui",
                user_message="I left the garage door up.",
            )
        self.assertIsNone(returned)
        record = turn_context.get_record("turn-b")
        self.assertEqual(record.zola_context, 0)
        self.assertEqual(record.user_message, "I left the garage door up.")


if __name__ == "__main__":
    unittest.main()
