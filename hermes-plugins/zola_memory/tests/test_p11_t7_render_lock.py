"""Render and import take the store lock. Two writers do not share one transaction."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import log as memlog
import store
from world import notebook, notebook_import


class RenderLockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7lock_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        (self.home / "config.yaml").write_text(
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self.conn = store.open_store(self.home)
        notebook_import.run_import(self.conn, self.home)
        notebook.render(self.conn, self.home)

    def tearDown(self) -> None:
        notebook.set_home_for_tests(None)
        self.conn.close()
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _files_match_store(self) -> None:
        rows = notebook.rendered_rows(self.conn)
        moment = datetime.now(timezone.utc)
        user = notebook.body_for(rows, store.TARGET_USER, moment)
        memory = notebook.body_for(rows, store.TARGET_MEMORY, moment)
        mem = self.home / "memories"
        self.assertEqual((mem / "USER.md").read_text(encoding="utf-8"), user)
        self.assertEqual((mem / "MEMORY.md").read_text(encoding="utf-8"), memory)

    def test_two_renders_beside_a_locked_writer(self) -> None:
        errors: list[BaseException] = []
        start = threading.Barrier(3)

        def renderer() -> None:
            try:
                start.wait(timeout=10)
                for _ in range(24):
                    result = notebook.render(self.conn, self.home)
                    if not result.get("ok"):
                        raise AssertionError(result)
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        def writer() -> None:
            try:
                start.wait(timeout=10)
                for index in range(24):
                    text = "Locked writer note %d." % index
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    with store.locked(self.conn):
                        self.conn.execute("BEGIN IMMEDIATE")
                        self.conn.execute(
                            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, "
                            "sensitivity, record_state, indexed_at, in_file) "
                            "VALUES (?, 'memory', ?, ?, 'save', 'ordinary', 'active', ?, 1)",
                            (str(uuid.uuid4()), text, "lock-" + str(index), now),
                        )
                        self.conn.commit()
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [
            threading.Thread(target=renderer),
            threading.Thread(target=renderer),
            threading.Thread(target=writer),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=40)
        self.assertEqual(errors, [])
        stored = {
            str(row["text"])
            for row in self.conn.execute(
                "SELECT text FROM notebook_entries WHERE record_state = 'active'"
            )
        }
        for index in range(24):
            self.assertIn("Locked writer note %d." % index, stored)
        rendered = notebook.render(self.conn, self.home)
        self.assertTrue(rendered.get("ok"), rendered)
        self._files_match_store()

    def test_two_saves_at_once_land_in_the_store_and_the_files(self) -> None:
        errors: list[BaseException] = []
        start = threading.Barrier(2)
        lines = (
            "The porch swing is already fixed.",
            "The side gate stays latched.",
        )

        def saver(line: str) -> None:
            try:
                start.wait(timeout=10)
                saved = notebook.save_entry(
                    self.conn, self.home, line, "ordinary", about="world",
                    session_id="s-two", task_id="s-two",
                )
                if saved.get("state") != "complete":
                    raise AssertionError(saved)
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=saver, args=(line,)) for line in lines]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=40)
        self.assertEqual(errors, [])
        stored = {
            str(row["text"])
            for row in self.conn.execute(
                "SELECT text FROM notebook_entries WHERE record_state = 'active'"
            )
        }
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        for line in lines:
            self.assertIn(line, stored)
            self.assertIn(line, memory)
        self._files_match_store()

    def test_a_save_completes_when_the_seal_replace_is_busy(self) -> None:
        first = notebook.save_entry(
            self.conn,
            self.home,
            "The porch light is on a timer.",
            "ordinary",
            about="world",
            session_id="s-seal",
            task_id="s-seal",
        )
        self.assertEqual(first.get("state"), "complete", first)
        real_replace = os.replace
        seen = {"n": 0}

        def busy_once(src, dst):
            if str(dst).endswith("notebook.sha256") and seen["n"] == 0:
                seen["n"] += 1
                raise PermissionError(5, "Access is denied")
            return real_replace(src, dst)

        with mock.patch("os.replace", busy_once):
            saved = notebook.save_entry(
                self.conn,
                self.home,
                "Tobin starts his new job Monday.",
                "ordinary",
                about="world",
                session_id="s-seal",
                task_id="s-seal",
            )
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("reason"), "saved", saved)
        row = self.conn.execute(
            "SELECT text FROM notebook_entries WHERE text = ?",
            ("Tobin starts his new job Monday.",),
        ).fetchone()
        self.assertIsNotNone(row)

    def test_a_save_completes_when_the_memory_file_replace_is_busy(self) -> None:
        first = notebook.save_entry(
            self.conn,
            self.home,
            "The porch light is on a timer.",
            "ordinary",
            about="world",
            session_id="s-memory-file",
            task_id="s-memory-file",
        )
        self.assertEqual(first.get("state"), "complete", first)
        real_replace = os.replace
        seen = {"n": 0}

        def busy_once(src, dst):
            if str(dst).endswith("MEMORY.md") and seen["n"] == 0:
                seen["n"] += 1
                raise PermissionError(5, "Access is denied")
            return real_replace(src, dst)

        with mock.patch("os.replace", busy_once):
            saved = notebook.save_entry(
                self.conn,
                self.home,
                "Tobin starts his new job Monday.",
                "ordinary",
                about="world",
                session_id="s-memory-file",
                task_id="s-memory-file",
            )
        self.assertEqual(seen["n"], 1)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("reason"), "saved", saved)
        memory = (self.home / "memories" / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn("Tobin starts his new job Monday.", memory)
        self._files_match_store()
