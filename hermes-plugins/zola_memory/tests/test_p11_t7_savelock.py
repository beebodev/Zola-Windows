"""Two writers on one store connection. The second runs inside the first unlocked window."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import forget
import identity
import json
import log as memlog
import sqlite3
import store
from world import meaning, notebook, notebook_import, save_gate


class _Window:
    """Same connection. The held writer stops inside its first statement."""

    def __init__(self, conn: object) -> None:
        self._conn = conn
        self._guard = threading.Lock()
        self._busy = 0
        self.overlap = False
        self.entered = threading.Event()
        self.release = threading.Event()
        self._holder = None
        self._held = False

    def hold_current_thread(self) -> None:
        self._holder = threading.get_ident()

    def execute(self, sql, params=()):
        with self._guard:
            if self._busy:
                self.overlap = True
            self._busy += 1
        try:
            if (
                self._holder == threading.get_ident()
                and not self._held
            ):
                self._held = True
                self.entered.set()
                if not self.release.wait(15):
                    raise TimeoutError("held writer was not released")
            if params == ():
                return self._conn.execute(sql)
            return self._conn.execute(sql, params)
        finally:
            with self._guard:
                self._busy -= 1

    def __getattr__(self, name: str):
        return getattr(self._conn, name)


class SaveLockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7savelock_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        meaning.set_checker_for_tests(lambda *_args: "yes")
        (self.home / "config.yaml").write_text(
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self.raw = store.open_store(self.home)
        notebook_import.run_import(self.raw, self.home)
        notebook.render(self.raw, self.home)
        self.conn = _Window(self.raw)

    def tearDown(self) -> None:
        self.conn.release.set()
        meaning.set_checker_for_tests(None)
        notebook.set_home_for_tests(None)
        self.raw.close()
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _files_match_store(self) -> None:
        rows = notebook.rendered_rows(self.raw)
        moment = datetime.now(timezone.utc)
        user = notebook.body_for(rows, store.TARGET_USER, moment)
        memory = notebook.body_for(rows, store.TARGET_MEMORY, moment)
        mem = self.home / "memories"
        self.assertEqual((mem / "USER.md").read_text(encoding="utf-8"), user)
        self.assertEqual((mem / "MEMORY.md").read_text(encoding="utf-8"), memory)

    def _active_texts(self) -> set:
        return {
            str(row["text"])
            for row in self.raw.execute(
                "SELECT text FROM notebook_entries WHERE record_state = 'active'"
            )
        }

    def _second_inside_first_window(self, first, second) -> list:
        """Hold the first writer in its opening statement, then run the second."""
        errors: list = []

        def run_first() -> None:
            try:
                self.conn.hold_current_thread()
                first()
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        def run_second() -> None:
            try:
                second()
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        held = threading.Thread(target=run_first)
        other = threading.Thread(target=run_second)
        other_started = False
        held.start()
        try:
            self.assertTrue(self.conn.entered.wait(10), "first writer never reached the store")
            other.start()
            other_started = True
            deadline = time.perf_counter() + 2
            while time.perf_counter() < deadline:
                if self.conn.overlap or not other.is_alive():
                    break
                time.sleep(0.01)
        finally:
            self.conn.release.set()
            held.join(timeout=20)
            if other_started:
                other.join(timeout=20)
        self.assertFalse(held.is_alive(), "held writer hung")
        self.assertTrue(other_started, "second writer was not started")
        self.assertFalse(other.is_alive(), "second writer hung")
        self.assertFalse(
            self.conn.overlap,
            "second writer used the store while the first was still in its opening statement",
        )
        return errors

    def test_two_saves_at_once_land_in_the_store_and_the_files(self) -> None:
        lines = (
            "The porch swing is already fixed.",
            "The side gate stays latched.",
        )

        def save(line: str) -> None:
            saved = notebook.save_entry(
                self.conn, self.home, line, "ordinary", about="world",
                session_id="s-two", task_id="s-two",
            )
            if saved.get("state") != "complete":
                raise AssertionError(saved)

        errors = self._second_inside_first_window(
            lambda: save(lines[0]),
            lambda: save(lines[1]),
        )
        self.assertEqual(errors, [])
        stored = self._active_texts()
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        for line in lines:
            self.assertIn(line, stored)
            self.assertIn(line, memory)
        self._files_match_store()

    def test_save_and_save_name_blocked_at_once_both_take_effect(self) -> None:
        key = notebook.name_key("Nerys")
        blocked = forget.journaled_apply(
            self.raw, {"scope_kind": "name_suppress", "name_key": key}, self.home
        )
        self.assertTrue(blocked.get("ok"), blocked)
        seen = {}

        def save() -> None:
            saved = notebook.save_entry(
                self.conn, self.home, "The kiln shelf is clear.", "ordinary", about="world",
                session_id="s-block", task_id="s-block",
            )
            if saved.get("state") != "complete":
                raise AssertionError(saved)

        def check() -> None:
            seen["named"] = forget.save_name_blocked(self.conn, "Nerys left the kiln key.")
            seen["other"] = forget.save_name_blocked(self.conn, "The kiln shelf is clear.")

        errors = self._second_inside_first_window(save, check)
        self.assertEqual(errors, [])
        self.assertTrue(seen.get("named"), seen)
        self.assertFalse(seen.get("other"), seen)
        self.assertIn("The kiln shelf is clear.", self._active_texts())
        self._files_match_store()

    def test_save_and_forget_at_once_forget_wins_and_the_other_save_lands(self) -> None:
        kept = "The ferry bell is on the hook."
        gone = "The old till is in the shed."
        first = notebook.save_entry(
            self.raw, self.home, gone, "ordinary", about="world",
            session_id="s-forget", task_id="s-forget",
        )
        self.assertEqual(first.get("state"), "complete", first)
        key = first["import_key"]
        forgotten = {}

        def save() -> None:
            saved = notebook.save_entry(
                self.conn, self.home, kept, "ordinary", about="world",
                session_id="s-forget", task_id="s-forget",
            )
            if saved.get("state") != "complete":
                raise AssertionError(saved)

        def remove() -> None:
            forgotten["result"] = forget.journaled_apply(
                self.conn, {"scope_kind": "proposition", "import_keys": [key]}, self.home
            )

        errors = self._second_inside_first_window(save, remove)
        self.assertEqual(errors, [])
        self.assertTrue(forgotten.get("result", {}).get("ok"), forgotten)
        stored = self._active_texts()
        self.assertIn(kept, stored)
        self.assertNotIn(gone, stored)
        state = self.raw.execute(
            "SELECT record_state FROM notebook_entries WHERE import_key = ?",
            (key,),
        ).fetchone()
        self.assertIsNotNone(state)
        self.assertEqual(state["record_state"], "forgotten")
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn(kept, memory)
        self.assertNotIn(gone, memory)
        self._files_match_store()

    def test_save_while_render_runs_leaves_file_and_store_in_agreement(self) -> None:
        line = "The lane gate sticks in frost."

        def save() -> None:
            saved = notebook.save_entry(
                self.conn, self.home, line, "ordinary", about="world",
                session_id="s-render", task_id="s-render",
            )
            if saved.get("state") != "complete":
                raise AssertionError(saved)

        def redraw() -> None:
            rendered = notebook.render(self.conn, self.home)
            if not rendered.get("ok"):
                raise AssertionError(rendered)

        errors = self._second_inside_first_window(save, redraw)
        self.assertEqual(errors, [])
        self.assertIn(line, self._active_texts())
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn(line, memory)
        self._files_match_store()

    def test_a_same_name_fact_ask_lets_another_connection_write(self) -> None:
        """An ask that created a name must not leave the writer transaction open."""

        def save_fact(said: str, who: str, what: str) -> dict:
            return json.loads(
                save_gate.handle(
                    {
                        "said": said,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                        "who": who,
                        "what": what,
                        "predicate": "uses",
                    },
                    {
                        "conn": self.raw,
                        "session_id": "s-ask",
                        "turn_id": "t-ask",
                        "user_message": said,
                        "coverage": "present",
                        "sources": [],
                        "zola_context": False,
                    },
                )
            )

        first = save_fact("Soren drives the Ridge.", "Soren", "the Ridge")
        self.assertEqual(first.get("stored_as"), "claim", first)
        identity.propose_entity(self.raw, "the Ridge", "vehicle")
        self.raw.commit()
        asked = save_fact("Wren drives the Ridge.", "Wren", "the Ridge")
        self.assertEqual(asked.get("state"), "ask", asked)
        self.assertFalse(self.raw.in_transaction)
        other = sqlite3.connect(str(store.db_path(self.home)), timeout=1)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.execute("ROLLBACK")
        finally:
            other.close()
