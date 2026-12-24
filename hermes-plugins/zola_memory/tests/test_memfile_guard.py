"""MEMFILE-GUARD: outside notebook edits are restored, never indexed."""

from __future__ import annotations

import importlib.util
import inspect
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_HERMES_ROOT = Path(r"C:\Users\test\Dev\hermes-agent")
if str(_HERMES_ROOT) not in sys.path:
    sys.path.insert(0, str(_HERMES_ROOT))

import fact_index
import forget
import log as memlog
import registry
import store
import time_context
from provider import ZolaMemoryProvider

SYN_KEEP = "[project] Demo codename is Aurora Quill."
SYN_TAMPER = "[project] ZQX-MG-TAMPER was written outside the memory tool."


class _Home(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.mkdtemp(prefix="zola_memfile_")
        self.home = Path(self._tmpdir)
        self.memories = self.home / "memories"
        self.memories.mkdir()
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_erase_failure_hook(None)
        registry.clear_for_tests()

    def tearDown(self) -> None:
        forget.set_erase_failure_hook(None)
        registry.clear_for_tests()
        memlog.reset_log_handler_for_tests()
        import shutil

        shutil.rmtree(self._tmpdir, ignore_errors=True)
        for name in list(sys.modules):
            if name == "_zola_memory_pkg_init_guard" or name.startswith("_zola_memory_pkg_init_guard."):
                sys.modules.pop(name, None)
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home

    def _rendered(self, line: str) -> str:
        from world import notebook

        return store.ENTRY_DELIMITER.join([notebook.HEADER, line])

    def _write(self, memory) -> None:
        (self.memories / "USER.md").write_text("", encoding="utf-8")
        (self.memories / "MEMORY.md").write_text(
            store.ENTRY_DELIMITER.join(memory), encoding="utf-8"
        )

    def _log(self) -> str:
        path = self.home / "logs" / memlog.LOG_FILENAME
        if not path.exists():
            return ""
        return path.read_text(encoding="utf-8")

    def _init(self):
        init_path = Path(__file__).resolve().parents[1] / "__init__.py"
        spec = importlib.util.spec_from_file_location("_zola_memory_pkg_init_guard", init_path)
        assert spec is not None and spec.loader is not None
        if "_zola_memory_pkg_init_guard" in sys.modules:
            return sys.modules["_zola_memory_pkg_init_guard"]
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_zola_memory_pkg_init_guard"] = mod
        spec.loader.exec_module(mod)
        return mod


class RestoreTests(_Home):
    def test_unexpected_edit_restored_and_not_indexed(self) -> None:
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        self._write([SYN_KEEP, SYN_TAMPER])
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(result["added"], 0)
        self.assertTrue(result["restored"])
        self.assertIsNone(
            conn.execute(
                "SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)
            ).fetchone()
        )
        self.assertEqual((self.memories / "MEMORY.md").read_text(encoding="utf-8"), self._rendered(SYN_KEEP))
        log = self._log()
        self.assertIn("zola_memory.notebook_file_aside", log)
        self.assertNotIn(memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED, log)
        self.assertNotIn(SYN_TAMPER, log)
        self.assertNotIn("ZQX-MG-TAMPER", log)
        conn.close()

    def test_memory_tool_write_is_not_flagged(self) -> None:
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        self._write([SYN_KEEP, SYN_TAMPER])
        fact_index.handle_memory_write(
            conn,
            self.home,
            action="add",
            target="memory",
            content=SYN_TAMPER,
            metadata={},
            user_message="note",
        )
        row = conn.execute(
            "SELECT source FROM facts WHERE text = ?", (SYN_TAMPER,)
        ).fetchone()
        self.assertEqual(row["source"], store.SOURCE_NOTIFY)
        self.assertNotIn(memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED, self._log())
        follow = fact_index.run_file_check(conn, self.home, force=False)
        self.assertTrue(follow["skipped_hash_match"])
        conn.close()

    def test_fingerprint_survives_the_hook_gap(self) -> None:
        """Hermes writes the file, then the hook runs. That order is not tampering."""
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        self._write([SYN_KEEP, "[project] Demo spare key is labelled ZQX-MG-1."])
        fact_index.handle_memory_write(
            conn,
            self.home,
            action="add",
            target="memory",
            content="[project] Demo spare key is labelled ZQX-MG-1.",
            metadata={},
            user_message="note",
        )
        digest = store.combined_files_sha256(self.home)
        self.assertEqual(store.meta_get(conn, store.META_FILES_SHA256), digest)
        self.assertNotIn(memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED, self._log())
        conn.close()

    def test_forgotten_fact_is_not_restored(self) -> None:
        conn = store.open_store(self.home)
        self._write([SYN_KEEP, SYN_TAMPER])
        fact_index.run_file_check(conn, self.home, force=True)
        fact_id = conn.execute(
            "SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)
        ).fetchone()["id"]
        self.assertTrue(forget.erase_fact(conn, fact_id, reason=forget.ERASE_REASON_REMOVE))
        # The file still holds the erased line, the way a stale copy would.
        self._write([SYN_KEEP, SYN_TAMPER])
        fact_index.run_file_check(conn, self.home, force=True)
        self.assertIsNone(
            conn.execute("SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)).fetchone()
        )
        self.assertNotIn(SYN_TAMPER, (self.memories / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertIn(SYN_KEEP, (self.memories / "MEMORY.md").read_text(encoding="utf-8"))
        conn.close()

    def test_notice_once_and_startup_restores_before_a_session(self) -> None:
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        self._write([SYN_KEEP, SYN_TAMPER])
        fact_index.run_file_check(conn, self.home, force=True)
        self.assertTrue(fact_index.consume_notebook_notice(conn))
        self.assertFalse(fact_index.consume_notebook_notice(conn))
        conn.close()

        self._write([SYN_KEEP, SYN_TAMPER])
        import importlib.util

        init_path = Path(__file__).resolve().parents[1] / "__init__.py"
        spec = importlib.util.spec_from_file_location("_zola_memory_pkg_init_guard", init_path)
        assert spec is not None and spec.loader is not None
        if "_zola_memory_pkg_init_guard" in sys.modules:
            mod = sys.modules["_zola_memory_pkg_init_guard"]
        else:
            mod = importlib.util.module_from_spec(spec)
            sys.modules["_zola_memory_pkg_init_guard"] = mod
            spec.loader.exec_module(mod)
        mod._reconcile_before_sessions()
        self.assertEqual((self.memories / "MEMORY.md").read_text(encoding="utf-8"), self._rendered(SYN_KEEP))
        self.assertNotIn(SYN_TAMPER, self._log())

    def test_notice_is_in_the_turn_context_once(self) -> None:
        provider = ZolaMemoryProvider()
        provider.initialize("sid-notice", hermes_home=str(self.home))
        self._write([SYN_KEEP])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        self._write([SYN_TAMPER])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        registry.put("sid-notice", provider)
        first = time_context.handle_pre_llm_call(provider, session_id="sid-notice", platform="tui")
        second = time_context.handle_pre_llm_call(provider, session_id="sid-notice", platform="tui")
        self.assertIn(fact_index.NOTEBOOK_NOTICE, first["context"])
        self.assertNotIn(SYN_TAMPER, first["context"])
        self.assertIn(fact_index.NOTEBOOK_NOTICE, second["context"])
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertTrue(
            fact_index.finish_notebook_notice(
                "sid-notice",
                completed=True,
                failed=False,
                interrupted=False,
                conn=provider._conn,
            )
        )
        third = time_context.handle_pre_llm_call(provider, session_id="sid-notice", platform="tui")
        self.assertNotIn(fact_index.NOTEBOOK_NOTICE, third["context"])
        provider.shutdown()

    def test_notice_is_told_once_then_cleared(self) -> None:
        provider = ZolaMemoryProvider()
        provider.initialize("sid-once", hermes_home=str(self.home))
        self._write([SYN_KEEP])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        self._write([SYN_TAMPER])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        registry.put("sid-once", provider)
        registry.put("sid-next", provider)
        first = time_context.handle_pre_llm_call(provider, session_id="sid-once", platform="tui")
        self.assertIn(fact_index.NOTEBOOK_NOTICE, first["context"])
        nxt = time_context.handle_pre_llm_call(provider, session_id="sid-next", platform="tui")
        self.assertNotIn(fact_index.NOTEBOOK_NOTICE, (nxt or {}).get("context") or "")
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "0")
        provider.shutdown()

    def test_notice_stands_outside_the_time_line(self) -> None:
        provider = ZolaMemoryProvider()
        provider.initialize("sid-place", hermes_home=str(self.home))
        self._write([SYN_KEEP])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        self._write([SYN_TAMPER])
        fact_index.run_file_check(provider._conn, self.home, force=True)
        registry.put("sid-place", provider)
        brian = time_context.handle_pre_llm_call(provider, session_id="sid-place", platform="tui")
        ctx = brian["context"]
        self.assertIn("\n\n" + fact_index.NOTEBOOK_NOTICE, ctx)
        self.assertLess(ctx.index("[Time:"), ctx.index(fact_index.NOTEBOOK_NOTICE))
        self.assertNotIn("<memory-context>", ctx)
        self.assertTrue(fact_index.NOTEBOOK_NOTICE.startswith("[Tell the speaker this turn"))
        self.assertNotIn(SYN_TAMPER, ctx)
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertIsNone(
            time_context.handle_pre_llm_call(
                provider,
                session_id="sid-place",
                platform="tui",
                parent_session_id="background-parent",
            )
        )
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertFalse(
            fact_index.finish_notebook_notice(
                "sid-other",
                completed=True,
                failed=False,
                interrupted=False,
                conn=provider._conn,
            )
        )
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertFalse(
            fact_index.finish_notebook_notice(
                "sid-place",
                completed=False,
                failed=True,
                interrupted=False,
                conn=provider._conn,
            )
        )
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "1")
        again = time_context.handle_pre_llm_call(provider, session_id="sid-place", platform="tui")
        self.assertIn(fact_index.NOTEBOOK_NOTICE, again["context"])
        self.assertTrue(
            fact_index.finish_notebook_notice(
                "sid-place",
                completed=True,
                failed=False,
                interrupted=False,
                conn=provider._conn,
            )
        )
        self.assertEqual(store.meta_get(provider._conn, store.META_NOTEBOOK_NOTICE), "0")
        provider.shutdown()

    def test_renderer_seal_matches_the_index(self) -> None:
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        self.assertTrue(fact_index.note_legitimate_render(conn, self.home))
        self._write([SYN_TAMPER])
        self.assertFalse(fact_index.note_legitimate_render(conn, self.home))
        conn.close()


SYN_REVIEW = "[project] Review added ZQX-MG-REVIEW."


class Phase3Tests(_Home):
    def _import_keep(self):
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        fact_index.run_file_check(conn, self.home, force=True)
        return conn

    def test_background_review_write_is_indexed_not_restored(self) -> None:
        conn = self._import_keep()
        conn.close()
        self._write([SYN_KEEP, SYN_REVIEW])
        before = self._log()
        self._init().post_tool_call_hook(
            tool_name="memory", result=json.dumps({"success": True})
        )
        conn = store.open_store(self.home)
        row = conn.execute(
            "SELECT source FROM facts WHERE text = ?", (SYN_REVIEW,)
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["source"], store.SOURCE_NOTIFY)
        follow = fact_index.run_file_check(conn, self.home, force=False)
        self.assertTrue(follow["skipped_hash_match"])
        added = self._log()[len(before):]
        self.assertNotIn(memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED, added)
        self.assertNotIn("source=file_check", added)
        self.assertNotIn("ZQX-MG-REVIEW", added)
        conn.close()

    def test_staged_and_other_tools_are_not_sealed(self) -> None:
        conn = self._import_keep()
        conn.close()
        self._write([SYN_KEEP, SYN_TAMPER])
        hook = self._init().post_tool_call_hook
        hook(tool_name="memory", result={"success": True, "staged": True})
        hook(tool_name="write_file", result={"success": True})
        conn = store.open_store(self.home)
        self.assertIsNone(
            conn.execute(
                "SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)
            ).fetchone()
        )
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(result["added"], 0)
        self.assertTrue(result["restored"])
        self.assertEqual((self.memories / "MEMORY.md").read_text(encoding="utf-8"), self._rendered(SYN_KEEP))
        conn.close()

    def test_hooked_write_then_post_tool_does_not_duplicate(self) -> None:
        conn = self._import_keep()
        n_before = conn.execute("SELECT COUNT(*) AS c FROM facts").fetchone()["c"]
        self._init().post_tool_call_hook(tool_name="memory", result={"success": True})
        n_after = conn.execute("SELECT COUNT(*) AS c FROM facts").fetchone()["c"]
        self.assertEqual(n_before, n_after)
        conn.close()

    def test_delegate_child_cannot_call_memory(self) -> None:
        from tools.delegate_tool_toolsets import DELEGATE_BLOCKED_TOOLS, _strip_blocked_tools

        self.assertIn("memory", DELEGATE_BLOCKED_TOOLS)
        self.assertNotIn(
            "memory", _strip_blocked_tools(["terminal", "file", "memory", "web"])
        )

    def test_background_review_fork_skips_the_provider_hook(self) -> None:
        from agent.background_review import _fork_init_kwargs
        from agent.inline_tool_executors import _memory

        fork = inspect.getsource(_fork_init_kwargs)
        self.assertIn('"skip_memory": True', fork)
        main = inspect.getsource(_memory)
        self.assertIn("notify_memory_tool_write", main)
        self.assertIn("_memory_manager", main)

    def test_forget_sweep_remove_uses_on_memory_write(self) -> None:
        conn = self._import_keep()
        provider = ZolaMemoryProvider()
        provider._conn = conn
        provider._hermes_home = self.home
        provider._current_user_message = ""
        text = SYN_KEEP
        fact_id = conn.execute(
            "SELECT id FROM facts WHERE text = ?", (text,)
        ).fetchone()["id"]
        seen = {}

        def fake_tool(**kwargs):
            seen["action"] = kwargs.get("action")
            self._write([])
            return json.dumps({"success": True})

        with mock.patch("tools.memory_tool.memory_tool", fake_tool), mock.patch(
            "tools.memory_tool.load_on_disk_store", return_value=object()
        ), mock.patch.object(
            forget,
            "_facts_naming",
            return_value=[{"id": fact_id, "target": "memory", "text": text}],
        ):
            result = forget._sweep_notebook(provider, "Quillora")
        self.assertEqual(seen.get("action"), "remove")
        self.assertEqual(result["removed"], 1)
        self.assertIsNone(
            conn.execute(
                "SELECT id FROM facts WHERE state = 'active' AND text = ?", (text,)
            ).fetchone()
        )
        follow = fact_index.run_file_check(conn, self.home, force=False)
        self.assertNotIn(SYN_KEEP, (self.memories / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertFalse(follow.get("restored"))
        conn.close()

    def test_approve_replay_is_sealed(self) -> None:
        import tools.memory_tool as memory_tool_mod

        conn = self._import_keep()
        conn.close()
        saved = memory_tool_mod.apply_memory_pending

        def fake(payload, memory_store):
            self._write([SYN_KEEP, SYN_REVIEW])
            return {"success": True}

        try:
            memory_tool_mod.apply_memory_pending = fake
            self._init().install_approval_seal()
            memory_tool_mod.apply_memory_pending({"action": "add"}, None)
        finally:
            memory_tool_mod.apply_memory_pending = saved
        conn = store.open_store(self.home)
        row = conn.execute(
            "SELECT source FROM facts WHERE text = ?", (SYN_REVIEW,)
        ).fetchone()
        self.assertEqual(row["source"], store.SOURCE_NOTIFY)
        follow = fact_index.run_file_check(conn, self.home, force=False)
        self.assertTrue(follow["skipped_hash_match"])
        conn.close()

    def test_reset_and_dashboard_do_not_call_the_hook(self) -> None:
        hermes = Path(r"C:\Users\test\Dev\hermes-agent")

        def _body(path: Path, name: str) -> str:
            text = path.read_text(encoding="utf-8")
            start = text.index(f"def {name}")
            rest = text[start + 1 :]
            nxt = rest.find("\ndef ")
            return text[start:] if nxt < 0 else text[start : start + 1 + nxt]

        reset_src = _body(hermes / "hermes_cli" / "main_agent_cmds.py", "_cmd_memory_reset")
        dash_src = _body(hermes / "hermes_cli" / "web_routers" / "ops.py", "reset_memory")
        self.assertIn("unlink", reset_src)
        self.assertNotIn("on_memory_write", reset_src)
        self.assertIn("unlink", dash_src)
        self.assertNotIn("on_memory_write", dash_src)
        from hermes_cli.memory_setup import memory_command

        setup_src = inspect.getsource(memory_command)
        self.assertNotIn("USER.md", setup_src)
        self.assertNotIn("MEMORY.md", setup_src)

    def test_write_then_crash_restores_and_notifies_once(self) -> None:
        conn = self._import_keep()
        # Hermes replaced the file. The process died before the seal.
        self._write([SYN_KEEP, SYN_TAMPER])
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertTrue(result["restored"])
        self.assertEqual((self.memories / "MEMORY.md").read_text(encoding="utf-8"), self._rendered(SYN_KEEP))
        self.assertNotIn("ZQX-MG-TAMPER", self._log())
        provider = ZolaMemoryProvider()
        provider._conn = conn
        provider._hermes_home = self.home
        registry.put("sid-crash", provider)
        self.assertIsNone(
            time_context.handle_pre_llm_call(
                provider, session_id="sid-crash", platform="cli"
            )
        )
        self.assertEqual(store.meta_get(conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertIsNone(
            time_context.handle_pre_llm_call(
                provider,
                session_id="sid-crash",
                platform="tui",
                parent_session_id="background-parent",
            )
        )
        self.assertEqual(store.meta_get(conn, store.META_NOTEBOOK_NOTICE), "1")
        brian = time_context.handle_pre_llm_call(
            provider, session_id="sid-crash", platform="tui"
        )
        self.assertIn(fact_index.NOTEBOOK_NOTICE, brian["context"])
        self.assertNotIn(SYN_TAMPER, brian["context"])
        self.assertEqual(store.meta_get(conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertFalse(
            fact_index.finish_notebook_notice(
                "sid-crash",
                completed=False,
                failed=True,
                interrupted=False,
                conn=conn,
            )
        )
        self.assertEqual(store.meta_get(conn, store.META_NOTEBOOK_NOTICE), "1")
        again = time_context.handle_pre_llm_call(
            provider, session_id="sid-crash", platform="tui"
        )
        self.assertIn(fact_index.NOTEBOOK_NOTICE, again["context"])
        self.assertTrue(
            fact_index.finish_notebook_notice(
                "sid-crash",
                completed=True,
                failed=False,
                interrupted=False,
                conn=conn,
            )
        )
        later = time_context.handle_pre_llm_call(
            provider, session_id="sid-crash", platform="tui"
        )
        self.assertNotIn(fact_index.NOTEBOOK_NOTICE, later["context"])
        conn.close()

    def test_preview_writes_nothing(self) -> None:
        conn = self._import_keep()
        self._write([SYN_KEEP, SYN_TAMPER])
        before_file = (self.memories / "MEMORY.md").read_bytes()
        before_meta = store.meta_get(conn, store.META_FILES_SHA256)
        before_log = self._log()
        before_count = conn.execute("SELECT COUNT(*) AS c FROM facts").fetchone()["c"]
        preview = fact_index.preview_notebook(conn, self.home)
        self.assertTrue(preview["would_restore"])
        self.assertEqual(preview["removed"], 1)
        self.assertEqual(preview["put_back"], 0)
        self.assertEqual(preview["file_entries"], 2)
        self.assertEqual(preview["index_entries"], 1)
        self.assertEqual((self.memories / "MEMORY.md").read_bytes(), before_file)
        self.assertEqual(store.meta_get(conn, store.META_FILES_SHA256), before_meta)
        self.assertEqual(self._log(), before_log)
        self.assertEqual(
            conn.execute("SELECT COUNT(*) AS c FROM facts").fetchone()["c"], before_count
        )
        matched = fact_index.preview_notebook(conn, self.home)
        self._write([SYN_KEEP])
        matched = fact_index.preview_notebook(conn, self.home)
        self.assertFalse(matched["would_restore"])
        self.assertEqual(matched["removed"], 0)
        self.assertEqual(matched["put_back"], 0)
        self.assertEqual(matched["file_entries"], matched["index_entries"])
        conn.close()

    def test_forget_all_does_not_reimport(self) -> None:
        conn = self._import_keep()
        fact_id = conn.execute("SELECT id FROM facts").fetchone()["id"]
        self.assertTrue(forget.erase_fact(conn, fact_id, reason="remove"))
        conn.execute("BEGIN IMMEDIATE")
        store.meta_set(conn, store.META_FILES_SHA256, "")
        conn.execute("COMMIT")
        self._write([SYN_TAMPER])
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(result["added"], 0)
        self.assertIsNone(
            conn.execute(
                "SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)
            ).fetchone()
        )
        self.assertNotIn(SYN_TAMPER, (self.memories / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertNotIn("ZQX-MG-TAMPER", self._log())
        conn.close()

    def test_rebuilt_store_does_not_adopt_the_notebook(self) -> None:
        conn = self._import_keep()
        self.assertTrue(store.notebook_seal_present(self.home))
        conn.close()
        db = self.home / "zola_memory" / "zola_memory.db"
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(db) + suffix)
            if path.exists():
                path.unlink()
        self._write([SYN_TAMPER])
        conn = store.open_store(self.home)
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(result["added"], 0)
        self.assertFalse(result["restored"])
        self.assertIsNone(
            conn.execute(
                "SELECT id FROM facts WHERE text = ?", (SYN_TAMPER,)
            ).fetchone()
        )
        self.assertIn(SYN_TAMPER, (self.memories / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertNotIn("ZQX-MG-TAMPER", self._log())
        again = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(again["added"], 0)
        self.assertEqual(self._log().count(memlog.LOG_EVENT_NOTEBOOK_UNEXPECTED), 1)
        conn.close()

    def test_unsealed_empty_store_still_imports(self) -> None:
        self.assertFalse(store.notebook_seal_present(self.home))
        conn = store.open_store(self.home)
        self._write([SYN_KEEP])
        result = fact_index.run_file_check(conn, self.home, force=True)
        self.assertEqual(result["added"], 1)
        row = conn.execute(
            "SELECT source FROM facts WHERE text = ?", (SYN_KEEP,)
        ).fetchone()
        self.assertEqual(row["source"], store.SOURCE_FILE_CHECK)
        conn.close()

    def test_reconcile_logs_the_exception_type_only(self) -> None:
        secret = "ZQX-SECRET-RECONCILE"
        mod = self._init()
        rel_store = importlib.import_module(".store", package=mod.__package__)
        # The loader's copy of the logger is not the one setUp resets.
        importlib.import_module(".log", package=mod.__package__).reset_log_handler_for_tests()

        def boom(*args, **kwargs):
            raise RuntimeError(secret)

        with mock.patch.object(rel_store, "open_store", boom):
            mod._reconcile_before_sessions()
        log = self._log()
        self.assertIn(memlog.LOG_EVENT_RECONCILE, log)
        self.assertIn("error_type=RuntimeError", log)
        self.assertNotIn(secret, log)


if __name__ == "__main__":
    unittest.main()
