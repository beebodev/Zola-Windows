"""Renderer output and forgotten store lines are not outside changes. Notices stay silent."""

from __future__ import annotations

import os
import sys
import tempfile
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

import fact_index
import registry
import store
import time_context
from provider import ZolaMemoryProvider
from world import notebook

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _insert(conn, target, text, origin="save", indexed_at="2026-06-01T12:00:00Z", about_time=None):
    key = notebook.import_key(target, text)
    conn.execute(
        "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
        "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
        "indexed_at, about_time, save_session_id, save_turn_index, generation, in_file) "
        "VALUES (?, ?, ?, ?, ?, 'ordinary', NULL, NULL, NULL, 'active', NULL, NULL, ?, ?, NULL, NULL, 0, 1)",
        (str(uuid.uuid4()), target, text, key, origin, indexed_at, about_time),
    )
    conn.commit()
    return key


class NotebookNoticeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7notice_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 260\n  memory_char_limit: 260\n"
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        store.meta_set(self.conn, store.META_NOTEBOOK_NOTICE, "0")
        self.conn.commit()

    def tearDown(self) -> None:
        notebook.set_home_for_tests(None)
        self.conn.close()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _asides(self):
        folder = self.home / "memories"
        return list(folder.glob("USER.md.aside.*")) + list(folder.glob("MEMORY.md.aside.*"))

    def _break_seal(self) -> None:
        self.conn.execute("DELETE FROM render_records")
        self.conn.commit()

    def test_renderer_omit_and_age_are_not_an_outside_change(self) -> None:
        for index in range(10):
            _insert(
                self.conn,
                store.TARGET_USER,
                "Filler line %s stays in the store." % index,
                indexed_at="2026-05-%02dT12:00:00Z" % (index + 1),
            )
        _insert(
            self.conn,
            store.TARGET_USER,
            "The kiln thermometer sits on the blue tin.",
            indexed_at="2026-05-20T12:00:00Z",
            about_time="2026-05-20T12:00:00Z",
        )
        first = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(first.get("ok"), first)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 260)
        self.assertIn(" · ", user)
        self._break_seal()
        second = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(second.get("ok"), second)
        self.assertEqual(self._asides(), [])
        self.assertEqual(store.meta_get(self.conn, store.META_NOTEBOOK_NOTICE), "0")

    def test_forgotten_line_left_in_the_file_is_not_an_outside_change(self) -> None:
        kept = "The hall clock is five minutes fast."
        forgotten = "The old kiln key is brass."
        _insert(self.conn, store.TARGET_USER, kept, indexed_at="2026-05-01T12:00:00Z")
        _insert(self.conn, store.TARGET_USER, forgotten, indexed_at="2026-05-02T12:00:00Z")
        first = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(first.get("ok"), first)
        before = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn(forgotten, before)
        self.conn.execute(
            "UPDATE notebook_entries SET record_state = 'forgotten' WHERE text = ?",
            (forgotten,),
        )
        self.conn.commit()
        (self.home / "memories" / "USER.md").write_text(before, encoding="utf-8")
        second = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(second.get("ok"), second)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn(kept, user)
        self.assertNotIn(forgotten, user)
        self.assertEqual(self._asides(), [])
        self.assertEqual(store.meta_get(self.conn, store.META_NOTEBOOK_NOTICE), "0")

    def test_a_real_outside_line_is_restored_and_not_spoken(self) -> None:
        kept = "The hall clock is five minutes fast."
        outside = "An outside line that the store never held."
        _insert(self.conn, store.TARGET_USER, kept, indexed_at="2026-05-01T12:00:00Z")
        first = notebook.render(self.conn, self.home, clock=NOW)
        self.assertTrue(first.get("ok"), first)
        path = self.home / "memories" / "USER.md"
        path.write_text(path.read_text(encoding="utf-8") + store.ENTRY_DELIMITER + outside, encoding="utf-8")
        fact_index.run_file_check(self.conn, self.home, force=True)
        user = path.read_text(encoding="utf-8")
        self.assertIn(kept, user)
        self.assertNotIn(outside, user)
        provider = ZolaMemoryProvider()
        provider.initialize("sid-notice", hermes_home=str(self.home))
        registry.put("sid-notice", provider)
        try:
            turn = time_context.handle_pre_llm_call(provider, session_id="sid-notice", platform="tui")
            ctx = (turn or {}).get("context") or ""
            self.assertNotIn(fact_index.NOTEBOOK_NOTICE, ctx)
            self.assertNotIn("changed outside", ctx)
            self.assertNotIn(outside, ctx)
        finally:
            provider.shutdown()
            registry.clear_for_tests()
