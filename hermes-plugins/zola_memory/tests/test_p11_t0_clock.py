"""The approved call sites follow the one memory clock."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
for _entry in (str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import fact_index
import forget
import taint
import time_context

FIXED = datetime(2026, 6, 1, 12, 0, 0, tzinfo=timezone.utc)


class SharedClockTests(unittest.TestCase):
    def setUp(self) -> None:
        time_context.set_clock_for_tests(lambda: FIXED)

    def tearDown(self) -> None:
        time_context.set_clock_for_tests(None)
        taint.set_store_path_for_tests(None)

    def test_memory_stamps_and_hold_ages_use_the_clock(self) -> None:
        self.assertEqual(forget._utc_now(), "2026-06-01T12:00:00Z")
        self.assertEqual(fact_index._utc_now(), "2026-06-01T12:00:00Z")
        self.assertEqual(time_context.wall_timestamp(), FIXED.timestamp())
        state = forget.ForgetSessionState()
        forget.mark_drop(state, "PersonA")
        self.assertEqual(
            list(state.disposition_drops.values()),
            [FIXED.timestamp() + forget.DISPOSITION_ENTRY_TTL_MINUTES * 60],
        )
        state.hold_started_at = FIXED.timestamp()
        self.assertFalse(forget.hold_expired_wall(state))

    def test_taint_mark_uses_the_clock(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "taint.sqlite"
            taint.set_store_path_for_tests(path)
            taint.mark_tainted("session-a")
            conn = taint._connect(path)
            try:
                row = conn.execute(
                    "SELECT first_tainted_at FROM session_taint WHERE session_id = ?",
                    ("session-a",),
                ).fetchone()
            finally:
                conn.close()
        self.assertEqual(row[0], FIXED.timestamp())


if __name__ == "__main__":
    unittest.main()
