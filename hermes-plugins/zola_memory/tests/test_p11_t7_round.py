"""Briefing, lineage, taint-before-provider, and a sender hash kept off the result."""

from __future__ import annotations

import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import importlib.util

import command_forward
import log as memlog
import origin
import proactive_store
import store
import surface
import taint

_wslog_spec = importlib.util.spec_from_file_location("workspace_log", _WORKSPACE / "log.py")
wslog = importlib.util.module_from_spec(_wslog_spec)
_wslog_spec.loader.exec_module(wslog)
from world import fingerprints, outside
from world import claim_writer

NOW = datetime(2026, 6, 2, tzinfo=timezone.utc)
PAGE = "The ferry schedule says the early boat leaves at seven."
LATER = "The late boat leaves at nine from the south dock."
_TAINT = "hermes_plugins.zola_workspace.taint"


class BriefingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7brief_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        fingerprints.set_capture_home(self.home)
        self.path = self.home / "proactive" / "proactive.db"
        proactive_store.set_db_path_for_tests(self.path)
        taint.set_store_path_for_tests(self.home / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _session: "root-1")
        surface.reset_for_tests()
        surface.set_enabled_for_tests(True)
        surface.set_now_for_tests(datetime(2026, 6, 1, tzinfo=timezone.utc))
        self._previous = sys.modules.get(_TAINT)
        sys.modules[_TAINT] = taint
        self.pconn = proactive_store.connect(self.path, retry=False)

    def tearDown(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        surface.reset_for_tests()
        try:
            import turn_context
            turn_context.clear_all_for_tests()
        except Exception:
            pass
        try:
            origin.clear_for_tests()
        except Exception:
            pass
        taint.reset_store_path_for_tests()
        taint.set_lineage_root_fn_for_tests(None)
        proactive_store.set_db_path_for_tests(None)
        if self._previous is None:
            sys.modules.pop(_TAINT, None)
        else:
            sys.modules[_TAINT] = self._previous
        try:
            self.pconn.close()
        except Exception:
            pass
        try:
            self.conn.close()
        except Exception:
            pass
        wslog.reset_log_handler_for_tests()
        memlog.close_file_handler()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def test_a_briefing_the_owner_recorded_stays_present(self) -> None:
        import turn_context

        when = datetime(2026, 6, 1, tzinfo=timezone.utc)
        planted = proactive_store.insert_item(
            self.pconn,
            source="gmail",
            message_id="m-brief",
            thread_id="thread-1",
            subject="The ferry",
            body=PAGE,
            now=when,
        )
        self.assertTrue(planted["ok"], planted)
        item_id = planted["id"]
        claimed = proactive_store.claim_rank(self.pconn, item_id, now=when)
        self.assertTrue(claimed["ok"], claimed)
        done = proactive_store.complete_rank(
            self.pconn, item_id, claimed["attempt_id"], label="important", gist=PAGE, now=when,
        )
        self.assertTrue(done["ok"], done)
        turn_context.record_pre_llm_call(
            turn_id="turn-1", session_id="s-brief", task_id="task-1", platform="tui",
            parent_session_id="", user_message="Morning",
        )
        origin.grant_turn_for_tests("turn-1", "Morning")
        block = surface.pre_llm_call_hook(
            turn_id="turn-1", session_id="s-brief", task_id="task-1", user_message="Morning",
        )
        self.assertIsNotNone(block)
        self.assertIn(PAGE, block)
        cover = fingerprints.coverage(
            self.conn, "s-brief", tainted=True, now=NOW, lineage_key="root-1",
        )
        self.assertEqual(cover, "present")
        self.assertIsNotNone(
            fingerprints.matching_item(self.conn, "s-brief", PAGE, NOW, "root-1")
        )


class LineageTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7lin_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        taint.set_store_path_for_tests(self.home / "taint.sqlite")
        self._fail = True

        def lineage(session_id):
            if self._fail and session_id == "parent":
                raise taint.LineageLookupError("down")
            if session_id == "child":
                return "parent"
            return session_id

        taint.set_lineage_root_fn_for_tests(lineage)
        self._previous = sys.modules.get(_TAINT)
        self._bare = sys.modules.pop("taint", None)
        sys.modules[_TAINT] = taint

    def tearDown(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
        taint.reset_store_path_for_tests()
        taint.set_lineage_root_fn_for_tests(None)
        if self._previous is None:
            sys.modules.pop(_TAINT, None)
        else:
            sys.modules[_TAINT] = self._previous
        if self._bare is not None:
            sys.modules["taint"] = self._bare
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

    def test_a_failed_lineage_still_reaches_the_child(self) -> None:
        outside.before_tool(
            tool_name="web_extract", session_id="parent", tool_call_id="page", args={}
        )
        outside.after_tool(
            tool_name="web_extract", session_id="parent", tool_call_id="page", result=PAGE
        )
        self._fail = False
        outside.before_tool(
            tool_name="web_extract", session_id="child", tool_call_id="later", args={}
        )
        outside.after_tool(
            tool_name="web_extract", session_id="child", tool_call_id="later", result=LATER
        )
        cover = fingerprints.coverage(
            self.conn, "child", tainted=True, now=NOW, lineage_key="parent",
        )
        try:
            hit = fingerprints.matching_item(self.conn, "child", PAGE, NOW, "parent")
        except fingerprints.LookupFailed:
            hit = None
        if cover == "present":
            self.assertIsNotNone(hit)
        else:
            self.assertEqual(cover, "unknown")


class PreToolTests(unittest.TestCase):
    def test_web_search_is_marked_without_a_memory_provider(self) -> None:
        marked = []

        def mark_tainted(session_id, task_id=None):
            marked.append(session_id)

        fake = types.ModuleType(_TAINT)
        fake.mark_tainted = mark_tainted
        fake.is_tainted = lambda *args, **kwargs: False
        fake.lineage_root = lambda session_id: session_id
        previous = sys.modules.get(_TAINT)
        bare = sys.modules.pop("taint", None)
        sys.modules[_TAINT] = fake
        try:
            result = command_forward.forward_pre_tool(
                tool_name="web_search", session_id="s-live", task_id="task", args={}
            )
            self.assertIsNone(result)
            self.assertEqual(marked, ["s-live"])

            def boom(session_id, task_id=None):
                raise RuntimeError("taint down")

            fake.mark_tainted = boom
            blocked = command_forward.forward_pre_tool(
                tool_name="web_search", session_id="s-live", task_id="task", args={}
            )
            self.assertEqual(blocked["action"], "block")
        finally:
            if previous is None:
                sys.modules.pop(_TAINT, None)
            else:
                sys.modules[_TAINT] = previous
            if bare is not None:
                sys.modules["taint"] = bare


class SenderChannelTests(unittest.TestCase):
    def test_the_number_hash_is_not_in_the_tool_result(self) -> None:
        import phone_ids
        import phone_tools

        number = "+15551239999"
        shaped = phone_tools._shape_message(
            {
                "direction": "in",
                "received_at_ms": 1780272000000,
                "kind": "sms",
                "device_id": "dev",
                "provider_id": "prov",
                "body": PAGE,
                "is_group": 0,
                "sender_hash": phone_ids.hash(number),
            },
            "Kessa",
        )
        self.assertNotIn("sender_hash", shaped)
        self.assertNotIn(phone_ids.hash(number), repr(shaped))
        self.assertEqual(phone_tools.sender_hash_for(shaped["id"]), phone_ids.hash(number))


class ForgetTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7forget_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)

    def tearDown(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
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

    def test_a_forgotten_email_does_not_come_back_as_his(self) -> None:
        import forget

        fingerprints.capture(self.conn, "s-mail", "email", "mail-1", "-", PAGE, NOW, lineage_key="root-1")
        fingerprints.capture(self.conn, "s-child", "email", "mail-1", "-", PAGE, NOW, lineage_key="root-1")
        forget._forget_source(self.conn, "mail-1")
        left = self.conn.execute(
            "SELECT item_id, sender_hash, message_date, state, length(signature_blob) "
            "FROM fingerprint_seen WHERE channel = 'email'"
        ).fetchall()
        self.assertTrue(left)
        for row in left:
            self.assertTrue(str(row["item_id"]).startswith("forgotten:"))
            self.assertEqual(row["sender_hash"], "-")
            self.assertEqual(row["message_date"], "")
            self.assertEqual(row["state"], "forgotten")
            self.assertGreater(row[4], 0)
        cover = fingerprints.coverage(self.conn, "s-child", tainted=True, now=NOW, lineage_key="root-1")
        detail = list(self.conn.execute(
            "SELECT channel, state, key_id, lineage_key FROM fingerprint_seen"
        ))
        self.assertEqual(cover, "none", detail)
        quoted = claim_writer.decide_stored(
            self.conn, "s-child", PAGE, coverage=cover, now=NOW, lineage_key="root-1",
        )
        self.assertEqual(quoted["label"], "not_speaker")
        self.assertEqual(quoted["reason"], "forgotten")
        own = claim_writer.decide_stored(
            self.conn, "s-child", "My oil change is due in March", coverage=cover,
            now=NOW, lineage_key="root-1",
        )
        self.assertEqual(own["label"], "speaker")


if __name__ == "__main__":
    unittest.main()
