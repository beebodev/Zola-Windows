"""Hashes last while the conversation can be resumed. Raw content stays at 7 days."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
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
from world import fingerprints

NOW = datetime(2026, 6, 2, tzinfo=timezone.utc)
PAGE = "The ferry schedule says the early boat leaves at seven."


def _sessions(path: Path, rows) -> None:
    conn = sqlite3.connect(str(path))
    conn.execute(
        "CREATE TABLE sessions (id TEXT PRIMARY KEY, parent_session_id TEXT, ended_at TEXT)"
    )
    for sid, parent, ended in rows:
        conn.execute(
            "INSERT INTO sessions (id, parent_session_id, ended_at) VALUES (?, ?, ?)",
            (sid, parent, ended),
        )
    conn.commit()
    conn.close()


class RetentionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7keep_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        self.state = self.home / "state.db"

    def tearDown(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _capture(self, session, lineage) -> None:
        fingerprints.capture(
            self.conn, session, "web", "page", "-", PAGE, NOW, lineage_key=lineage,
        )

    def _blobs(self) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE state = 'present'"
        ).fetchone()[0]

    def test_day_eight_keeps_the_hash_while_the_session_exists(self) -> None:
        _sessions(self.state, [("parent", None, None)])
        self._capture("parent", "parent")
        later = NOW + timedelta(days=8)
        fingerprints.sweep_expired(self.conn, later)
        self.assertEqual(
            fingerprints.release_unresumable(self.conn, self.state), "released",
        )
        self.assertEqual(self._blobs(), 1)
        rows = list(self.conn.execute(
            "SELECT state, expires_at, key_id, length(COALESCE(signature_blob, X'')) FROM fingerprint_seen"
        ))
        self.assertEqual(
            fingerprints.coverage(self.conn, "parent", tainted=True, now=later, lineage_key="parent"),
            "present",
            rows,
        )
        self.assertIsNotNone(
            fingerprints.matching_item(self.conn, "parent", PAGE, later, "parent")
        )

    def test_an_ended_session_row_still_keeps_the_hash(self) -> None:
        _sessions(self.state, [("parent", None, "2026-06-03T00:00:00Z")])
        self._capture("parent", "parent")
        self.assertEqual(fingerprints.release_unresumable(self.conn, self.state), "released")
        self.assertEqual(self._blobs(), 1)

    def test_compression_keeps_the_hash_until_every_member_is_gone(self) -> None:
        _sessions(self.state, [("parent", None, None), ("child", "parent", None)])
        self._capture("parent", "parent")
        self._capture("child", "parent")
        root = self.conn.execute(
            "SELECT root_at_capture FROM fingerprint_membership WHERE session_id = 'child'"
        ).fetchone()[0]
        self.assertEqual(root, "parent")
        self.assertEqual(
            fingerprints.coverage(self.conn, "child", tainted=True, now=NOW, lineage_key="child"),
            "present",
        )
        self.assertIsNotNone(fingerprints.matching_item(self.conn, "child", PAGE, NOW, "child"))
        self.conn.execute(
            "UPDATE fingerprint_membership SET root_at_capture = 'rewritten' WHERE session_id = 'child'"
        )
        self.conn.commit()
        self._capture("child", "other-root")
        root = self.conn.execute(
            "SELECT root_at_capture FROM fingerprint_membership WHERE session_id = 'child'"
        ).fetchone()[0]
        self.assertEqual(root, "rewritten")
        self.state.unlink()
        _sessions(self.state, [("child", None, None)])
        self.assertEqual(fingerprints.release_unresumable(self.conn, self.state), "released")
        self.assertIsNotNone(fingerprints.matching_item(self.conn, "child", PAGE, NOW, "parent"))
        parent_rows = self.conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = 'parent'"
        ).fetchone()[0]
        self.assertEqual(parent_rows, 0)
        self.state.unlink()
        _sessions(self.state, [])
        self.assertEqual(fingerprints.release_unresumable(self.conn, self.state), "released")
        self.assertEqual(self._blobs(), 0)

    def test_an_unreadable_state_db_deletes_nothing(self) -> None:
        self._capture("parent", "parent")
        self.state.write_text("not a database", encoding="utf-8")
        self.assertEqual(fingerprints.release_unresumable(self.conn, self.state), "unreadable")
        self.assertEqual(self._blobs(), 1)
        missing = self.home / "missing-state.db"
        self.assertEqual(fingerprints.release_unresumable(self.conn, missing), "unreadable")
        self.assertEqual(self._blobs(), 1)

    def test_an_already_expired_hash_stays_unknown_after_a_new_read(self) -> None:
        fingerprints.capture(self.conn, "parent", "web", "old", "-", PAGE, NOW, lineage_key="parent")
        self.conn.execute(
            "UPDATE fingerprint_seen SET expires_at = ? WHERE item_id = 'old'",
            ("2026-06-01T00:00:00Z",),
        )
        self.conn.commit()
        fingerprints.sweep_expired(self.conn, NOW)
        fingerprints.capture(
            self.conn, "parent", "web", "new", "-",
            "The late boat leaves at nine from the south dock.", NOW, lineage_key="parent",
        )
        self.assertEqual(
            fingerprints.coverage(self.conn, "parent", tainted=True, now=NOW, lineage_key="parent"),
            "unknown",
        )


if __name__ == "__main__":
    unittest.main()
