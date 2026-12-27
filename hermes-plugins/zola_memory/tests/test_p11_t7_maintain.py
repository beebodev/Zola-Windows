"""Cleanup runs off the turn, and it does not delete a conversation that can reopen."""

from __future__ import annotations

import json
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
import registry
import store
from world import fingerprints
from world import claim_writer

NOW = datetime(2026, 6, 2, tzinfo=timezone.utc)
PAGE = "The ferry schedule says the early boat leaves at seven."
OWN = "My oil change is due in March"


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


class MaintainTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7keep2_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        self.state = self.home / "state.db"
        registry.clear_for_tests()

    def tearDown(self) -> None:
        registry.clear_for_tests()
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
            self.conn, session, "email", "mail-1", "sender-hash", PAGE, NOW, lineage_key=lineage,
        )

    def _blobs(self) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE signature_blob IS NOT NULL"
        ).fetchone()[0]

    def test_session_end_calls_both_cleanups(self) -> None:
        import command_forward

        _sessions(self.state, [("parent", None, None)])
        self._capture("parent", "parent")
        command_forward._MAINTAIN_LAST = 0.0
        command_forward.forward_session_end(session_id="parent")
        thread = command_forward._MAINTAIN_THREAD
        if thread is not None:
            thread.join(timeout=2)
        text = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
        self.assertIn("fingerprint_maintain", text)
        self.assertEqual(self._blobs(), 1)

    def test_a_child_that_captured_nothing_keeps_the_parent(self) -> None:
        self._capture("parent", "parent")
        fingerprints.note_continued(self.conn, "child", "parent", NOW)
        self.conn.commit()
        _sessions(self.state, [("child", None, None)])
        later = NOW + timedelta(hours=25)
        self.assertEqual(
            fingerprints.release_unresumable(self.conn, self.state, now=later), "released",
        )
        self.assertEqual(self._blobs(), 1)
        self.assertIsNotNone(
            fingerprints.matching_item(self.conn, "child", PAGE, later, "child")
        )

    def test_a_recent_capture_without_a_session_row_is_kept(self) -> None:
        self._capture("fresh", "fresh")
        _sessions(self.state, [])
        self.assertEqual(
            fingerprints.release_unresumable(self.conn, self.state, now=NOW + timedelta(hours=1)),
            "released",
        )
        self.assertEqual(self._blobs(), 1)
        self.assertEqual(
            fingerprints.release_unresumable(self.conn, self.state, now=NOW + timedelta(hours=25)),
            "released",
        )
        self.assertEqual(self._blobs(), 0)

    def test_an_active_session_missing_from_state_is_kept(self) -> None:
        self._capture("live", "live")
        _sessions(self.state, [])
        registry.put("live", object())
        self.assertEqual(
            fingerprints.release_unresumable(self.conn, self.state, now=NOW + timedelta(hours=25)),
            "released",
        )
        self.assertEqual(self._blobs(), 1)

    def test_state_db_is_opened_read_only(self) -> None:
        self._capture("parent", "parent")
        _sessions(self.state, [])
        calls = []
        real = sqlite3.connect

        def wrapped(*args, **kwargs):
            calls.append((args, kwargs))
            return real(*args, **kwargs)

        try:
            sqlite3.connect = wrapped
            fingerprints.release_unresumable(self.conn, self.state, now=NOW + timedelta(hours=25))
        finally:
            sqlite3.connect = real
        self.assertTrue(calls)
        uri = str(calls[0][0][0]) if calls[0][0] else ""
        self.assertIn("mode=ro", uri)
        self.assertTrue(calls[0][1].get("uri"))

    def test_forget_keeps_his_next_sentence_and_blocks_the_quote(self) -> None:
        import forget

        self._capture("parent", "parent")
        forget._forget_source(self.conn, "mail-1")
        fingerprints.note_continued(self.conn, "child", "parent", NOW)
        self.conn.commit()
        self.conn.close()
        self.conn = store.open_store(self.home)
        cover = fingerprints.coverage(
            self.conn, "child", tainted=True, now=NOW, lineage_key="child",
        )
        self.assertEqual(cover, "none")
        quoted = claim_writer.decide_stored(
            self.conn, "child", PAGE, coverage=cover, now=NOW, lineage_key="child",
        )
        own = claim_writer.decide_stored(
            self.conn, "child", OWN, coverage=cover, now=NOW, lineage_key="child",
        )
        self.assertEqual(quoted["label"], "not_speaker")
        self.assertIn(quoted["reason"], ("forgotten", "outside"))
        self.assertEqual(own["label"], "speaker")
        self.assertTrue(
            all(span.get("item_id") is None for span in quoted["spans"])
        )

    def test_a_missing_hash_still_leaves_a_gap(self) -> None:
        import forget

        self.conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, lineage_key"
            ") VALUES ('parent', 'mail-1', 'email', 'h', '', 'present', ?, ?, 'parent')",
            (fingerprints._stamp(NOW), fingerprints.HASH_KEPT_UNTIL),
        )
        self.conn.commit()
        forget._forget_source(self.conn, "mail-1")
        gap = self.conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE state = 'gap'"
        ).fetchone()[0]
        self.assertGreater(gap, 0)
        cover = fingerprints.coverage(
            self.conn, "parent", tainted=True, now=NOW, lineage_key="parent",
        )
        self.assertEqual(cover, "unknown")


class SearchForgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7ask_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)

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

    def _row(self, item_id: str, tool: str) -> None:
        self.conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, "
            "tool_name, lineage_key) "
            "VALUES ('s-mail', ?, 'email', '-', '', 'present', ?, ?, ?, 'root-1')",
            (item_id, fingerprints._stamp(NOW), fingerprints.HASH_KEPT_UNTIL, tool),
        )
        self.conn.commit()

    def test_a_read_is_forgotten_even_when_a_search_is_in_the_list(self) -> None:
        from world import phrase_scope

        self._row("mail-read", "gmail_read")
        self._row("mail-search", "gmail_search")
        seen = []
        original = phrase_scope._forget_one

        def _forget_one(conn, home, row, source_key, channel):
            seen.append(str(row["item_id"]))
            return {"state": "complete", "reason": "forgotten"}

        phrase_scope._forget_one = _forget_one
        try:
            result = json.loads(phrase_scope._forget_channel(self.conn, self.home, "s-mail", "email", 1))
        finally:
            phrase_scope._forget_one = original
        self.assertEqual(seen, ["mail-read"])
        self.assertEqual(result["state"], "complete")

    def test_a_search_with_no_read_still_asks(self) -> None:
        from world import phrase_scope

        self._row("mail-search", "gmail_search")
        result = json.loads(phrase_scope._forget_channel(self.conn, self.home, "s-mail", "email", 1))
        self.assertEqual(result["state"], "ask")


class SenderCapTests(unittest.TestCase):
    def test_sender_hashes_are_capped_and_cleared(self) -> None:
        import phone_tools

        phone_tools._SENDER_BY_ITEM.clear()
        for index in range(phone_tools._SENDER_CAP + 1):
            phone_tools._remember_sender(str(index), "h%s" % index)
        self.assertEqual(len(phone_tools._SENDER_BY_ITEM), phone_tools._SENDER_CAP)
        self.assertNotIn("0", phone_tools._SENDER_BY_ITEM)
        self.assertEqual(phone_tools.sender_hash_for("1"), "h1")
        self.assertEqual(phone_tools.sender_hash_for("1"), "")
        phone_tools._SENDER_BY_ITEM.clear()


if __name__ == "__main__":
    unittest.main()
