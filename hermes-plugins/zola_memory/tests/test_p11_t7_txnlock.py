"""Two writers on one store connection. An open transaction stays inside one lock hold."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import consolidate
import forget
import identity
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save


class _StubResult:
    def __init__(self, parsed: Any) -> None:
        self.parsed = parsed


class _StubLLM:
    def __init__(self, parsed: Any) -> None:
        self.parsed = parsed

    def complete_structured(self, **kwargs: Any) -> _StubResult:
        del kwargs
        return _StubResult(self.parsed)


class TxnLockTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7txn_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_erase_failure_hook(None)
        consolidate.reset_for_tests()
        consolidate.set_background_enabled_for_tests(False)
        forget.set_client_origin_override_for_tests(True)
        after_save.set_model_for_tests(lambda message, previous: {"proposals": []})
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        self.provider = ZolaMemoryProvider()
        self.provider.initialize(
            "sess-ep", hermes_home=str(self.home), platform="tui", parent_session_id=""
        )
        self.provider.llm_available = True

    def tearDown(self) -> None:
        try:
            self.provider.shutdown()
        except Exception:
            pass
        after_save.set_model_for_tests(None)
        after_save.reset_for_tests()
        forget.set_client_origin_override_for_tests(None)
        forget.set_erase_failure_hook(None)
        consolidate.reset_for_tests()
        consolidate.set_llm_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _wait_after_save(self) -> None:
        deadline = time.time() + 2
        while time.time() < deadline and self.provider._conn is not None:
            with store.locked(self.provider._conn):
                pending_jobs = self.provider._conn.execute(
                    "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
                ).fetchone()[0]
            if pending_jobs == 0:
                return
            time.sleep(0.02)
        self.fail("after-save stayed pending")

    def _episode_stub(self, pending_id: str) -> _StubLLM:
        return _StubLLM(
            {
                "episodes": [
                    {
                        "summary": "The Alpine Quill crate went to the shop.",
                        "significance": "decision",
                        "entities": [
                            {
                                "name": "Alpine Quill",
                                "kind": "project",
                                "id": None,
                                "alias": None,
                            }
                        ],
                        "fact_refs": [],
                        "source_turn_range": {
                            "start_pending_id": pending_id,
                            "end_pending_id": pending_id,
                        },
                        "event_time": None,
                        "event_time_basis": "stated",
                        "event_time_evidence": "yesterday",
                        "open_items": [],
                    }
                ]
            }
        )

    def test_held_open_transaction_lets_the_other_writer_wait(self) -> None:
        """Hold one writer inside its open transaction, then start consolidation."""
        user = "I took the Alpine Quill crate to the shop yesterday."
        self.provider.sync_turn(
            user,
            "ok",
            session_id="sess-ep",
            messages=[
                {"role": "user", "content": user, "timestamp": "2026-10-05T07:50:37-07:00"},
                {"role": "assistant", "content": "ok", "timestamp": "2026-10-05T07:50:37-07:00"},
            ],
        )
        self._wait_after_save()
        with store.locked(self.provider._conn):
            pending_id = self.provider._conn.execute(
                "SELECT id FROM pending_turns"
            ).fetchone()["id"]
            self.provider._conn.execute(
                "UPDATE pending_turns SET user_time = ?", ("not-a-timestamp",)
            )
            self.provider._conn.commit()
        consolidate.set_llm_for_tests(self._episode_stub(pending_id))

        entered = threading.Event()
        release = threading.Event()
        errors: List[BaseException] = []
        nested: List[str] = []
        held_open = {"value": False}
        consolidate_result: Dict[str, Optional[bool]] = {"ok": None}

        def note(exc: BaseException) -> None:
            errors.append(exc)
            if "transaction within a transaction" in str(exc):
                nested.append(str(exc))

        def holder() -> None:
            try:
                with store.locked(self.provider._conn):
                    identity.propose_entity(self.provider._conn, "Cedar Project", "project")
                    held_open["value"] = bool(self.provider._conn.in_transaction)
                    entered.set()
                    if not release.wait(10):
                        raise TimeoutError("held writer was not released")
            except BaseException as exc:  # noqa: BLE001
                note(exc)
                entered.set()

        def other() -> None:
            try:
                consolidate_result["ok"] = bool(
                    consolidate.run_consolidation(self.provider, "test")
                )
            except BaseException as exc:  # noqa: BLE001
                note(exc)

        holder_thread = threading.Thread(target=holder, name="txn-holder")
        other_thread = threading.Thread(target=other, name="txn-other")
        holder_thread.start()
        self.assertTrue(entered.wait(10), "held writer never opened its transaction")
        self.assertTrue(held_open["value"], "held writer did not keep its transaction open")
        other_thread.start()
        deadline = time.perf_counter() + 0.3
        while time.perf_counter() < deadline and other_thread.is_alive() and not nested:
            time.sleep(0.01)
        self.assertEqual(nested, [])
        self.assertTrue(
            other_thread.is_alive() or consolidate_result["ok"] is True,
            "the other writer neither waited nor finished",
        )
        release.set()
        holder_thread.join(10)
        other_thread.join(10)
        self.assertFalse(holder_thread.is_alive(), "held writer hung")
        self.assertFalse(other_thread.is_alive(), "other writer hung")
        self.assertEqual(nested, [])
        self.assertEqual(errors, [])
        self.assertTrue(consolidate_result["ok"], "consolidation returned false")
        with store.locked(self.provider._conn):
            self.assertFalse(self.provider._conn.in_transaction)
            entity = self.provider._conn.execute(
                "SELECT id FROM entities WHERE name = ?", ("Cedar Project",)
            ).fetchone()
            episode = self.provider._conn.execute(
                "SELECT event_time_basis FROM episodes"
            ).fetchone()
            pending = self.provider._conn.execute(
                "SELECT COUNT(*) FROM pending_turns"
            ).fetchone()[0]
        self.assertIsNotNone(entity)
        self.assertIsNotNone(episode)
        self.assertEqual(episode["event_time_basis"], "unknown")
        self.assertEqual(pending, 0)

    def test_outer_hold_exception_rolls_back_its_writes(self) -> None:
        """An exception in the outermost hold rolls back that hold's transaction."""
        marker = "txnlock-rollback-marker"
        conn = self.provider._conn
        with store.locked(conn):
            before = conn.execute(
                "SELECT value FROM meta WHERE key = ?", (marker,)
            ).fetchone()
            self.assertFalse(conn.in_transaction)
        self.assertIsNone(before)

        with self.assertRaises(RuntimeError):
            with store.locked(conn):
                conn.execute(
                    "INSERT INTO meta (key, value) VALUES (?, ?)",
                    (marker, "written"),
                )
                self.assertTrue(conn.in_transaction)
                raise RuntimeError("outer hold failed")

        self.assertFalse(conn.in_transaction)
        with store.locked(conn):
            after = conn.execute(
                "SELECT value FROM meta WHERE key = ?", (marker,)
            ).fetchone()
            self.assertFalse(conn.in_transaction)
        self.assertIsNone(after)
