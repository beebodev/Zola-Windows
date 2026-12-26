"""Notebook fit: omit by order, stay within the limit, leave the store."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import store
from world import notebook, startup

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _insert(conn, target, text, origin="save", indexed_at="2026-06-01T12:00:00Z", in_file=1):
    key = notebook.import_key(target, text)
    conn.execute(
        "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
        "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
        "indexed_at, about_time, save_session_id, save_turn_index, generation, in_file) "
        "VALUES (?, ?, ?, ?, ?, 'ordinary', NULL, NULL, NULL, 'active', NULL, NULL, ?, NULL, NULL, NULL, 0, ?)",
        (str(uuid.uuid4()), target, text, key, origin, indexed_at, in_file),
    )
    conn.commit()
    return key


class NotebookFitTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7fit_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 260\n  memory_char_limit: 260\n",
            encoding="utf-8",
        )
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)

    def tearDown(self) -> None:
        notebook.set_home_for_tests(None)
        self.conn.close()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _snapshot(self):
        rows = self.conn.execute(
            "SELECT id, text, record_state, in_file, origin_class FROM notebook_entries ORDER BY id"
        ).fetchall()
        return [tuple(row) for row in rows]

    def test_renderer_omits_by_order_and_leaves_the_store(self) -> None:
        unknown = "The old kiln key is brass."
        notify = "Mira starts choir on Wednesday."
        identity = "[identity] The user's name is Ada Pell."
        preference = "[preference] Ada wants short updates."
        old_save = "The hall clock is five minutes fast."
        family = "My son Corin drives a green Outback."
        newest = "Corin starts work on Monday."
        replaced = "He drives a green Outback."
        _insert(self.conn, store.TARGET_USER, unknown, origin="unknown", indexed_at="2026-05-01T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, notify, origin="notify", indexed_at="2026-05-02T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, identity, origin="unknown", indexed_at="2026-05-03T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, preference, origin="unknown", indexed_at="2026-05-04T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, old_save, indexed_at="2026-05-05T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, family, indexed_at="2026-05-06T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, replaced, indexed_at="2026-05-07T12:00:00Z", in_file=0)
        _insert(self.conn, store.TARGET_USER, newest, indexed_at="2026-06-01T12:00:00Z")
        before = self._snapshot()
        first = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(first.get("ok"), first)
        self.assertTrue(first.get("ready"), first)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 260)
        self.assertIn(newest, user)
        self.assertIn(family, user)
        self.assertIn("Ada Pell", user)
        self.assertIn("short updates", user)
        self.assertNotIn(unknown, user)
        self.assertNotIn(replaced, user)
        if notify in user:
            self.assertNotIn(old_save, user)
        self.assertEqual(self._snapshot(), before)
        second = notebook.render(self.conn, self.home, clock=NOW)
        again = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertEqual(again, user)
        self.assertTrue(second.get("ready"), second)
        self.assertEqual(self._snapshot(), before)

    def test_a_full_profile_still_says_who_the_user_is(self) -> None:
        identity = "[identity] The user's name is Ada Pell."
        _insert(self.conn, store.TARGET_USER, identity, origin="unknown", indexed_at="2026-05-01T12:00:00Z")
        for index in range(8):
            _insert(
                self.conn,
                store.TARGET_USER,
                "My son Corin drives car number %s." % index,
                indexed_at="2026-05-%02dT12:00:00Z" % (index + 2),
            )
        rendered = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(rendered.get("ok"), rendered)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 260)
        self.assertIn("Ada Pell", user)

    def test_overfull_start_is_ready_and_within_the_limit(self) -> None:
        for index in range(12):
            _insert(
                self.conn,
                store.TARGET_USER,
                "Filler line %s stays in the store." % index,
                indexed_at="2026-05-%02dT12:00:00Z" % (index + 1),
            )
        before = self._snapshot()
        started = startup.run(self.home, self.conn)
        status = notebook.read_status(self.home)
        self.assertTrue(started.get("ok"), started)
        self.assertTrue(status.get("ready"), status)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 260)
        self.assertEqual(self._snapshot(), before)
        self.assertGreater(len(before), 0)

    def test_status_write_survives_a_busy_status_file(self) -> None:
        notebook.write_status(self.home, ready=False, startup_id="1", reason="startup")
        path = notebook.status_path(self.home)
        held = open(path, "r+b")
        closer = threading.Timer(0.03, held.close)
        closer.start()
        try:
            notebook.write_status(self.home, ready=True, startup_id="2", reason="ok")
        finally:
            closer.cancel()
            try:
                held.close()
            except OSError:
                pass
        status = notebook.read_status(self.home)
        self.assertTrue(status.get("ready"), status)
        self.assertEqual(status.get("startup_id"), "2")
        self.assertEqual(status.get("reason"), "ok")
