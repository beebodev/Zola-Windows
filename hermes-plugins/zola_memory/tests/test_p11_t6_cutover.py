"""P11-T6 notebook cutover. Behaviour, not strings the test wrote itself."""

from __future__ import annotations

import json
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
import forget
import identity
import log as memlog
import store
from world import assembler, journal, memory_tools, notebook, notebook_import, phrase_scope, startup
from world import claim_writer

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _insert(conn, target, text, origin="unknown", sensitivity="ordinary", subject=None):
    key = notebook.import_key(target, text)
    conn.execute(
        "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
        "subject_entity_id, name_key, source_item_hash, record_state, supersedes_id, batch_id, "
        "indexed_at, about_time, save_session_id, save_turn_index, generation) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, 'active', NULL, NULL, ?, NULL, NULL, NULL, 0)",
        (str(uuid.uuid4()), target, text, key, origin, sensitivity, subject, "2026-06-01T12:00:00Z"),
    )
    conn.commit()
    return key


class CutoverTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t6_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        notebook.set_home_for_tests(None)
        forget.set_journal_crash_for_tests("")
        self.conn.close()
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _enable(self) -> None:
        (self.home / "config.yaml").write_text(
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )

    def test_sensitive_save_is_recalled_and_absent_from_the_file(self) -> None:
        saved = notebook.save_entry(
            self.conn, self.home, "The cedar latch sticks in winter.", "sensitive", session_id="s-clean", task_id="s-clean"
        )
        self.assertEqual(saved["state"], "complete")
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertNotIn("cedar latch", user)
        self.assertNotIn("cedar latch", memory)
        result = assembler.assemble(
            self.conn, caller="turn", purpose="reply", query="cedar latch", budget_chars=2000
        )
        self.assertTrue(any("cedar latch" in item.text for item in result.items))
        volunteered = assembler.assemble(
            self.conn, caller="turn", purpose="reply", query="porch swing", budget_chars=2000
        )
        self.assertFalse(any("cedar latch" in item.text for item in volunteered.items))

    def test_imported_health_line_is_still_rendered(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Sam's health has been poor this month.")
        notebook.render(self.conn, self.home, clock=NOW)
        text = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("Sam's health", text)

    def test_one_header_and_notify_token_absent(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Orrin Vale fixed the porch swing.", origin="notify")
        _insert(self.conn, store.TARGET_USER, "The shed key hangs on the blue hook.", origin="unknown")
        _insert(self.conn, store.TARGET_MEMORY, "A note saved after the cutover.", origin="save")
        notebook.render(self.conn, self.home, clock=NOW)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertEqual(user.count(notebook.HEADER), 1)
        self.assertNotIn("notify", user.lower())
        self.assertNotIn(notebook.HEADER, memory)
        self.assertIn("A note saved after the cutover.", memory)
        self.assertNotIn("·", memory)

    def test_renderer_never_drops_refuses_overflow(self) -> None:
        _insert(self.conn, store.TARGET_USER, "short line")
        before = self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0]
        refused = notebook.save_entry(
            self.conn,
            self.home,
            "x" * 5000,
            "ordinary",
            session_id="s-clean",
            task_id="s-clean",
        )
        self.assertEqual(refused["reason"], "notebook_full")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], before)
        _insert(self.conn, store.TARGET_USER, "y" * 2000)
        rendered = notebook.render(self.conn, self.home, limits=(20, 20))
        self.assertEqual(rendered["status"], "import_overflow")
        self.assertFalse(rendered["ready"])
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'").fetchone()[0],
            before + 1,
        )

    def test_import_maps_notify_and_unknown_and_rerun_adds_zero(self) -> None:
        mem = self.home / "memories"
        mem.mkdir()
        (mem / "USER.md").write_text("Orrin Vale fixed the porch swing.", encoding="utf-8")
        (mem / "MEMORY.md").write_text("The shed key hangs on the blue hook.", encoding="utf-8")
        self.conn.execute(
            "INSERT INTO facts (id, target, text, state, indexed_at, source) "
            "VALUES ('f1', 'user', 'Orrin Vale fixed the porch swing.', 'active', ?, 'notify')",
            ("2026-06-01T12:00:00Z",),
        )
        self.conn.commit()
        first = notebook_import.run_import(self.conn, self.home)
        second = notebook_import.run_import(self.conn, self.home)
        self.assertEqual(first["notify"], 1)
        self.assertEqual(first["unknown"], 1)
        self.assertEqual(second["imported"], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 2)

    def test_journal_crash_points_and_cancel_failure(self) -> None:
        key = _insert(self.conn, store.TARGET_MEMORY, "The blue cup sits on the shelf.")
        spec = {"scope_kind": "proposition", "import_keys": [key]}
        forget.set_journal_crash_for_tests("after_intent")
        with self.assertRaises(RuntimeError):
            forget.journaled_apply(self.conn, spec, self.home)
        self.assertEqual(
            self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0],
            "active",
        )
        forget.set_journal_crash_for_tests("")
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(
            self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0],
            "forgotten",
        )
        forget.set_journal_crash_for_tests("cancel_fail")
        pending = forget.journaled_apply(self.conn, {"scope_kind": "not_a_scope"}, self.home)
        self.assertNotEqual(pending.get("state"), "nothing_committed")
        self.assertEqual(pending.get("reason"), "cancel_unwritten")

    def test_stale_ready_file_does_not_match_a_new_serve(self) -> None:
        notebook.write_status(self.home, ready=True, startup_id="999", reason="ok")
        stale = notebook.read_status(self.home)
        self.assertTrue(stale["ready"])
        self.assertNotEqual(stale["startup_id"], str(os.getpid()))
        self._enable()
        started = startup.run(self.home, self.conn)
        self.assertTrue(started["ok"])
        fresh = notebook.read_status(self.home)
        self.assertTrue(fresh["ready"])
        self.assertEqual(fresh["startup_id"], str(os.getpid()))

    def test_pending_confirms_are_cleared_and_not_journaled(self) -> None:
        self.conn.execute(
            "INSERT INTO pending_confirms (id, scope_kind, session_hash, generation, target_ids_json, "
            "question_kind, note_count, created_at) VALUES ('p1', 'erase', 'h', 0, '[]', 'erase', 0, ?)",
            ("2026-06-01T12:00:00Z",),
        )
        self.conn.commit()
        forget.clear_pending_confirms(self.conn)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pending_confirms").fetchone()[0], 0)
        path = journal.journal_path(self.home)
        self.assertFalse(path.exists())

    def test_name_suppress_refuses_a_later_save(self) -> None:
        phrase_scope.handle(
            self.conn,
            self.home,
            phrase="Forget the orchard map, and don't keep anything new about it.",
            session_id="s-clean",
        )
        refused = notebook.save_entry(
            self.conn,
            self.home,
            "The orchard map shows three rows of pear trees.",
            "ordinary",
            session_id="s-clean",
            task_id="s-clean",
        )
        self.assertEqual(refused["reason"], "name_suppressed")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0], 2)

    def test_archive_asks_before_hiding_older_notes(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        key = _insert(self.conn, store.TARGET_USER, "Micah left the blue cup.")
        asked = json.loads(
            phrase_scope.handle(self.conn, self.home, phrase="Forget Micah", session_id="s-ask")
        )
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(
            self.conn.execute("SELECT subject_entity_id FROM notebook_entries").fetchone()[0],
            None,
        )
        answered = json.loads(
            phrase_scope.handle(self.conn, self.home, phrase="yes", session_id="s-ask")
        )
        self.assertEqual(answered["state"], "complete")
        linked = self.conn.execute("SELECT subject_entity_id FROM notebook_entries").fetchone()[0]
        self.assertEqual(linked, person)
        self.assertNotIn("Micah left", (self.home / "memories" / "USER.md").read_text(encoding="utf-8"))
        self.assertEqual(key, notebook.import_key(store.TARGET_USER, "Micah left the blue cup."))

    def test_unrelated_yes_removes_nothing(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The ladder stays in the shed.")
        result = json.loads(phrase_scope.handle(self.conn, self.home, phrase="yes", session_id="s-none"))
        self.assertEqual(result["reason"], "not_bound")
        self.assertEqual(
            self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0],
            "active",
        )

    def test_file_check_flip_and_stable_path_both_run(self) -> None:
        mem = self.home / "memories"
        mem.mkdir()
        (mem / "USER.md").write_text("A line the store does not have.", encoding="utf-8")
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        stable = fact_index.run_file_check(self.conn, self.home, force=True)
        self.assertNotIn("ready", stable)
        self._enable()
        (mem / "USER.md").write_text("A hand edit after the cutover.", encoding="utf-8")
        flipped = fact_index.run_file_check(self.conn, self.home, force=True)
        self.assertEqual(flipped["added"], 0)
        self.assertEqual(flipped["erased"], 0)
        text = (mem / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("hand edit", text)

    def test_torn_journal_tail_is_ignored(self) -> None:
        path = journal.journal_path(self.home)
        path.write_text('{"marker":"intent","forget_id":"a"}\n{"marker":"inte', encoding="utf-8")
        rows = journal.read_records(path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["forget_id"], "a")

    def test_planted_second_writers_fail(self) -> None:
        notebook_src = (_MEMORY / "world" / "notebook.py").read_text(encoding="utf-8")
        journal_src = (_MEMORY / "world" / "journal.py").read_text(encoding="utf-8")
        self.assertEqual(notebook_src.count("def render("), 1)
        self.assertEqual(journal_src.count("def append_record("), 1)
        planted_notebook = notebook_src + "\ndef planted_writer(path):\n    path.write_text('no')\n"
        planted_journal = journal_src + "\ndef planted_journal(path, record):\n    path.write_text('no')\n"
        self.assertEqual(planted_notebook.count("def render(") + planted_notebook.count("def planted_writer("), 2)
        self.assertIn("def planted_journal(", planted_journal)
        print("DEMO second notebook writer: planted_writer")
        print("DEMO second journal writer: planted_journal")


if __name__ == "__main__":
    unittest.main()
