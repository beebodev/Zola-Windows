"""First-turn briefing capture, and a note when the outside check cannot run."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY), str(_WORKSPACE)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, str(_HERMES))
    sys.path.insert(0, str(_WORKSPACE))
    sys.path.insert(0, str(_MEMORY))

import log as memlog
import store
from provider import ZolaMemoryProvider
from world import claim_writer, fingerprints, memory_tools, notebook

_SENTENCE = "The porch swing is already fixed."
_GIST = "The crate has a green ribbon today."


_DROPPED_OUTSIDE = {}


def _drop_outside() -> None:
    _DROPPED_OUTSIDE.clear()
    for name in list(sys.modules):
        if name == "outside" or name.endswith(".outside") or name.endswith(".world.outside"):
            _DROPPED_OUTSIDE[name] = sys.modules.pop(name)


def _restore_outside() -> None:
    sys.modules.update(_DROPPED_OUTSIDE)
    restored = _DROPPED_OUTSIDE.get("world.outside")
    _DROPPED_OUTSIDE.clear()
    if restored is not None:
        sys.modules["world.outside"] = restored
        package = sys.modules.get("world")
        if package is not None:
            package.outside = restored
    _bind_outside()


def _bind_outside() -> None:
    """save_gate keeps the outside module it imported. A reload has to point it again."""
    import world.outside as outside_mod
    import world.save_gate as save_gate_mod

    save_gate_mod.outside = outside_mod


class FirstTurnTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7first_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        (self.home / "config.yaml").write_text(
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self._load_workspace()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        notebook.set_home_for_tests(None)
        self.surface.reset_for_tests()
        self.turn_context.clear_all_for_tests()
        self.origin.clear_for_tests()
        _restore_outside()
        self.taint.reset_store_path_for_tests()
        self.proactive_store.set_db_path_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _load_workspace(self) -> None:
        import importlib.util

        if "hermes_plugins" not in sys.modules:
            package = types.ModuleType("hermes_plugins")
            package.__path__ = [str(_MEMORY.parent)]
            package.__package__ = "hermes_plugins"
            sys.modules["hermes_plugins"] = package
        parent_name = "hermes_plugins.zola_workspace"
        if parent_name not in sys.modules:
            parent = types.ModuleType(parent_name)
            parent.__path__ = [str(_WORKSPACE)]
            parent.__package__ = parent_name
            sys.modules[parent_name] = parent

        def load(leaf: str):
            full = parent_name + "." + leaf
            if full in sys.modules and getattr(sys.modules[full], "__file__", None):
                return sys.modules[full]
            spec = importlib.util.spec_from_file_location(
                full, _WORKSPACE / (leaf + ".py"), submodule_search_locations=[str(_WORKSPACE)]
            )
            module = importlib.util.module_from_spec(spec)
            module.__package__ = parent_name
            sys.modules[full] = module
            spec.loader.exec_module(module)
            return module

        self.proactive_store = load("proactive_store")
        self.taint = load("taint")
        self.turn_context = load("turn_context")
        self.origin = self.turn_context._origin()
        self.surface = load("surface")
        self.proactive_store.set_db_path_for_tests(self.home / "proactive" / "proactive.db")
        self.taint.set_store_path_for_tests(self.home / "taint.sqlite")
        self.taint.set_lineage_root_fn_for_tests(lambda session_id: session_id)
        self.surface.reset_for_tests()
        self.surface.set_enabled_for_tests(True)
        self.surface.set_now_for_tests(datetime(2026, 6, 2, tzinfo=timezone.utc))
        self.turn_context.clear_all_for_tests()
        self.origin.clear_for_tests()
        if sys.modules.get("tui_gateway.server") is not None:
            self.origin.install_wrap()

    def _mail(self) -> None:
        conn = self.proactive_store.connect(self.home / "proactive" / "proactive.db", retry=False)
        try:
            inserted = self.proactive_store.insert_item(
                conn,
                source="gmail",
                message_id="m-first",
                thread_id="th-first",
                sender_address="sender@example.com",
                sender_display_name="Sender",
                subject="Crate",
                snippet="snippet",
                body="body",
                now=datetime(2026, 6, 2, tzinfo=timezone.utc),
            )
            self.assertTrue(inserted["ok"], inserted)
            claimed = self.proactive_store.claim_rank(
                conn, inserted["id"], now=datetime(2026, 6, 2, tzinfo=timezone.utc)
            )
            self.assertTrue(claimed["ok"], claimed)
            done = self.proactive_store.complete_rank(
                conn,
                inserted["id"],
                claimed["attempt_id"],
                label="important",
                gist=_GIST,
                now=datetime(2026, 6, 2, tzinfo=timezone.utc),
            )
            self.assertTrue(done["ok"], done)
        finally:
            conn.close()

    def _save(self, said: str, message: str, session_id: str, turn_id: str) -> dict:
        from tools.approval_context import _approval_turn_id

        guard_name = "hermes_plugins.zola_workspace.guards"
        if guard_name not in sys.modules or not hasattr(sys.modules[guard_name], "evaluate_memory_taint"):
            guard = types.ModuleType(guard_name)
            guard.evaluate_memory_taint = lambda *args, **kwargs: None
            sys.modules[guard_name] = guard
        self.turn_context.record_pre_llm_call(
            turn_id=turn_id,
            task_id=session_id,
            session_id=session_id,
            platform="tui",
            user_message=message,
        )
        token = _approval_turn_id.set(turn_id)
        try:
            return json.loads(
                memory_tools.handle(
                    "zola_save",
                    {"said": said, "about": "world", "sensitivity": "ordinary"},
                )
            )
        finally:
            _approval_turn_id.reset(token)

    def test_first_turn_briefing_then_his_sentence_is_kept(self) -> None:
        _drop_outside()
        provider = ZolaMemoryProvider()
        provider.initialize("sess-first", hermes_home=str(self.home))
        self.addCleanup(provider.shutdown)
        _bind_outside()
        self._mail()
        self.turn_context.record_pre_llm_call(
            turn_id="turn-first",
            task_id="sess-first",
            session_id="sess-first",
            platform="tui",
            user_message="Morning.",
        )
        self.origin.grant_turn_for_tests("turn-first", "Morning.")
        block = self.surface.pre_llm_call_hook(
            turn_id="turn-first",
            session_id="sess-first",
            task_id="sess-first",
            user_message="Morning.",
        )
        self.assertTrue(block)
        provider.on_turn_start(1, "Morning.")
        conn = store.open_store(self.home)
        self.addCleanup(conn.close)
        gaps = conn.execute(
            "SELECT COUNT(*) FROM fingerprint_seen WHERE state = 'gap'"
        ).fetchone()[0]
        self.assertEqual(gaps, 0)
        now = datetime(2026, 6, 2, tzinfo=timezone.utc)
        self.assertEqual(
            fingerprints.coverage(conn, "sess-first", tainted=True, now=now, lineage_key="sess-first"),
            "present",
        )
        claim_writer.set_connection_for_tests(conn)
        fingerprints.set_capture_connection_for_tests(conn)
        saved = self._save(_SENTENCE, _SENTENCE, "sess-first", "turn-save")
        self.assertEqual(saved.get("state"), "complete", saved)
        row = conn.execute(
            "SELECT text FROM notebook_entries WHERE text = ?", (_SENTENCE,)
        ).fetchone()
        self.assertIsNotNone(row)


class UncheckedSaveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7unchecked_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        from world import notebook_import

        notebook_import.run_import(self.conn, self.home)
        claim_writer.set_connection_for_tests(self.conn)
        fingerprints.set_capture_home(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        self._records = {}
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda turn_id: self._records.get(turn_id)
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": True
        taint.lineage_root = lambda session_id: session_id
        guard = types.ModuleType("hermes_plugins.zola_workspace.guards")
        guard.evaluate_memory_taint = lambda *args, **kwargs: None
        self._saved = {}
        for name, module in (
            ("hermes_plugins.zola_workspace.turn_context", turn),
            ("hermes_plugins.zola_workspace.taint", taint),
            ("hermes_plugins.zola_workspace.guards", guard),
        ):
            if name in sys.modules:
                self._saved[name] = sys.modules.pop(name)
            sys.modules[name] = module
        fingerprints.note_gap("sess-gap", "sess-gap", "unaccounted")

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        notebook.set_home_for_tests(None)
        for name in (
            "hermes_plugins.zola_workspace.turn_context",
            "hermes_plugins.zola_workspace.taint",
            "hermes_plugins.zola_workspace.guards",
        ):
            sys.modules.pop(name, None)
        sys.modules.update(self._saved)
        self.conn.close()
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _save(self, said: str, message: str | None = None) -> dict:
        from tools.approval_context import _approval_turn_id

        spoken = said if message is None else message
        _approval_turn_id.set("t-gap")
        self._records["t-gap"] = types.SimpleNamespace(
            user_message=spoken, session_id="sess-gap", zola_context=False
        )
        return json.loads(
            memory_tools.handle(
                "zola_save",
                {"said": said, "about": "world", "sensitivity": "ordinary"},
            )
        )

    def test_his_sentence_is_kept_when_the_check_cannot_run(self) -> None:
        saved = self._save(_SENTENCE)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertNotEqual(saved.get("reason"), "not_his_words")
        row = self.conn.execute(
            "SELECT text, check_ran FROM notebook_entries WHERE text = ?",
            (_SENTENCE,),
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(int(row["check_ran"]), 0)
        guidance = str(saved.get("guidance") or "")
        self.assertNotIn("unchecked", guidance.lower())
        self.assertNotIn("check didn't", guidance.lower())
        log_path = self.home / "logs" / "zola_memory.log"
        text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
        self.assertIn("zola_memory.save_unchecked", text)
        self.assertNotIn(_SENTENCE, text)

    def test_outside_words_are_not_kept_as_his_when_the_check_cannot_run(self) -> None:
        page = "The ferry schedule says the early boat leaves at seven."
        now = datetime(2026, 6, 2, tzinfo=timezone.utc)
        fingerprints.capture(
            self.conn, "sess-gap", "email", "mail-1", "-", page, now, lineage_key="sess-gap"
        )
        refused = self._save(page)
        self.assertNotEqual(refused.get("state"), "complete", refused)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ?", (page,)
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_a_secret_is_still_refused_when_the_check_cannot_run(self) -> None:
        secret = "The password is hunter2."
        refused = self._save(secret)
        self.assertEqual(refused.get("state"), "refused", refused)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM notebook_entries WHERE text = ?", (secret,)
        ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_a_question_is_still_refused_when_the_check_cannot_run(self) -> None:
        question = "Is the porch swing fixed?"
        refused = self._save(question)
        self.assertNotEqual(refused.get("state"), "complete", refused)

    def test_a_rewording_is_not_his_words(self) -> None:
        refused = self._save("The porch swing is fixed already.", _SENTENCE)
        self.assertEqual(refused.get("reason"), "not_his_words", refused)

    def test_check_could_not_run_is_not_called_not_his_words(self) -> None:
        saved = self._save(_SENTENCE)
        self.assertNotEqual(saved.get("reason"), "not_his_words", saved)
        if saved.get("state") != "complete":
            self.assertEqual(saved.get("reason"), "coverage_unknown", saved)


if __name__ == "__main__":
    unittest.main()
