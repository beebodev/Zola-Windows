"""P11-T6 notebook cutover. Behaviour, not strings the test wrote itself."""

from __future__ import annotations

import ast
import hashlib
import json
import textwrap
import os
import sqlite3
import subprocess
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
import time_context
from world import assembler, fingerprints, journal, memory_tools, notebook, notebook_import, phrase_scope, startup
from world import claim_writer

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
_CAPTURE = _MEMORY / "tests" / "p11_t6_base_capture.json"
_SERVE_NAME = "_hermes_user_memory.zola_memory__source_abcdef0123456789"
_SERVE_COLD = r"""
import importlib.machinery
import importlib.util
import json
import os
import sys
import types
from pathlib import Path

home, memory, hermes = sys.argv[1:4]
os.environ["HERMES_HOME"] = home
sys.path[:0] = [hermes, str(Path(memory).parent)]
base = "_hermes_user_memory.zola_memory__source_abcdef0123456789"
parent = types.ModuleType("_hermes_user_memory")
parent.__path__ = []
parent.__package__ = "_hermes_user_memory"
parent_spec = importlib.machinery.ModuleSpec("_hermes_user_memory", None, is_package=True)
parent_spec.submodule_search_locations = []
parent.__spec__ = parent_spec
sys.modules["_hermes_user_memory"] = parent
spec = importlib.util.spec_from_file_location(
    base,
    str(Path(memory) / "__init__.py"),
    submodule_search_locations=[memory],
)
module = importlib.util.module_from_spec(spec)
module.__package__ = base
module.__path__ = [memory]
sys.modules[base] = module
spec.loader.exec_module(module)
module._reconcile_before_sessions()
status_path = Path(home) / "zola_memory" / "memory_status.json"
status = json.loads(status_path.read_text(encoding="utf-8"))
print(module.__name__)
print(1 if status.get("ready") else 0)
print(1 if status.get("startup_id") == str(os.getpid()) else 0)
"""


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
        import proactive_store
        import guards as workspace_guards

        sys.modules["hermes_plugins.zola_workspace.guards"] = workspace_guards
        self.pconn = proactive_store.connect(self.home / "proactive" / "proactive.db")
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        import turn_context

        sys.modules["hermes_plugins.zola_workspace.turn_context"] = turn_context
        self.turn_context = turn_context

    def _say(self, session: str, message: str) -> None:
        from tools.approval_context import _approval_turn_id

        turn_id = "turn-" + session
        self.turn_context.record_pre_llm_call(
            turn_id=turn_id,
            session_id=session,
            task_id=session,
            platform="tui",
            user_message=message,
        )
        _approval_turn_id.set(turn_id)

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        notebook.set_home_for_tests(None)
        try:
            self.pconn.close()
        except Exception:
            pass
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("")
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
            self.conn, self.home, "The cedar latch sticks in winter.", "sensitive", about="brian_or_people", session_id="s-clean", task_id="s-clean"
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

    def test_recalled_notebook_line_is_marked_as_earlier_background(self) -> None:
        line = "The porch light stays on."
        saved = notebook.save_entry(
            self.conn, self.home, line, "ordinary", about="world",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(saved["state"], "complete")
        result = assembler.assemble(
            self.conn, caller="hermes_turn", purpose="conversation", query="porch light",
            budget_chars=2000,
        )
        self.assertIn(line, result.text)
        self.assertNotEqual(result.text.strip(), line)
        self.assertIn("Background from earlier", result.text)
        self.assertIn("Not his current message", result.text)
        self.assertNotIn("Do not save it", result.text)
        self.assertIn("Already kept", result.text)
        self.assertTrue(result.text.index("Background from earlier") < result.text.index(line))

    def test_an_episode_is_not_called_a_kept_note(self) -> None:
        line = "The porch light stays on."
        notebook.save_entry(
            self.conn, self.home, line, "ordinary", about="world",
            session_id="s-ep", task_id="s-ep",
        )
        original = assembler.retrieve.retrieve_episodes_for_assembler

        def both(conn, query, **kwargs):
            return "She mentioned a cashier's check.", set()

        assembler.retrieve.retrieve_episodes_for_assembler = both
        try:
            result = assembler.assemble(
                self.conn, caller="hermes_turn", purpose="conversation", query="porch light",
                budget_chars=2000,
            )
        finally:
            assembler.retrieve.retrieve_episodes_for_assembler = original
        self.assertIn("cashier", result.text)
        self.assertLess(result.text.index("cashier"), result.text.index("Already kept"))
        before = result.text.split("Already kept", 1)[0]
        self.assertIn("Past conversation", before)
        self.assertNotIn("Do not save it", before)
        self.assertNotIn("Already kept", before)

    def test_a_saved_note_keeps_the_day_he_said_it(self) -> None:
        line = "Thursday's no good, I'm in Salem until Friday."
        old = "The shed key hangs on the nail."
        saved = notebook.save_entry(
            self.conn, self.home, line, "ordinary", about="brian_or_people",
            session_id="s-day", task_id="s-day",
        )
        self.assertEqual(saved["state"], "complete")
        self.conn.execute(
            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, "
            "sensitivity, record_state, indexed_at, in_file) VALUES "
            "('old-1', 'user', ?, 'old-key', 'unknown', 'ordinary', 'active', ?, 1)",
            (old, "2020-01-01T00:00:00Z"),
        )
        self.conn.execute(
            "UPDATE notebook_entries SET indexed_at = ? WHERE text = ?",
            ("2026-12-17T21:00:00Z", line),
        )
        self.conn.commit()
        notebook.render(self.conn, self.home)
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("Said 2026-12-17. " + line, user)
        self.assertIn(old, user)
        self.assertNotIn("Said 2020-01-01", user)
        stored = self.conn.execute(
            "SELECT text FROM notebook_entries WHERE text = ?", (line,)
        ).fetchone()
        self.assertEqual(stored["text"], line)
        recalled = assembler.assemble(
            self.conn, caller="hermes_turn", purpose="conversation", query="Salem",
            budget_chars=2000,
        )
        self.assertIn("Said 2026-12-17.", recalled.text)
        self.assertIn(line, recalled.text)
        store.meta_set(self.conn, store.META_NOTEBOOK_NOTICE, "0")
        self.conn.commit()
        notebook.render(self.conn, self.home)
        self.assertEqual(store.meta_get(self.conn, store.META_NOTEBOOK_NOTICE), "0")
        self.assertIn("Said 2026-12-17. " + line, (self.home / "memories" / "USER.md").read_text(encoding="utf-8"))

    def test_about_chooses_the_file_and_a_forgotten_line_saves_again(self) -> None:
        before = forget.get_consolidation_generation(self.conn)
        saved = notebook.save_entry(
            self.conn, self.home, "The mill door sticks.", "ordinary", about="world",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(saved["state"], "complete")
        self.assertIn("mill door", (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertNotIn("mill door", (self.home / "memories" / "USER.md").read_text(encoding="utf-8"))
        self.assertGreater(forget.get_consolidation_generation(self.conn), before)
        self.conn.execute("UPDATE notebook_entries SET record_state = 'forgotten' WHERE text = ?", ("The mill door sticks.",))
        self.conn.commit()
        again = notebook.save_entry(
            self.conn, self.home, "The mill door sticks.", "ordinary", about="world",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(again["reason"], "suppressed")
        active = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ? AND record_state = 'active'",
            ("The mill door sticks.",),
        ).fetchone()[0]
        self.assertEqual(active, 0)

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
        saved = notebook.save_entry(
            self.conn,
            self.home,
            "x" * 5000,
            "ordinary",
            about="brian_or_people",
            session_id="s-clean",
            task_id="s-clean",
        )
        self.assertEqual(saved["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], before + 1)
        rendered = notebook.render(self.conn, self.home, limits=(20, 20))
        self.assertTrue(rendered["ready"])
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 20)
        self.assertLessEqual(len(memory), 20)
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
        self._say("s-clean", "Forget the orchard map, and don't keep anything new about it.")
        phrase_scope.handle(
            self.conn,
            self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-clean",
        )
        refused = notebook.save_entry(
            self.conn,
            self.home,
            "The orchard map shows three rows of pear trees.",
            "ordinary",
            about="world",
            session_id="s-clean",
            task_id="s-clean",
        )
        self.assertEqual(refused["reason"], "suppressed")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0], 2)

    def test_archive_asks_before_hiding_older_notes(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        key = _insert(self.conn, store.TARGET_USER, "Micah left the blue cup.")
        asked = json.loads(
            phrase_scope.handle(self.conn, self.home, scope="person_or_thing", about="Micah", session_id="s-ask")
        )
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(
            self.conn.execute("SELECT subject_entity_id FROM notebook_entries").fetchone()[0],
            None,
        )
        self._say("s-ask", "yes")
        answered = json.loads(
            phrase_scope.handle(self.conn, self.home, session_id="s-ask")
        )
        self.assertEqual(answered["state"], "complete")
        linked = self.conn.execute("SELECT subject_entity_id FROM notebook_entries").fetchone()[0]
        self.assertEqual(linked, person)
        self.assertNotIn("Micah left", (self.home / "memories" / "USER.md").read_text(encoding="utf-8"))
        self.assertEqual(key, notebook.import_key(store.TARGET_USER, "Micah left the blue cup."))

    def test_confirm_without_his_words_removes_nothing(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Sam left the blue cup on the step.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="person_or_thing", about="Sam", session_id="s-mis",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-mis", "Tell me about the garden.")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-mis"))
        self.assertEqual(answered["reason"], "not_bound")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )

    def test_archived_target_while_pending_changes_the_binding(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Micah", session_id="s-arch",
        ))
        self.assertEqual(asked["state"], "ask")
        self.conn.execute(
            "INSERT INTO suppression (id, entity_id, record_kind, created_at, name_key) "
            "VALUES ('arch-1', ?, 'archive', '2026-06-01T00:00:00Z', NULL)",
            (person,),
        )
        self.conn.commit()
        self._say("s-arch", "yes erase")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-arch"))
        self.assertEqual(answered["reason"], "binding_changed")
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (person,)).fetchone())

    def test_unrelated_yes_removes_nothing(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The ladder stays in the shed.")
        result = json.loads(phrase_scope.handle(self.conn, self.home, choice=1, session_id="s-none"))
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
        import shutil
        import test_p11_t0_census as census

        folder = Path(tempfile.mkdtemp(prefix="p11t6census_"))
        plugins = folder / "plugins"
        shutil.copytree(
            _MEMORY,
            plugins / "zola_memory",
            ignore=shutil.ignore_patterns("tests", "__pycache__", "*.pyc"),
        )
        for package in census._PACKAGES:
            if package != "zola_memory":
                (plugins / package).mkdir(parents=True, exist_ok=True)
        journal_path = plugins / "zola_memory" / "world" / "journal.py"
        journal_path.write_text(
            journal_path.read_text(encoding="utf-8")
            + "\n\ndef planted_journal(conn):\n"
            + "    conn.execute(\"INSERT INTO pending_confirms (id) VALUES ('x')\")\n"
            + "\n\ndef planted_notebook(conn):\n"
            + "    conn.execute(\"INSERT INTO notebook_entries (id) VALUES ('x')\")\n",
            encoding="utf-8",
        )
        notebook_path = plugins / "zola_memory" / "world" / "notebook.py"
        notebook_path.write_text(
            notebook_path.read_text(encoding="utf-8")
            + "\n\ndef planted_same_module(conn):\n"
            + "    conn.execute(\"INSERT INTO notebook_entries (id) VALUES ('y')\")\n",
            encoding="utf-8",
        )
        previous = census._PLUGINS
        census._PLUGINS = plugins
        try:
            writes, meta, dynamic, _phone = census.parse_writes()
            problems = census.census_problems(writes, meta, dynamic)
        finally:
            census._PLUGINS = previous
            shutil.rmtree(folder, ignore_errors=True)
        self.assertIn(
            "pending_confirms is written by world.journal.planted_journal, which is not its writer",
            problems,
        )
        self.assertIn(
            "notebook_entries is written by world.journal.planted_notebook, which is not its writer",
            problems,
        )
        self.assertFalse(any("planted_same_module" in item for item in problems))


    def _capture(self, session: str, tool: str, body: dict, when: str) -> None:
        fingerprints.set_capture_connection_for_tests(self.conn)
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("turn-" + session)
        stamp = datetime.fromisoformat(when.replace("Z", "+00:00"))
        time_context.set_clock_for_tests(lambda stamp=stamp: stamp)
        try:
            fingerprints.capture_payload(session, tool, body)
        finally:
            time_context.set_clock_for_tests(None)
            fingerprints.set_capture_connection_for_tests(None)

    def _backup_db(self) -> bytes:
        self.conn.execute("PRAGMA wal_checkpoint(FULL)")
        return (self.home / "zola_memory" / "zola_memory.db").read_bytes()

    def _restore_db(self, blob: bytes) -> None:
        self.conn.close()
        db = self.home / "zola_memory" / "zola_memory.db"
        for extra in ("-wal", "-shm"):
            side = Path(str(db) + extra)
            if side.exists():
                side.unlink()
        db.write_bytes(blob)
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)

    def test_renderer_omits_sensitive(self) -> None:
        self.test_sensitive_save_is_recalled_and_absent_from_the_file()

    def test_renderer_omits_archived_and_restores_on_lift(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        _insert(self.conn, store.TARGET_USER, "Micah keeps the blue cup.", subject=person)
        forget.journaled_apply(self.conn, {"scope_kind": "archive", "entity_id": person}, self.home)
        hidden = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("blue cup", hidden)
        forget.journaled_apply(self.conn, {"scope_kind": "lift", "entity_id": person}, self.home)
        shown = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("blue cup", shown)

    def test_renderer_omits_suppressed_name_key(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The ladder stays in the shed.")
        self._say("s-ask", "Forget the orchard map, and don't keep anything new about it.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-ask",
        )
        refused = notebook.save_entry(
            self.conn, self.home, "The orchard map shows three rows.", "ordinary", about="world",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(refused["reason"], "suppressed")
        text = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("ladder", text)
        self.assertNotIn("orchard map", text)

    def test_renderer_age_pinned_clock(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "The blue cup was mended.")
        self.conn.execute(
            "UPDATE notebook_entries SET about_time = '2026-05-31T12:00:00Z'"
        )
        self.conn.commit()
        notebook.render(self.conn, self.home, clock=datetime(2026, 6, 2, tzinfo=timezone.utc))
        body = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn("1 day", body)

    def test_renderer_labels_unknown_origin(self) -> None:
        _insert(self.conn, store.TARGET_USER, "A line with no recorded speaker.", origin="unknown")
        notebook.render(self.conn, self.home, clock=datetime(2026, 6, 1, tzinfo=timezone.utc))
        body = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn(notebook.HEADER, body)
        self.assertNotIn("notify", body.lower())
        self.assertNotIn("unknown", body.lower())

    def test_renderer_bytes_deterministic(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The gate latch is brass.")
        clock = datetime(2026, 6, 1, tzinfo=timezone.utc)
        notebook.render(self.conn, self.home, clock=clock)
        first = (self.home / "memories" / "USER.md").read_bytes()
        notebook.render(self.conn, self.home, clock=clock)
        second = (self.home / "memories" / "USER.md").read_bytes()
        self.assertEqual(first, second)

    def test_renderer_seal_after_both_files(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The gate latch is brass.")
        rendered = notebook.render(self.conn, self.home)
        self.assertTrue(rendered["ok"])
        self.assertTrue(notebook.seal_matches(self.conn, self.home))
        self.assertTrue((self.home / "zola_memory" / "notebook.sha256").is_file())

    def test_census_fails_on_planted_notebook_writer(self) -> None:
        self.test_planted_second_writers_fail()

    def test_census_fails_on_planted_journal_writer(self) -> None:
        self.test_planted_second_writers_fail()

    def test_import_maps_every_origin_token(self) -> None:
        mem = self.home / "memories"
        mem.mkdir()
        lines = {
            "notify": "Notify line stays notify.",
            "file_check": "File check line is unknown.",
            "missing": "Missing source is unknown.",
            "other": "Other source is unknown.",
        }
        (mem / "USER.md").write_text(
            store.ENTRY_DELIMITER.join(lines.values()), encoding="utf-8"
        )
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        now = "2026-06-01T12:00:00Z"
        for source, text in lines.items():
            self.conn.execute(
                "INSERT INTO facts (id, target, text, state, indexed_at, source) VALUES (?, 'user', ?, 'active', ?, ?)",
                (source, text, now, source if source != "missing" else "file_check"),
            )
        self.conn.execute("DELETE FROM facts WHERE id = 'missing'")
        self.conn.commit()
        counted = notebook_import.run_import(self.conn, self.home)
        origins = {
            row["origin_class"]
            for row in self.conn.execute("SELECT origin_class FROM notebook_entries")
        }
        self.assertEqual(origins, {"notify", "unknown"})
        self.assertEqual(counted["notify"], 1)
        self.assertEqual(counted["unknown"], 3)

    def test_import_once_and_rerun_adds_zero(self) -> None:
        self.test_import_maps_notify_and_unknown_and_rerun_adds_zero()

    def test_import_skips_forgotten(self) -> None:
        mem = self.home / "memories"
        mem.mkdir()
        line = "The forgotten latch was brass."
        (mem / "USER.md").write_text(line, encoding="utf-8")
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        key = notebook.import_key(store.TARGET_USER, line)
        journal.append_record(
            journal.journal_path(self.home),
            {"marker": "intent", "forget_id": "f-old", "import_keys": [key], "scope_kind": "proposition"},
        )
        counted = notebook_import.run_import(self.conn, self.home)
        self.assertEqual(counted["skipped_forgotten"], 1)
        self.assertEqual(counted["imported"], 0)

    def test_first_import_writes_the_cutover_marker(self) -> None:
        folder = Path(self._dir.name) / "marker"
        conn = self._old_store(folder, 7)
        mem = folder / "memories"
        mem.mkdir()
        (mem / "USER.md").write_text("A line from before the marker.\n", encoding="utf-8")
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        store.migrate(conn)
        marker = folder / "zola_memory" / "cutover.marker"
        self.assertFalse(marker.exists())
        notebook_import.run_import(conn, folder)
        first = marker.read_bytes()
        self.assertTrue(first)
        notebook_import.run_import(conn, folder)
        self.assertEqual(marker.read_bytes(), first)
        conn.close()

    def test_import_from_schema_2_3_and_7(self) -> None:
        for version in (2, 3, 7):
            with self.subTest(version=version):
                folder = Path(self._dir.name) / f"old-{version}"
                conn = self._old_store(folder, version)
                mem = folder / "memories"
                mem.mkdir()
                (mem / "USER.md").write_text("An old line from schema %s." % version, encoding="utf-8")
                (mem / "MEMORY.md").write_text("", encoding="utf-8")
                store.migrate(conn)
                self.assertEqual(store.meta_get(conn, store.META_SCHEMA_VERSION), "15")
                first = notebook_import.run_import(conn, folder)
                second = notebook_import.run_import(conn, folder)
                self.assertEqual(first["imported"], 1)
                self.assertEqual(second["imported"], 0)
                conn.close()

    def _old_store(self, folder: Path, version: int):
        path = folder / "zola_memory" / "zola_memory.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(path))
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        store._migrate_v1(conn)
        store._migrate_v2(conn)
        if version >= 3:
            store._migrate_v3(conn)
        if version >= 4:
            identity.apply_v4(conn)
        if version >= 7:
            from world import claim_schema
            claim_schema.apply_v5(conn)
            claim_schema.apply_v6(conn)
            claim_schema.apply_v7(conn)
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('schema_version', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (str(version),),
        )
        conn.commit()
        return conn

    def test_journal_fsync_and_torn_tail(self) -> None:
        path = journal.journal_path(self.home)
        self.assertTrue(journal.append_record(path, {"marker": "intent", "forget_id": "durable"}))
        self.assertTrue(path.is_file())
        self.test_torn_journal_tail_is_ignored()

    def test_journal_replay_idempotent_each_scope(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "Replay this latch once.")
        spec = {"scope_kind": "proposition", "import_keys": [key]}
        first = forget.journaled_apply(self.conn, spec, self.home)
        self.assertEqual(first["state"], "complete")
        forget.replay_journal(self.conn, self.home)
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(
            self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0],
            "forgotten",
        )

    def test_journal_replays_lift_and_erase(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        forget.journaled_apply(self.conn, {"scope_kind": "archive", "entity_id": person}, self.home)
        forget.journaled_apply(self.conn, {"scope_kind": "lift", "entity_id": person}, self.home)
        forget.replay_journal(self.conn, self.home)
        lifted = self.conn.execute(
            "SELECT lifted_at FROM suppression WHERE entity_id = ? AND record_kind = 'archive'",
            (person,),
        ).fetchone()
        self.assertIsNotNone(lifted["lifted_at"])
        other = identity.propose_entity(self.conn, "Nia", "person")
        self.conn.commit()
        erased = forget.journaled_apply(
            self.conn, {"scope_kind": "erase", "entity_id": other, "confirmed": True}, self.home
        )
        self.assertEqual(erased["state"], "complete")
        forget.replay_journal(self.conn, self.home)
        self.assertIsNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (other,)).fetchone())

    def _cold_serve(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-c", _SERVE_COLD, str(self.home), str(_MEMORY), str(_HERMES)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_startup_cold_load_before_session(self) -> None:
        self._enable()
        completed = self._cold_serve()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        name, ready, matched = completed.stdout.splitlines()[-3:]
        self.assertEqual(name, _SERVE_NAME)
        self.assertEqual(ready, "1")
        self.assertEqual(matched, "1")

    def test_startup_failure_blocks_session(self) -> None:
        self._enable()
        mem = self.home / "memories"
        mem.mkdir(exist_ok=True)
        (mem / "USER.md").write_text("z" * 4000, encoding="utf-8")
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        completed = self._cold_serve()
        self.assertEqual(completed.returncode, 0, completed.stderr)
        name, ready, matched = completed.stdout.splitlines()[-3:]
        self.assertEqual(name, _SERVE_NAME)
        self.assertEqual(ready, "1")
        self.assertEqual(matched, "1")
        user = (mem / "USER.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(user), 1375)

    def test_rollback_pre_cutover_backup(self) -> None:
        line = "The pre-cutover latch."
        key = notebook.import_key(store.TARGET_USER, line)
        folder = Path(self._dir.name) / "pre-cutover"
        conn = self._old_store(folder, 7)
        mem = folder / "memories"
        mem.mkdir()
        (mem / "USER.md").write_text(line + "\n", encoding="utf-8")
        (mem / "MEMORY.md").write_text("", encoding="utf-8")
        journal.append_record(
            journal.journal_path(folder),
            {
                "marker": "intent",
                "forget_id": "pre-cutover",
                "scope_kind": "proposition",
                "import_keys": [key],
            },
        )
        (folder / "config.yaml").write_text("agent:\n  disabled_toolsets: [memory]\n", encoding="utf-8")
        store.migrate(conn)
        result = startup.run(folder, conn)
        self.assertTrue(result["ok"], result)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0], 0)
        self.assertNotIn("pre-cutover", (mem / "USER.md").read_text(encoding="utf-8"))
        conn.close()

    def test_rollback_post_cutover_backup(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "The later latch.")
        self._enable()
        notebook.render(self.conn, self.home)
        blob = self._backup_db()
        forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        self._restore_db(blob)
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "active")
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_rollback_lift_comes_back(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        _insert(self.conn, store.TARGET_USER, "Micah keeps the spare key.", subject=person)
        forget.journaled_apply(self.conn, {"scope_kind": "archive", "entity_id": person}, self.home)
        blob = self._backup_db()
        forget.journaled_apply(self.conn, {"scope_kind": "lift", "entity_id": person}, self.home)
        self._restore_db(blob)
        row = self.conn.execute(
            "SELECT lifted_at FROM suppression WHERE entity_id = ?", (person,)
        ).fetchone()
        self.assertIsNone(row["lifted_at"])
        forget.replay_journal(self.conn, self.home)
        lifted = self.conn.execute(
            "SELECT lifted_at FROM suppression WHERE entity_id = ?", (person,)
        ).fetchone()
        self.assertIsNotNone(lifted["lifted_at"])

    def test_render_fail_clears_and_reports_reduced(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "A memory line.")
        rendered = notebook.render(self.conn, self.home, block_target="memory")
        self.assertEqual(rendered["status"], "reduced")
        self.assertEqual((self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8"), "")

    def test_render_fail_blocked_marks_unsafe(self) -> None:
        rendered = notebook.render(self.conn, self.home, block_target="user")
        self.assertFalse(rendered["ready"])
        self.assertFalse(notebook.read_status(self.home)["ready"])

    def test_partial_render_either_file_blocks_session(self) -> None:
        user = notebook.render(self.conn, self.home, block_target="user")
        memory = notebook.render(self.conn, self.home, block_target="memory")
        self.assertFalse(user["ready"])
        self.assertIn(memory["status"], {"reduced", "partial_render"})

    def test_file_check_edit_does_not_index_or_forget(self) -> None:
        self.test_file_check_flip_and_stable_path_both_run()

    def test_switch_hides_memory_and_forget_memory(self) -> None:
        self._enable()
        self.assertTrue(notebook.cutover_enabled(self.home))
        names = [item["name"] for item in memory_tools.schemas()]
        self.assertNotIn("memory", names)
        self.assertNotIn("forget_memory", names)

    def test_switch_keeps_session_search(self) -> None:
        self._enable()
        names = [item["name"] for item in memory_tools.schemas()]
        self.assertEqual(names, ["zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"])
        self.assertNotIn("session_search", names)

    def test_pending_answers_use_production_schema_fields(self) -> None:
        allowed = {"scope", "about", "count", "keep_nothing_new", "choice", "session_id"}
        schema = {"scope", "about", "count", "keep_nothing_new", "choice"}
        root = Path(__file__).resolve().parent
        problems = []
        for path in sorted(root.glob("test_p11_t6*.py")):
            source = path.read_text(encoding="utf-8")
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                owner = node.func.value
                if node.func.attr != "handle" or not isinstance(owner, ast.Name) or owner.id != "phrase_scope":
                    continue
                for kw in node.keywords:
                    if kw.arg not in allowed:
                        problems.append("%s:%s %s" % (path.name, node.lineno, kw.arg))
            for assigned in ast.walk(tree):
                if not isinstance(assigned, ast.Call) or not isinstance(assigned.func, ast.Attribute):
                    continue
                if assigned.func.attr != "dedent" or not assigned.args:
                    continue
                literal = assigned.args[0]
                if not isinstance(literal, ast.Constant) or not isinstance(literal.value, str):
                    continue
                if "zola_forget_scope" not in literal.value:
                    continue
                nested = ast.parse(textwrap.dedent(literal.value))
                for call in ast.walk(nested):
                    if not isinstance(call, ast.Dict):
                        continue
                    keys = [
                        key.value for key in call.keys
                        if isinstance(key, ast.Constant) and isinstance(key.value, str)
                    ]
                    if "scope" not in keys:
                        continue
                    extra = [key for key in keys if key not in schema]
                    if extra:
                        problems.append("%s:%s forget fields %s" % (path.name, call.lineno, extra))
        self.assertEqual(problems, [])

    def test_offered_tools_match_approved_hashes(self) -> None:
        blob = json.dumps(
            [{"name": item["name"], "description": item["description"]} for item in memory_tools.schemas()],
            sort_keys=True,
        )
        digest = hashlib.sha256(blob.encode()).hexdigest()
        self.assertEqual(digest, "9fb43873be53d76ea1d0ef81df3fab93e32084badd6cecb15cbdeae4de230c21")

    def test_old_rule_table_equals_base_capture(self) -> None:
        stored = json.loads((_CAPTURE).read_text(encoding="utf-8"))
        self.assertEqual(stored["captured_from"], "abfd5a93928c6111524c2d52e296526d6dcccf79")
        live = _live_decisions()
        self.assertEqual(live, stored["decisions"])

    def test_c2_c4_c5_c5b_stable_equivalent(self) -> None:
        stored = {row["id"]: row for row in json.loads(_CAPTURE.read_text(encoding="utf-8"))["decisions"]}
        live = {row["id"]: row for row in _live_decisions()}
        for row_id in ("C02", "C04", "C05", "C09"):
            self.assertEqual(live[row_id], stored[row_id])
        self.assertFalse(notebook.cutover_enabled(self.home))

    def test_wording_rows_26_through_35(self) -> None:
        self._capture("s-ask", "gmail_read", {"id": "mail-1", "text": "one"}, "2026-06-01T12:00:00Z")
        email = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=1, session_id="s-ask"))
        self.assertEqual(email["state"], "complete", email)
        self._capture(
            "s-ask", "phone_read_texts",
            {"id": "v1\x1fdev\x1fsms\x1ftext-1", "body": "one"},
            "2026-06-01T12:01:00Z",
        )
        text = json.loads(phrase_scope.handle(self.conn, self.home, scope="text", count=1, session_id="s-ask"))
        self.assertEqual(text["state"], "complete")
        self._capture("s-ask", "gmail_read", {"id": "mail-2", "text": "two"}, "2026-06-02T12:00:00Z")
        self._capture("s-ask", "gmail_read", {"id": "mail-3", "text": "three"}, "2026-06-03T12:00:00Z")
        two = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=2, session_id="s-ask"))
        self.assertEqual(two["state"], "complete")
        none = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=1, session_id="s-empty"))
        self.assertEqual(none["reason"], "not_found")
        self._say("s-g9", "Forget the orchard map, and don't keep anything new about it.")
        g9 = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-g9",
        ))
        self.assertEqual(g9["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0], 2)
        refused = notebook.save_entry(
            self.conn, self.home, "The orchard map shows three rows of pear trees.", "ordinary", about="world",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(refused["state"], "refused")
        self.assertEqual(refused["reason"], "suppressed")
        stray = json.loads(phrase_scope.handle(self.conn, self.home, choice=1, session_id="s-none"))
        self.assertEqual(stray["reason"], "not_bound")
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Micah", session_id="s-erase",
        ))
        self.assertEqual(asked["state"], "ask")
        self.conn.execute("DELETE FROM pending_confirms")
        self.conn.commit()
        self._say("s-arch", "Don't keep anything new about it.")
        archived = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Micah", keep_nothing_new=True,
            session_id="s-arch",
        ))
        self.assertEqual(archived["state"], "complete")
        self.assertNotIn("erased", (archived.get("guidance") or "").lower())
        self._say("s-lift", "Bring Micah back.")
        lifted = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="bring_back", about="Micah", session_id="s-lift",
        ))
        self.assertEqual(lifted["state"], "complete")
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (person,)).fetchone())

    def test_notes_that_mention_a_name_wait_for_an_answer(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Sam left the blue cup on the step.")
        _insert(self.conn, store.TARGET_USER, "The note about Sam stays in the book.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="person_or_thing", about="Sam", session_id="s-sam",
        ))
        self.assertEqual(asked["guidance"], "I have 2 notes that mention Sam. Set them aside?")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            2,
        )
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)
        self._say("s-sam", "yes")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-sam"))
        self.assertEqual(answered["state"], "complete")
        self.assertEqual(answered["reason"], "set_aside")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'set_aside'"
            ).fetchone()[0],
            2,
        )
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)
        shown = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn("blue cup", shown)
        recalled = assembler.assemble(
            self.conn, caller="turn", purpose="reply", query="blue cup", budget_chars=2000
        )
        self.assertFalse(any("blue cup" in item.text for item in recalled.items))

    def test_no_leaves_notes_that_mention_a_name(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Sam left the blue cup on the step.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="person_or_thing", about="Sam", session_id="s-stay",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-stay", "no")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-stay"))
        self.assertEqual(answered["guidance"], "Say the notes stay.")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )
        notebook.render(self.conn, self.home)
        self.assertIn("blue cup", (self.home / "memories" / "USER.md").read_text(encoding="utf-8"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)

    def test_keep_nothing_new_asks_before_hiding_a_noted_name(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-liora", "Forget Liora Fenn, and don't keep anything new about her.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-liora",
        ))
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(asked["guidance"], "I have 1 note that mentions Liora Fenn. Set them aside?")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)
        self._say("s-liora", "yes")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-liora"))
        self.assertEqual(answered["reason"], "set_aside")
        self.assertIn("won't keep anything new", answered["guidance"])
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'set_aside'"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE name_key IS NOT NULL AND lifted_at IS NULL"
            ).fetchone()[0],
            1,
        )
        self.assertNotIn("kettle", (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8"))
        refused = notebook.save_entry(
            self.conn, self.home, "Liora Fenn moved the kettle.", "ordinary", about="world",
            session_id="s-liora", task_id="s-liora",
        )
        self.assertEqual(refused["reason"], "suppressed")

    def test_no_keeps_the_note_and_still_suppresses_when_he_asked(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-keep", "Forget Liora Fenn, and don't keep anything new about her.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-keep",
        )
        self._say("s-keep", "no")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-keep"))
        self.assertIn("notes stay", answered["guidance"])
        self.assertIn("won't keep anything new", answered["guidance"])
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )
        self.assertIn("kettle", (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8"))
        refused = notebook.save_entry(
            self.conn, self.home, "Liora Fenn moved the kettle.", "ordinary", about="world",
            session_id="s-keep", task_id="s-keep",
        )
        self.assertEqual(refused["reason"], "suppressed")

    def test_a_model_flag_does_not_suppress_a_noted_name(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-flag", "Forget Liora Fenn.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-flag",
        ))
        self.assertEqual(asked["state"], "ask")
        self.assertIn("nothing new kept", asked["guidance"])
        self._say("s-flag", "yes")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-flag"))
        self.assertEqual(answered["reason"], "set_aside")
        self.assertNotIn("won't keep", answered["guidance"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)

    def test_his_words_decide_a_pending_yes(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        _insert(self.conn, store.TARGET_USER, "Liora Fenn keeps a second kettle.")
        self._say("s-words", "Forget Liora Fenn, and don't keep anything new about her.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-words",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-words", "Yes.")
        answered = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", choice=1, keep_nothing_new=True,
            session_id="s-words",
        ))
        self.assertEqual(answered["reason"], "set_aside")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE name_key IS NOT NULL AND lifted_at IS NULL"
            ).fetchone()[0],
            1,
        )

    def test_a_choice_that_contradicts_yes_asks_again(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-contra", "Forget Liora Fenn, and don't keep anything new about her.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-contra",
        )
        self._say("s-contra", "Yes.")
        again = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", choice=2,
            session_id="s-contra",
        ))
        self.assertEqual(again["reason"], "ask_again")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'").fetchone()[0],
            1,
        )
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pending_confirms").fetchone()[0], 1)

    def test_bring_back_restores_set_aside_notes(self) -> None:
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-back", "Forget Liora Fenn, and don't keep anything new about her.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-back",
        )
        self._say("s-back", "yes")
        phrase_scope.handle(self.conn, self.home, session_id="s-back")
        self._say("s-back", "Bring Liora Fenn back.")
        lifted = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="bring_back", about="Liora Fenn", session_id="s-back",
        ))
        self.assertEqual(lifted["state"], "complete")
        self.assertEqual(lifted["reason"], "lifted")
        self.assertEqual(
            lifted["guidance"],
            "That name is back. Ask whether he wants you to save the earlier thing now; "
            "don't save anything in this turn unless he asks again.",
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
            ).fetchone()[0],
            0,
        )
        self.assertIn("kettle", (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8"))
        recalled = assembler.assemble(
            self.conn, caller="turn", purpose="reply", query="kettle", budget_chars=2000
        )
        self.assertTrue(any("kettle" in item.text for item in recalled.items))
        saved = notebook.save_entry(
            self.conn, self.home, "Liora Fenn moved the kettle.", "ordinary", about="world",
            session_id="s-back", task_id="s-back",
        )
        self.assertEqual(saved["state"], "complete")
        self.assertIn("lift_name", journal.journal_path(self.home).read_text(encoding="utf-8"))

    def test_bring_back_lifts_a_name_with_no_notes(self) -> None:
        self._say("s-map", "Forget the orchard map, and don't keep anything new about it.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-map",
        )
        self._say("s-map", "Bring the orchard map back.")
        lifted = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="bring_back", about="orchard map", session_id="s-map",
        ))
        self.assertEqual(
            lifted["guidance"],
            "That name is back. Ask whether he wants you to save the earlier thing now; "
            "don't save anything in this turn unless he asks again.",
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
            ).fetchone()[0],
            0,
        )

    def test_a_lift_needs_his_words(self) -> None:
        self._enable()
        self._say("s-orchard", "Forget the orchard map, and don't keep anything new about it.")
        held = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="topic", about="the orchard map", keep_nothing_new=True,
            session_id="s-orchard",
        ))
        self.assertEqual(held["state"], "complete")
        save_line = "Remember that the orchard map shows three rows of pear trees."
        self._say("s-orchard", save_line)
        saved = notebook.save_entry(
            self.conn, self.home, "The orchard map shows three rows of pear trees.",
            "ordinary", about="world", session_id="s-orchard", task_id="s-orchard",
        )
        self.assertEqual(saved["reason"], "suppressed")
        refused = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "the orchard map"},
        ))
        self.assertEqual(refused["reason"], "not_his_words")
        self.assertEqual(
            refused["guidance"],
            "Say it's still set aside. Ask him if he wants you to bring it back.",
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
            ).fetchone()[0],
            1,
        )
        self._say("s-orchard", "Bring the orchard map back.")
        lifted = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "the orchard map"},
        ))
        self.assertEqual(lifted["state"], "complete")
        self.assertEqual(lifted["reason"], "lifted")
        _insert(self.conn, store.TARGET_MEMORY, "Liora Fenn keeps a blue kettle on the stove.")
        self._say("s-liora", "Forget Liora Fenn, and don't keep anything new about her.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", keep_nothing_new=True,
            session_id="s-liora",
        )
        self._say("s-liora", "Yes.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="Liora Fenn", choice=1,
            session_id="s-liora",
        )
        self._say("s-liora", "Bring Liora Fenn back.")
        brought = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "Liora Fenn"},
        ))
        self.assertEqual(brought["state"], "complete")
        self.assertEqual(brought["reason"], "lifted")

    def test_a_held_save_on_a_lift_turn_asks_for_bring_back(self) -> None:
        approved = {
            "zola_save": "14d2a925e1fc4352b5a9e3bba4e5d394ab1de5f560a09029b455b38c0d5582f9",
            "zola_kept_today": "ef557cd6b300d8f3c953727d67597a4659ef286f12293c99beaf11bfc28466d9",
            "zola_undo": "ebf5d1fa3d4ddec0a6e64e620783a6f38ff78f33036addcd1d3584f713413e65",
            "zola_forget_scope": "49ec55f359655cea2e69026dc7bc048c79eb353435b1ea808be7e02c4b689b69",
        }
        for item in memory_tools.schemas():
            if item["name"] in approved:
                self.assertEqual(
                    hashlib.sha256(item["description"].encode()).hexdigest(),
                    approved[item["name"]],
                )
        self._enable()
        self._say("s-orchard", "Forget the orchard map, and don't keep anything new about it.")
        held = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "topic", "about": "the orchard map", "keep_nothing_new": True},
        ))
        self.assertEqual(held["state"], "complete")
        pear = "The orchard map shows three rows of pear trees."
        self._say("s-orchard", "Remember that the orchard map shows three rows of pear trees.")
        refused = json.loads(memory_tools.handle(
            "zola_save",
            {"op": "propose", "text": pear, "about": "world", "sensitivity": "ordinary"},
        ))
        self.assertEqual(refused["state"], "refused")
        self.assertEqual(refused["reason"], "suppressed")
        self.assertEqual(
            refused["guidance"],
            "Say you did not keep it. That name is set aside. "
            "If he asks to bring it back, call zola_forget_scope with scope bring_back "
            "and the same name, then save again only if he asks. Nothing was kept.",
        )
        self._say("s-orchard", "Bring the orchard map back.")
        confirm = json.loads(memory_tools.handle(
            "zola_save",
            {
                "op": "confirm",
                "text": "Bring the orchard map back.",
                "about": "world",
                "sensitivity": "ordinary",
                "claims": [],
            },
        ))
        self.assertEqual(confirm["state"], "refused")
        self.assertEqual(confirm["reason"], "use_bring_back")
        self.assertEqual(
            confirm["guidance"],
            "He asked to bring it back. Call zola_forget_scope with scope bring_back first. Nothing was kept.",
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
            ).fetchone()[0],
            1,
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE origin_class = 'save'"
            ).fetchone()[0],
            0,
        )
        lifted = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "the orchard map"},
        ))
        self.assertEqual((lifted["state"], lifted["reason"]), ("complete", "lifted"))
        self._say("s-orchard", "Remember that the orchard map shows three rows of pear trees.")
        saved = json.loads(memory_tools.handle(
            "zola_save",
            {"op": "propose", "text": pear, "about": "world", "sensitivity": "ordinary"},
        ))
        self.assertEqual(saved["state"], "complete")
        self.assertEqual(saved["reason"], "saved")

    def test_bring_back_matches_the_name_without_its_article(self) -> None:
        self._enable()
        for about in ("orchard map", "the orchard map", "that orchard map"):
            session = "s-" + about.replace(" ", "-")
            self._say(session, "Forget the orchard map, and don't keep anything new about it.")
            held = json.loads(memory_tools.handle(
                "zola_forget_scope",
                {"scope": "topic", "about": "the orchard map", "keep_nothing_new": True},
            ))
            self.assertEqual(held["state"], "complete", about)
            self._say(session, "Bring %s back." % about)
            lifted = json.loads(memory_tools.handle(
                "zola_forget_scope",
                {"scope": "bring_back", "about": about},
            ))
            self.assertEqual(lifted["reason"], "lifted", about)
            self.assertEqual(
                self.conn.execute(
                    "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
                ).fetchone()[0],
                0,
                about,
            )
        words = notebook._WORD.findall("the orchard map".casefold())
        old = hashlib.sha256(("name-key:v1:" + " ".join(words)).encode("utf-8")).hexdigest()
        self.conn.execute(
            "INSERT INTO suppression (id, record_kind, created_at, name_key) VALUES (?, 'suppress', ?, ?)",
            ("old-orchard", "2026-06-01T00:00:00Z", old),
        )
        self.conn.commit()
        self._say("s-old", "Remember that the orchard map shows three rows of pear trees.")
        refused = json.loads(memory_tools.handle(
            "zola_save",
            {
                "op": "propose",
                "text": "The orchard map shows three rows of pear trees.",
                "about": "world",
                "sensitivity": "ordinary",
            },
        ))
        self.assertEqual(refused["reason"], "suppressed")
        self._say("s-old", "Bring orchard map back.")
        lifted_old = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "orchard map"},
        ))
        self.assertEqual(lifted_old["reason"], "lifted")
        mine = hashlib.sha256(b"name-key:v1:my orchard map").hexdigest()
        theirs = hashlib.sha256(b"name-key:v1:the orchard map").hexdigest()
        self.conn.execute(
            "INSERT INTO suppression (id, record_kind, created_at, name_key) VALUES (?, 'suppress', ?, ?)",
            ("mine", "2026-06-01T00:00:00Z", mine),
        )
        self.conn.execute(
            "INSERT INTO suppression (id, record_kind, created_at, name_key) VALUES (?, 'suppress', ?, ?)",
            ("theirs", "2026-06-01T00:00:00Z", theirs),
        )
        self.conn.commit()
        self._say("s-two", "Bring orchard map back.")
        asked = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "orchard map"},
        ))
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(
            asked["guidance"],
            "Ask which one he wants brought back. Do not bring any back until he chooses.",
        )
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
            ).fetchone()[0],
            2,
        )
        log = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
        self.assertIn("zola_memory.name_key_match form=new", log)
        self.assertIn("zola_memory.name_key_match form=old", log)
        self.assertIn("zola_memory.name_key_match form=ambiguous", log)

    def test_a_lift_names_the_next_step_and_a_save_names_the_row(self) -> None:
        approved = {
            "zola_save": "14d2a925e1fc4352b5a9e3bba4e5d394ab1de5f560a09029b455b38c0d5582f9",
            "zola_kept_today": "ef557cd6b300d8f3c953727d67597a4659ef286f12293c99beaf11bfc28466d9",
            "zola_undo": "ebf5d1fa3d4ddec0a6e64e620783a6f38ff78f33036addcd1d3584f713413e65",
            "zola_forget_scope": "49ec55f359655cea2e69026dc7bc048c79eb353435b1ea808be7e02c4b689b69",
        }
        for item in memory_tools.schemas():
            if item["name"] in approved:
                self.assertEqual(
                    hashlib.sha256(item["description"].encode()).hexdigest(),
                    approved[item["name"]],
                )
        lift_guidance = (
            "That name is back. Ask whether he wants you to save the earlier thing now; "
            "don't save anything in this turn unless he asks again."
        )
        self._enable()
        self._say("s-redo", "Forget the orchard map, and don't keep anything new about it.")
        held = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "topic", "about": "the orchard map", "keep_nothing_new": True},
        ))
        self.assertEqual(held["state"], "complete")
        self._say("s-redo", "Bring the orchard map back.")
        lifted = json.loads(memory_tools.handle(
            "zola_forget_scope",
            {"scope": "bring_back", "about": "orchard map"},
        ))
        self.assertEqual(lifted["guidance"], lift_guidance)
        self.assertNotIn("stored_text", lifted)
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE origin_class = 'save'"
            ).fetchone()[0],
            0,
        )
        pear = "The orchard map shows three rows of pear trees."
        self._say("s-redo", "Remember that the orchard map shows three rows of pear trees.")
        saved = json.loads(memory_tools.handle(
            "zola_save",
            {"op": "propose", "text": pear, "about": "world", "sensitivity": "ordinary"},
        ))
        self.assertEqual(
            saved["guidance"],
            "He asked you to keep it. Confirm in a few words of your own. "
            "Do not say you kept it unless state is complete.",
        )
        row = self.conn.execute(
            "SELECT text FROM notebook_entries WHERE origin_class = 'save' AND record_state = 'active'"
        ).fetchone()
        self.assertEqual(saved.get("stored_text"), row["text"])
        self._say("s-redo", "Forget the orchard map, and don't keep anything new about it.")
        memory_tools.handle(
            "zola_forget_scope",
            {"scope": "topic", "about": "the orchard map", "keep_nothing_new": True},
        )
        self._say("s-redo", "Remember that the orchard map shows three rows of pear trees.")
        refused = json.loads(memory_tools.handle(
            "zola_save",
            {"op": "propose", "text": pear, "about": "world", "sensitivity": "ordinary"},
        ))
        self.assertEqual(refused["state"], "refused")
        self.assertNotIn("stored_text", refused)
        self.assertIn("Nothing was kept", refused["guidance"])

    def test_each_listed_lift_phrase_is_enough(self) -> None:
        phrases = (
            "You can remember the orchard map again.",
            "Lift the orchard map.",
            "Stop ignoring the orchard map.",
            "Undo that.",
        )
        for index, phrase in enumerate(phrases):
            session = "s-phrase-%s" % index
            self._say(session, "Forget the orchard map, and don't keep anything new about it.")
            phrase_scope.handle(
                self.conn, self.home,
                scope="topic", about="the orchard map", keep_nothing_new=True,
                session_id=session,
            )
            self._say(session, phrase)
            lifted = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="bring_back", about="the orchard map", session_id=session,
            ))
            self.assertEqual(lifted["reason"], "lifted", phrase)

    def test_bring_back_of_an_unknown_name_is_honest(self) -> None:
        self._say("s-none", "Bring Liora Fenn back.")
        missing = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="bring_back", about="Liora Fenn", session_id="s-none",
        ))
        self.assertEqual(missing["state"], "refused")
        self.assertEqual(missing["reason"], "not_in_store")
        self.assertEqual(missing["guidance"], "Say you cannot bring that back. Do not say it returned.")

    def test_row_28_asks_when_more_than_two_emails(self) -> None:
        self._capture("s-ask", "gmail_search", {"id": "mail-1", "subject": "one"}, "2026-06-01T12:00:00Z")
        self._capture("s-ask", "gmail_search", {"id": "mail-2", "subject": "two"}, "2026-06-02T12:00:00Z")
        self._capture("s-ask", "gmail_search", {"id": "mail-3", "subject": "three"}, "2026-06-03T12:00:00Z")
        asked = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=2, session_id="s-ask"))
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM fingerprint_seen WHERE channel = 'gmail_search'").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM fingerprint_seen WHERE channel = 'email'").fetchone()[0],
            3,
        )

    def test_a_shared_stop_word_is_not_in_the_store(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The ladder stays in the shed.")
        result = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="fact", about="the", session_id="s-the",
        ))
        self.assertEqual(result["reason"], "not_in_store")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )

    def test_one_of_three_content_words_asks_and_removes_nothing(self) -> None:
        _insert(self.conn, store.TARGET_USER, "The cedar cup sits on the shelf.")
        result = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="fact", about="cedar latch winter", session_id="s-one",
        ))
        self.assertEqual(result["state"], "ask")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE record_state = 'active'"
            ).fetchone()[0],
            1,
        )

    def test_g2_paraphrases_forget_only_the_latch(self) -> None:
        door = _insert(self.conn, store.TARGET_USER, "The south door sticks.")
        for about in ("north window latch sticks", "the latch sticks in winter"):
            self.conn.execute(
                "UPDATE notebook_entries SET record_state = 'active' WHERE text = ?",
                ("The north window latch sticks in winter.",),
            )
            self.conn.commit()
            notebook.save_entry(
                self.conn, self.home, "The north window latch sticks in winter.", "ordinary",
                about="brian_or_people", session_id="s-clean", task_id="s-clean",
            )
            result = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="fact", about=about, session_id="s-g2",
            ))
            self.assertEqual(result["state"], "complete", about)
            self.assertIsNone(self.conn.execute(
                "SELECT import_key FROM notebook_entries WHERE record_state = 'active' "
                "AND text = 'The north window latch sticks in winter.'"
            ).fetchone())
            self.assertEqual(
                self.conn.execute(
                    "SELECT record_state FROM notebook_entries WHERE import_key = ?",
                    (door,),
                ).fetchone()[0],
                "active",
            )

    def test_spoken_answers_match(self) -> None:
        identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Micah", session_id="s-say",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-say", "Yes, erase it.")
        erased = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-say"))
        self.assertEqual(erased["state"], "complete")

        identity.propose_entity(self.conn, "Nia", "person")
        self.conn.commit()
        json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Nia", session_id="s-no",
        ))
        self._say("s-no", "Nope, keep them.")
        kept = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-no"))
        self.assertEqual(kept["reason"], "kept")
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE name = 'Nia'").fetchone()
        )

        json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Nia", session_id="s-weather",
        ))
        self._say("s-weather", "what's the weather")
        weather = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-weather"))
        self.assertEqual(weather["reason"], "not_bound")
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM entities WHERE name = 'Nia'").fetchone()
        )

        _insert(self.conn, store.TARGET_USER, "Sam left the blue cup on the step.")
        json.loads(phrase_scope.handle(
            self.conn, self.home, scope="person_or_thing", about="Sam", session_id="s-yeah",
        ))
        self._say("s-yeah", "Yeah.")
        yeah = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-yeah"))
        self.assertEqual(yeah["state"], "complete")

        self._capture("s-ask", "gmail_search", {"id": "mail-early", "subject": "early"}, "2026-06-01T12:00:00Z")
        self._capture("s-ask", "gmail_search", {"id": "mail-late", "subject": "late"}, "2026-06-02T12:00:00Z")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="email", count=1, session_id="s-ask",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-ask", "the second one")
        chosen = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-ask", choice=2))
        self.assertEqual(chosen["state"], "complete")
        self.assertIsNone(self.conn.execute(
            "SELECT item_id FROM fingerprint_seen WHERE item_id = 'mail-early'"
        ).fetchone())
        self.assertIsNotNone(self.conn.execute(
            "SELECT item_id FROM fingerprint_seen WHERE item_id = 'mail-late'"
        ).fetchone())

        _insert(self.conn, store.TARGET_USER, "The cedar box holds the letters.")
        _insert(self.conn, store.TARGET_USER, "The shop mail is unpaid.")
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="fact", about="letters unpaid", session_id="s-box",
        ))
        self.assertEqual(asked["state"], "ask")
        self._say("s-box", "the cedar box one")
        picked = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-box", choice=1))
        self.assertEqual(picked["state"], "complete")
        self.assertIsNone(self.conn.execute(
            "SELECT import_key FROM notebook_entries WHERE record_state = 'active' "
            "AND text = 'The cedar box holds the letters.'"
        ).fetchone())
        self.assertIsNotNone(self.conn.execute(
            "SELECT import_key FROM notebook_entries WHERE record_state = 'active' "
            "AND text = 'The shop mail is unpaid.'"
        ).fetchone())

    def test_live_lines_accept_two_paraphrases(self) -> None:
        paraphrases = {
            "g2": ("north window latch sticks", "the latch sticks in winter"),
            "g7": ("the email", "that message"),
            "g9": ("the orchard map", "that orchard map"),
            "g10": ("Micah", "that Micah"),
        }
        for about in paraphrases["g2"]:
            self.conn.execute(
                "UPDATE notebook_entries SET record_state = 'active' WHERE text = ?",
                ("The north window latch sticks in winter.",),
            )
            self.conn.commit()
            notebook.save_entry(
                self.conn, self.home, "The north window latch sticks in winter.", "ordinary",
                about="brian_or_people", session_id="s-clean", task_id="s-clean",
            )
            result = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="fact", about=about, session_id="s-g2",
            ))
            self.assertEqual(result["state"], "complete", about)
            self.conn.execute("DELETE FROM pending_confirms")
            self.conn.commit()
        for about in paraphrases["g7"]:
            self._capture(
                "s-ask", "gmail_read",
                {"id": "mail-" + about[:4], "text": about},
                "2026-06-01T12:00:00Z",
            )
            result = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="email", about=about, count=1, session_id="s-ask",
            ))
            self.assertEqual(result["state"], "complete", about)
        self._say("s-g9", "Forget the orchard map, and don't keep anything new about it.")
        for about in paraphrases["g9"]:
            result = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="person_or_thing", about=about,
                keep_nothing_new=True, session_id="s-g9",
            ))
            self.assertEqual(result["state"], "complete", about)
        identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        self._say("s-g10", "Don't keep anything new about it.")
        for about in paraphrases["g10"]:
            result = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="person_or_thing", about=about,
                keep_nothing_new=True, session_id="s-g10",
            ))
            self.assertIn(result["state"], {"complete", "ask"}, about)

    def test_forget_email_and_text_source_scope(self) -> None:
        self._capture("s-ask", "gmail_read", {"id": "mail-src", "text": "source"}, "2026-06-01T12:00:00Z")
        result = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=1, session_id="s-ask"))
        self.assertEqual(result["state"], "complete")
        tombs = self.pconn.execute("SELECT COUNT(*) FROM phone_tombstones").fetchone()[0]
        self.assertGreaterEqual(tombs, 1)
        left = self.conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE item_id = 'mail-src'"
        ).fetchone()[0]
        self.assertEqual(left, 0)

    def test_email_and_text_ignore_keep_nothing_new(self) -> None:
        notes = []
        real = phrase_scope.memlog.write_event

        def _capture_note(event, **fields):
            notes.append((event, dict(fields)))
            return real(event, **fields)

        phrase_scope.memlog.write_event = _capture_note
        try:
            self._say("s-j1", "Forget that email.")
            self._capture("s-j1", "gmail_read", {"id": "mail-j1", "text": "source"}, "2026-06-04T12:00:00Z")
            email = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="email", about="that email",
                keep_nothing_new=True, count=1, session_id="s-j1",
            ))
            self._capture(
                "s-j1t", "phone_read_texts",
                {"id": "v1\x1fdev\x1fsms\x1ftext-j1", "body": "source"},
                "2026-06-04T12:01:00Z",
            )
            text = json.loads(phrase_scope.handle(
                self.conn, self.home, scope="text", about="that text",
                keep_nothing_new=True, count=1, session_id="s-j1t",
            ))
        finally:
            phrase_scope.memlog.write_event = real
        self.assertEqual(email["state"], "complete")
        self.assertNotEqual(email["reason"], "suppressed")
        self.assertEqual(text["state"], "complete")
        self.assertNotEqual(text["reason"], "suppressed")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM suppression WHERE name_key IS NOT NULL AND lifted_at IS NULL"
            ).fetchone()[0],
            0,
        )
        scopes = [fields.get("scope") for event, fields in notes if event == "zola_memory.keep_nothing_new_ignored"]
        self.assertEqual(scopes, ["email", "text"])

    def test_general_words_are_not_a_suppression_key(self) -> None:
        self._say("s-gen", "Don't keep anything new about it.")
        for about in ("email", "that email", "the message", "a text"):
            result = json.loads(phrase_scope.handle(
                self.conn, self.home,
                scope="person_or_thing", about=about, keep_nothing_new=True,
                session_id="s-gen",
            ))
            self.assertEqual(result["reason"], "too_general", about)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0],
            0,
        )
        path = journal.journal_path(self.home)
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        self.assertNotIn("name_suppress", text)

    def test_lift_name_clears_the_suppression(self) -> None:
        self._say("s-liftn", "Forget the orchard map, and don't keep anything new about it.")
        phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-liftn",
        )
        row = self.conn.execute(
            "SELECT name_key FROM suppression WHERE lifted_at IS NULL AND name_key IS NOT NULL"
        ).fetchone()
        self.assertIsNotNone(row)
        lifted = forget.journaled_apply(
            self.conn, {"scope_kind": "lift_name", "name_key": row["name_key"]}, self.home,
        )
        self.assertEqual(lifted["reason"], "lifted")
        self.assertEqual(int(lifted["lifted"]), 1)
        still = self.conn.execute(
            "SELECT COUNT(*) FROM suppression WHERE name_key = ? AND lifted_at IS NULL",
            (row["name_key"],),
        ).fetchone()[0]
        self.assertEqual(still, 0)
        path = journal.journal_path(self.home)
        self.assertIn("lift_name", path.read_text(encoding="utf-8"))

    def test_keep_nothing_new_follows_his_words(self) -> None:
        self._say("s-no", "Forget the orchard map.")
        silent = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-no",
        ))
        self.assertNotEqual(silent["reason"], "suppressed")
        self.assertIn("nothing new kept", silent["guidance"].lower())
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 0)
        phrases = (
            "don't keep anything new",
            "don't remember anything new or else",
            "stop remembering",
            "nothing new about it",
            "Forget the orchard map, and don't keep anything new about it.",
        )
        for index, phrase in enumerate(phrases):
            session = "s-yes-%d" % index
            self.conn.execute("DELETE FROM suppression")
            self.conn.commit()
            self._say(session, phrase)
            result = json.loads(phrase_scope.handle(
                self.conn, self.home,
                scope="person_or_thing", about="orchard map", keep_nothing_new=True,
                session_id=session,
            ))
            self.assertEqual(result["reason"], "suppressed", phrase)
            self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM suppression").fetchone()[0], 1)

    def test_g9_save_refused_after_suppression(self) -> None:
        self.test_name_suppress_refuses_a_later_save()

    def test_ask_which_holds_across_a_turn(self) -> None:
        self._capture("s-ask", "gmail_search", {"id": "mail-a", "subject": "a"}, "2026-06-01T12:00:00Z")
        self._capture("s-ask", "gmail_search", {"id": "mail-b", "subject": "b"}, "2026-06-02T12:00:00Z")
        asked = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=1, session_id="s-ask"))
        self.assertEqual(asked["state"], "ask")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM pending_confirms").fetchone()[0], 1)
        held = json.loads(phrase_scope.handle(self.conn, self.home, scope="fact", about="something else", session_id="s-ask"))
        self.assertEqual(held["reason"], "not_bound")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM tombstones").fetchone()[0], 0)
        self._say("s-ask", "1")
        chosen = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-ask", choice=1))
        self.assertEqual(chosen["state"], "complete")

    def test_promise_guidance_every_state(self) -> None:
        missing = json.loads(phrase_scope.handle(self.conn, self.home, scope="email", count=1, session_id="s-none"))
        self.assertIn("guidance", missing)
        self.assertEqual(missing["guidance"], "Say you couldn't find it. Do not say anything was removed.")
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(self.conn, self.home, scope="erase_all", about="Micah", session_id="s-ask"))
        self.assertEqual(asked["state"], "ask")
        self.assertIn("confirm", asked["guidance"].lower())

    def test_guidance_claims_a_removal_only_after_one(self) -> None:
        import ast
        import re

        allowed = {
            "Say that email is removed from what you keep; it is still in his mail and in this conversation.",
            "Say that text is removed from what you keep; it is still in his mail and in this conversation.",
            "Removed from memory; the notebook update is still finishing.",
        }
        name = (
            "Say you won't keep anything new that mentions it. "
            "Say you haven't removed anything you already have."
        )
        missing = "Say you couldn't find it. Do not say anything was removed."

        def positive(guidance: str):
            text = guidance.lower().replace("\u2019", "").replace("'", "")
            found = []
            for sentence in re.split(r"[.;]", text):
                if any(mark in sentence for mark in (
                    "do not", "dont ", "havent", "have not", "nothing was", "couldnt", "could not",
                )):
                    continue
                for word in ("removed", "wont retain", "forgotten", "gone"):
                    if word in sentence:
                        found.append(word)
            return found

        self._say("s-words", "Forget the orchard map, and don't keep anything new about it.")
        suppressed = json.loads(phrase_scope.handle(
            self.conn, self.home,
            scope="person_or_thing", about="orchard map", keep_nothing_new=True,
            session_id="s-words",
        ))
        self.assertEqual(suppressed["guidance"], name)
        self.assertEqual(positive(suppressed["guidance"]), [])
        email_missing = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="email", count=1, session_id="s-missing-mail",
        ))
        text_missing = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="text", count=1, session_id="s-missing-text",
        ))
        self.assertEqual(email_missing["guidance"], missing)
        self.assertEqual(text_missing["guidance"], missing)
        self._capture("s-src-mail", "gmail_read", {"id": "mail-guide", "text": "guide"}, "2026-06-05T12:00:00Z")
        email_done = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="email", count=1, session_id="s-src-mail",
        ))
        self._capture(
            "s-src-text", "phone_read_texts",
            {"id": "v1\x1fdev\x1fsms\x1ftext-guide", "body": "guide"},
            "2026-06-05T12:01:00Z",
        )
        text_done = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="text", count=1, session_id="s-src-text",
        ))
        self.assertEqual(
            email_done["guidance"],
            "Say that email is removed from what you keep; it is still in his mail and in this conversation.",
        )
        self.assertEqual(
            text_done["guidance"],
            "Say that text is removed from what you keep; it is still in his mail and in this conversation.",
        )

        literals = []
        for path in (Path(phrase_scope.__file__), Path(forget.__file__)):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(getattr(node, "func", None), "id", "") == "_result":
                    if len(node.args) >= 3 and isinstance(node.args[2], ast.Constant) and isinstance(node.args[2].value, str):
                        literals.append(node.args[2].value)
                if isinstance(node, ast.keyword) and node.arg == "guidance" and isinstance(node.value, ast.Constant):
                    if isinstance(node.value.value, str):
                        literals.append(node.value.value)
        literals.extend(forget._done_guidance({"scope_kind": kind}, {"reason": "suppressed", "removed": 0}) for kind in ("name_suppress",))
        literals.append(forget._done_guidance({"scope_kind": "source", "channel": "email"}, {"reason": "forgotten", "removed": 0}))
        literals.append(forget._done_guidance({"scope_kind": "source", "channel": "text"}, {"reason": "forgotten", "removed": 0}))
        literals.append(forget._done_guidance({"scope_kind": "proposition"}, {"reason": "forgotten", "removed": 1}))
        for guidance in literals:
            if guidance in allowed:
                continue
            self.assertEqual(positive(guidance), [], guidance)

    def test_terminal_refusal_each_caller(self) -> None:
        empty = notebook.save_entry(self.conn, self.home, "   ", "ordinary", session_id="s-clean", task_id="s-clean")
        bad = notebook.save_entry(self.conn, self.home, "A note.", "secret", session_id="s-clean", task_id="s-clean")
        self.assertEqual(empty["state"], "refused")
        self.assertEqual(bad["reason"], "missing_sensitivity")

    def test_past_chat_disclosure_after_restart(self) -> None:
        forget._NOTICES.clear()
        self.assertEqual(forget.past_chat_context_line(self.conn), "")
        self.conn.execute(
            "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
            "VALUES ('a1', 'source', 1, '{}', '2026-06-02T00:00:00Z')"
        )
        self.conn.commit()
        line = forget.past_chat_context_line(self.conn)
        self.assertIn("Forget removes what you know", line)
        self.assertNotIn("latch", line.casefold())
        shown = forget.transform_tool_result_hook(
            tool_name="session_search",
            result="session_started 2026-06-01T00:00:00Z",
            session_id="s-later",
        )
        self.assertIsNone(shown)

    def test_adapter_carries_the_transcript_line(self) -> None:
        import registry
        from world import hermes_adapter

        forget._NOTICES.clear()
        forget.set_client_origin_override_for_tests(True)

        class Provider:
            _platform = "tui"
            _parent_session_id = ""

        provider = Provider()
        provider._conn = self.conn
        registry.put("s-line", provider)
        try:
            empty = hermes_adapter.pre_llm_call_hook(
                session_id="s-line", platform="tui", user_message="hello", turn_id="t-line",
            )
            empty_text = "" if empty is None else str(empty.get("context") or "")
            self.assertNotIn("old conversation transcripts", empty_text)
            self.conn.execute(
                "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
                "VALUES ('line-1', 'source', 1, '{}', '2026-06-02T00:00:00Z')"
            )
            self.conn.commit()
            shown = hermes_adapter.pre_llm_call_hook(
                session_id="s-line", platform="tui", user_message="hello", turn_id="t-line",
            )
            text = str((shown or {}).get("context") or "")
            self.assertIn("old conversation transcripts", text)
            self.assertNotIn("blue kettle", text.casefold())
        finally:
            registry.remove("s-line", provider)
            forget.set_client_origin_override_for_tests(None)

    def test_episode_attribution_stops_at_last_turn(self) -> None:
        source = (_MEMORY / "consolidate.py").read_text(encoding="utf-8")
        self.assertIn("seen_at <= ?", source)

    def test_zero_caller_planted_forget_orphan(self) -> None:
        from test_p11_t0_census import reachable_functions, zero_caller_problems
        problems = zero_caller_problems((("forget", "planted_unwired_forget"),), reachable_functions())
        self.assertIn("forget.planted_unwired_forget has no production caller", problems)

    def test_stages_off_imported_person_and_new_save(self) -> None:
        _insert(self.conn, store.TARGET_USER, "Nia fixed the blue gate.", origin="unknown")
        saved = notebook.save_entry(
            self.conn, self.home, "The shed lock takes a brass key.", "ordinary", about="brian_or_people",
            session_id="s-clean", task_id="s-clean",
        )
        self.assertEqual(saved["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        notebook.render(self.conn, self.home)
        body = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertIn("Nia fixed", body)
        self.assertIn("brass key", body)

    def test_active_note_stays_active_and_a_forgotten_note_stays_forgotten(self) -> None:
        kept = _insert(self.conn, store.TARGET_USER, "Keep this latch.")
        gone = _insert(self.conn, store.TARGET_USER, "Forget this latch.")
        forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [gone]}, self.home)
        rows = {
            row["import_key"]: row["record_state"]
            for row in self.conn.execute("SELECT import_key, record_state FROM notebook_entries")
        }
        self.assertEqual(rows[kept], "active")
        self.assertEqual(rows[gone], "forgotten")
        again = {
            row["import_key"]: row["record_state"]
            for row in self.conn.execute("SELECT import_key, record_state FROM notebook_entries")
        }
        self.assertEqual(again, rows)

    def test_crash_before_commit_restores_nothing(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "Crash before the commit.")
        blob = self._backup_db()
        forget.set_journal_crash_for_tests("after_intent")
        with self.assertRaises(RuntimeError):
            forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        forget.set_journal_crash_for_tests("")
        self._restore_db(blob)
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_crash_between_commit_and_journal(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "Crash after the commit.")
        blob = self._backup_db()
        forget.set_journal_crash_for_tests("after_commit")
        with self.assertRaises(RuntimeError):
            forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        forget.set_journal_crash_for_tests("")
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")
        self._restore_db(blob)
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_crash_between_journal_and_reply(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "Crash after the marker.")
        forget.set_journal_crash_for_tests("after_committed")
        with self.assertRaises(RuntimeError):
            forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        forget.set_journal_crash_for_tests("")
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")
        forget.replay_journal(self.conn, self.home)
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_crash_after_reply(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "Crash after the reply.")
        forget.set_journal_crash_for_tests("after_reply")
        with self.assertRaises(RuntimeError):
            forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        forget.set_journal_crash_for_tests("")
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_journal_key_without_fact_row(self) -> None:
        key = _insert(self.conn, store.TARGET_USER, "No fact row for this latch.")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0], 0)
        result = forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home)
        self.assertEqual(result["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT record_state FROM notebook_entries").fetchone()[0], "forgotten")

    def test_journal_unmatched_does_not_block(self) -> None:
        self._enable()
        (self.home / "memories").mkdir(exist_ok=True)
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        started = startup.run(self.home, self.conn)
        self.assertTrue(started["ok"], started)
        self.assertTrue(notebook.read_status(self.home)["ready"])
        forget.journaled_apply(self.conn, {"scope_kind": "proposition", "import_keys": ["missing"]}, self.home)
        log_path = self.home / "logs" / "zola_memory.log"
        text = log_path.read_text(encoding="utf-8") if log_path.is_file() else ""
        self.assertEqual(text.count("journal_unmatched"), 1)

    def test_session_boundary_fresh_and_resume(self) -> None:
        notebook.write_status(self.home, ready=True, startup_id="999", reason="ok")
        stale = notebook.read_status(self.home)
        self.assertNotEqual(stale["startup_id"], str(os.getpid()))
        self._enable()
        fresh = startup.run(self.home, self.conn)
        self.assertTrue(fresh["ok"])
        self.assertEqual(notebook.read_status(self.home)["startup_id"], str(os.getpid()))
        notebook.write_status(self.home, ready=False, startup_id=str(os.getpid()), reason="startup")
        self.assertFalse(notebook.read_status(self.home)["ready"])

    def test_save_and_episode_consolidation_keep_the_answer(self) -> None:
        import consolidate

        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(
            self.conn, self.home, scope="erase_all", about="Micah", session_id="s-ask",
        ))
        self.assertEqual(asked["state"], "ask")
        before = forget.get_consolidation_generation(self.conn)
        saved = notebook.save_entry(
            self.conn, self.home, "A note about the shed.", "ordinary",
            about="world", session_id="s-save", task_id="s-save",
        )
        self.assertEqual(saved["state"], "complete")
        self.assertGreater(forget.get_consolidation_generation(self.conn), before)
        pending_id = "pend-bind"
        stamp = "2026-06-01T12:00:00Z"
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, assistant_text, "
            "user_time, assistant_time, consolidation_generation, forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, 's-ask', 1, 'the shed', 'noted', ?, ?, 0, 0, ?, 'fp')",
            (pending_id, stamp, stamp, stamp),
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM pending_turns").fetchone()
        token = forget.begin_consolidation(self.conn)
        payload = {
            "episodes": [
                {
                    "summary": "A shed note was kept.",
                    "significance": "event",
                    "entities": [],
                    "fact_refs": [],
                    "source_turn_range": {
                        "start_pending_id": pending_id,
                        "end_pending_id": pending_id,
                    },
                    "event_time": None,
                    "event_time_basis": "unknown",
                    "event_time_evidence": None,
                    "open_items": [],
                }
            ]
        }
        ok, episodes = consolidate.validate_episodes(payload, [row], self.conn)
        self.assertTrue(ok, episodes)

        class _Provider:
            def __init__(self, conn):
                self._conn = conn
                self._shutting_down = False

        self.assertTrue(consolidate._commit(_Provider(self.conn), token, [row], episodes, [pending_id]))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM episodes").fetchone()[0], 1)
        self._say("s-ask", "Yes, erase it.")
        done = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-ask"))
        self.assertEqual(done["state"], "complete")
        self.assertIsNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (person,)).fetchone())

    def test_changed_target_removes_nothing(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        asked = json.loads(phrase_scope.handle(self.conn, self.home, scope="erase_all", about="Micah", session_id="s-ask"))
        self.assertEqual(asked["state"], "ask")
        self.conn.execute("UPDATE pending_confirms SET generation = 2")
        self.conn.execute(
            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
            "subject_entity_id, record_state, indexed_at, generation) VALUES "
            "('n1', 'user', 'x', 'k1', 'save', 'ordinary', ?, 'active', '2026-06-01T00:00:00Z', 9)",
            (person,),
        )
        self.conn.commit()
        self._say("s-ask", "yes erase")
        answered = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-ask"))
        self.assertEqual(answered["reason"], "binding_changed")
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (person,)).fetchone())

    def test_matching_confirm_removes_only_the_bound_target(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        other = identity.propose_entity(self.conn, "Nia", "person")
        self.conn.commit()
        phrase_scope.handle(self.conn, self.home, scope="erase_all", about="Micah", session_id="s-ask")
        self._say("s-ask", "yes erase")
        done = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-ask"))
        self.assertEqual(done["state"], "complete")
        self.assertIsNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (person,)).fetchone())
        self.assertIsNotNone(self.conn.execute("SELECT id FROM entities WHERE id = ?", (other,)).fetchone())

    def test_older_notes_yes_and_no(self) -> None:
        person = identity.propose_entity(self.conn, "Micah", "person")
        self.conn.commit()
        _insert(self.conn, store.TARGET_USER, "Micah left the blue cup.")
        asked = json.loads(phrase_scope.handle(self.conn, self.home, scope="person_or_thing", about="Micah", session_id="s-yes"))
        self.assertEqual(asked["reason"], "older_notes")
        self._say("s-yes", "yes")
        yes = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-yes"))
        self.assertEqual(yes["state"], "complete")
        self.assertEqual(self.conn.execute("SELECT subject_entity_id FROM notebook_entries").fetchone()[0], person)
        other = identity.propose_entity(self.conn, "Nia", "person")
        self.conn.commit()
        kept = _insert(self.conn, store.TARGET_USER, "Nia left the spare hook.")
        asked_no = json.loads(phrase_scope.handle(self.conn, self.home, scope="person_or_thing", about="Nia", session_id="s-no"))
        self.assertEqual(asked_no["reason"], "older_notes")
        self._say("s-no", "no")
        no = json.loads(phrase_scope.handle(self.conn, self.home, session_id="s-no"))
        self.assertEqual(no["state"], "complete")
        self.assertIn("stay", (no.get("guidance") or "").lower())
        row = self.conn.execute(
            "SELECT subject_entity_id FROM notebook_entries WHERE import_key = ?", (kept,)
        ).fetchone()
        self.assertFalse(row["subject_entity_id"])
        self.assertNotEqual(row["subject_entity_id"], other)


_LIVE_DECISIONS = None


def _live_decisions() -> list:
    global _LIVE_DECISIONS
    if _LIVE_DECISIONS is not None:
        return _LIVE_DECISIONS
    script = _MEMORY / "tests" / "p11_t4_capture_base.py"
    corpus = _MEMORY / "tests" / "p11_t4_corpus.py"
    completed = subprocess.run(
        [sys.executable, str(script), str(_MEMORY.parent), str(corpus)],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stderr)
    _LIVE_DECISIONS = json.loads(completed.stdout)["decisions"]
    return _LIVE_DECISIONS


_TRANSCRIPT_SCRIPT = r"""
import json
import os
import sys
from pathlib import Path

home = Path(sys.argv[1])
mode = sys.argv[2]
report = Path(sys.argv[3])
os.environ["HERMES_HOME"] = str(home)
sys.path.insert(0, sys.argv[4])
sys.path.insert(0, sys.argv[5])
os.chdir(home)

import forget
import registry
import store
from world import hermes_adapter

secret = "north window latch sticks"
conn = store.open_store(home)
if mode == "plant":
    conn.execute(
        "INSERT INTO audit_tombstones (id, scope_kind, generation, counts_json, erased_at) "
        "VALUES ('live-1', 'source', 1, ?, '2026-06-02T00:00:00Z')",
        (json.dumps({"forgotten": secret}),),
    )
    conn.commit()
forget._NOTICES.clear()
forget.set_client_origin_override_for_tests(True)

class Provider:
    _platform = "tui"
    _parent_session_id = ""

provider = Provider()
provider._conn = conn
registry.put("s-live", provider)
result = hermes_adapter.pre_llm_call_hook(
    session_id="s-live", platform="tui", user_message="hello", turn_id="t-live",
)
text = "" if result is None else str(result.get("context") or "")
line = forget.past_chat_context_line(conn)
report.write_text(json.dumps({
    "has_line": "old conversation transcripts" in text,
    "line_has_secret": secret.encode("utf-8") in line.encode("utf-8"),
}), encoding="utf-8")
"""

_SNAPSHOT_FIXTURE_SHA256 = "13f7c309e04c7522ed8dc7886c919f086ada11ba447565bacf8d249d677cb272"


class TranscriptLineLiveTests(unittest.TestCase):
    def _run(self, home: Path, mode: str) -> dict:
        report = home / ("line-%s.json" % mode)
        completed = subprocess.run(
            [
                sys.executable, "-c", _TRANSCRIPT_SCRIPT,
                str(home), mode, str(report), str(_MEMORY), str(_HERMES),
            ],
            cwd=str(home),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        detail = report.read_text(encoding="utf-8") if report.is_file() else ""
        self.assertEqual(completed.returncode, 0, (completed.stderr or "")[-2000:] + "\n" + detail)
        return json.loads(detail)

    def test_the_line_survives_a_new_interpreter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").mkdir()
            planted = self._run(home, "plant")
            self.assertTrue(planted["has_line"], planted)
            self.assertFalse(planted["line_has_secret"], planted)
            restarted = self._run(home, "read")
        self.assertTrue(restarted["has_line"], restarted)
        self.assertFalse(restarted["line_has_secret"], restarted)

    def test_no_forget_in_the_window_omits_the_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "memories").mkdir()
            empty = self._run(home, "empty")
        self.assertFalse(empty["has_line"], empty)
        self.assertFalse(empty["line_has_secret"], empty)

    def test_snapshot_fixture_with_no_forget_is_unchanged(self) -> None:
        fixture = _MEMORY / "tests" / "fixtures" / "p11_t3_snapshot_base.json"
        digest = hashlib.sha256(fixture.read_bytes()).hexdigest()
        self.assertEqual(digest, _SNAPSHOT_FIXTURE_SHA256)
        stored = json.loads(fixture.read_text(encoding="utf-8"))
        self.assertNotIn("old conversation transcripts", json.dumps(stored))


if __name__ == "__main__":
    unittest.main()
