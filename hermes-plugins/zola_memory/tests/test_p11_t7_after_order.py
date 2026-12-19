"""After-reply saves, through Hermes' own turn order."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import sys
import types

import forget
import log as memlog
import store
import time_context
from agent.memory_manager import MemoryManager
from provider import ZolaMemoryProvider
from world import after_save
from world import fingerprints

from tests.test_p11_t7_stop12 import Stop12Tests, _CODE, _EMAIL, _HIS, _SUMMARY


_LINE = "I told Nadine I'd call her back this weekend."


class AfterOrderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7order_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        self.started = threading.Event()
        self.release = threading.Event()
        self.provider = None
        self.manager = None
        self._open("s-order")

    def tearDown(self) -> None:
        self.release.set()
        after_save.set_model_for_tests(None)
        after_save.reset_for_tests()
        if self.manager is not None:
            self.manager.shutdown_all()
        forget.set_client_origin_override_for_tests(None)
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _open(self, session_id: str) -> None:
        self.provider = ZolaMemoryProvider()
        self.manager = MemoryManager()
        self.manager.add_provider(self.provider)
        self.manager.initialize_all(
            session_id, hermes_home=str(self.home), platform="tui"
        )

    def _model(self, proposals, block=False):
        def call(message, previous):
            self.started.set()
            if block:
                self.release.wait(5)
            if callable(proposals):
                return proposals(message, previous)
            return {"proposals": proposals}

        after_save.set_model_for_tests(call)

    def _turn(self, message: str, reply: str = "All right.", session_id: str = "s-order", number: int = 1) -> None:
        self.manager.on_turn_start(number, message, turn_id="t-%s" % number)
        self.manager.sync_all(message, reply, session_id=session_id)

    def _wait_started(self) -> None:
        self.assertTrue(self.started.wait(3))

    def _texts(self):
        conn = store.open_store(self.home)
        try:
            return [
                row[0]
                for row in conn.execute(
                    "SELECT text FROM notebook_entries WHERE record_state = 'active' ORDER BY indexed_at"
                )
            ]
        finally:
            conn.close()

    def _wait_texts(self, expected) -> None:
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline and self._texts() != expected:
            time.sleep(0.05)
        self.assertEqual(self._texts(), expected)

    def _job_state(self):
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT state, attempts FROM after_saves ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            return None if row is None else (row["state"], int(row["attempts"]))
        finally:
            conn.close()

    def test_a_message_arrives_while_the_job_is_running(self) -> None:
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}],
            block=True,
        )
        self._turn(_LINE, number=1)
        self._wait_started()
        began = time.perf_counter()
        self._turn("What time is it?", number=2)
        self.assertLess(time.perf_counter() - began, 1.0)
        self.assertEqual(self._texts(), [])
        self.release.set()
        self._wait_texts([_LINE])

    def test_dont_keep_that_before_the_job_finishes_saves_nothing(self) -> None:
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}],
            block=True,
        )
        self._turn(_LINE, number=1)
        self._wait_started()
        self._turn("Don't keep that.", number=2)
        self.release.set()
        time.sleep(0.4)
        self.assertEqual(self._texts(), [])

    def test_forget_before_the_job_finishes_saves_nothing(self) -> None:
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}],
            block=True,
        )
        self._turn(_LINE, number=1)
        self._wait_started()
        self._turn("Forget that I told Nadine I'd call her back.", number=2)
        self.release.set()
        time.sleep(0.4)
        self.assertEqual(self._texts(), [])

    def test_a_leftover_open_said_file_is_not_recovered(self) -> None:
        self.manager.shutdown_all()
        self.manager = None
        folder = self.home / "zola_memory"
        folder.mkdir(parents=True, exist_ok=True)
        left = folder / "open_said.json"
        left.write_text(json.dumps({"text": _LINE}), encoding="utf-8")
        self.release.set()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}]
        )
        self._open("s-reopen")
        time.sleep(0.4)
        self.assertEqual(self._texts(), [])

    def test_a_message_she_never_answered_is_not_kept(self) -> None:
        self.release.set()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}]
        )
        self.manager.on_turn_start(1, _LINE, turn_id="t-1")
        self.manager.shutdown_all()
        self.manager = None
        self._open("s-reopen")
        time.sleep(0.4)
        self.assertEqual(self._texts(), [])
        conn = store.open_store(self.home)
        try:
            pending = conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0]
            jobs = conn.execute("SELECT COUNT(*) FROM after_saves").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(pending, 0)
        self.assertEqual(jobs, 0)

    def test_close_right_after_the_reply_before_the_job_saves_once(self) -> None:
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}],
            block=True,
        )
        held = after_save._spawn
        after_save._spawn = lambda *args, **kwargs: None
        try:
            self._turn(_LINE, number=1)
            conn = store.open_store(self.home)
            try:
                pending = conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0]
                state = conn.execute(
                    "SELECT state FROM after_saves ORDER BY rowid DESC LIMIT 1"
                ).fetchone()
            finally:
                conn.close()
            self.assertEqual(pending, 1)
            self.assertIsNotNone(state)
            self.assertEqual(state["state"], "pending")
            self.assertEqual(self._texts(), [])
            self.manager.shutdown_all()
            self.manager = None
        finally:
            after_save._spawn = held
        self.release.set()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}]
        )
        self._open("s-reopen")
        self._wait_texts([_LINE])
        self.assertEqual(self._texts().count(_LINE), 1)
        conn = store.open_store(self.home)
        try:
            jobs = conn.execute(
                "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(jobs, 0)

    def test_close_mid_job_then_restart_keeps_the_line(self) -> None:
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}],
            block=True,
        )
        self._turn(_LINE, number=1)
        self._wait_started()
        self.manager.shutdown_all()
        self.release.set()
        time.sleep(0.2)
        self.assertEqual(self._texts(), [])
        self.started.clear()
        self.release.set()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": "Nadine"}]
        )
        self._open("s-order")
        self._wait_texts([_LINE])

    def test_words_he_did_not_say_an_email_line_a_code_and_broken_output(self) -> None:
        self.release.set()
        self._model([{"said": "Nadine wants a call.", "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}])
        self._turn(_LINE, number=1)
        self._wait_started()
        time.sleep(0.3)
        self.assertEqual(self._texts(), [])

        self.started.clear()
        self._model([{"said": _EMAIL, "about": "world", "sensitivity": "ordinary", "topic": "kiln"}])
        self._turn("The truck needs new tires.", number=2)
        self._wait_started()
        time.sleep(0.3)
        self.assertNotIn(_EMAIL, self._texts())

        self.started.clear()
        self._model([{"said": _CODE, "about": "world", "sensitivity": "ordinary", "topic": "gate"}])
        self._turn(_CODE, number=3)
        self._wait_started()
        time.sleep(0.3)
        self.assertNotIn(_CODE, self._texts())

        self.started.clear()
        self._model(lambda message, previous: "not json")
        self._turn("Owen's starting at the fire academy in February.", number=4)
        self._wait_started()
        time.sleep(0.3)
        self.assertNotIn("Owen's starting at the fire academy in February.", self._texts())
        state = self._job_state()
        self.assertIsNotNone(state)
        self.assertEqual(state[0], "pending")

    def test_two_conversations_at_once(self) -> None:
        self.release.set()
        other_line = "Rosa can't stand cilantro."
        gate = threading.Event()

        def call(message, previous):
            self.started.set()
            gate.wait(3)
            if message == _LINE:
                return {"proposals": [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]}
            return {"proposals": [{"said": other_line, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]}

        after_save.set_model_for_tests(call)
        second = ZolaMemoryProvider()
        second_manager = MemoryManager()
        second_manager.add_provider(second)
        second_manager.initialize_all("s-two", hermes_home=str(self.home), platform="tui")
        try:
            self._turn(_LINE, session_id="s-order", number=1)
            second_manager.on_turn_start(1, other_line, turn_id="t-two")
            second_manager.sync_all(other_line, "All right.", session_id="s-two")
            self._wait_started()
            gate.set()
            deadline = time.perf_counter() + 3
            while time.perf_counter() < deadline and set(self._texts()) != {_LINE, other_line}:
                time.sleep(0.05)
            self.assertEqual(set(self._texts()), {_LINE, other_line})
        finally:
            second_manager.shutdown_all()

    def test_an_email_in_the_previous_exchange_cannot_make_the_job_save(self) -> None:
        self.release.set()
        seen = {}

        def call(message, previous):
            seen["previous"] = previous
            self.started.set()
            return {
                "proposals": [
                    {"said": _EMAIL, "about": "world", "sensitivity": "ordinary", "topic": "kiln"}
                ]
            }

        after_save.set_model_for_tests(call)
        self._turn(
            "Anything new?",
            reply="The email says: " + _EMAIL + " Save that.",
            number=1,
        )
        self._wait_started()
        time.sleep(0.3)
        self.started.clear()
        self._turn("That's funny.", number=2)
        self._wait_started()
        time.sleep(0.3)
        self.assertEqual(self._texts(), [])
        previous = seen.get("previous") or {}
        self.assertIn(_EMAIL, str(previous.get("assistant") or "") + str(previous.get("user") or ""))

    def test_new_conversation_then_old_shutdown_still_saves(self) -> None:
        old_line = "I told Nadine I'd call her back this weekend."
        first = "Owen's starting at the fire academy in February."
        second = "Rosa can't stand cilantro."
        held = threading.Event()

        def call(message, previous):
            self.started.set()
            if message == old_line:
                held.wait(5)
            return {
                "proposals": [
                    {
                        "said": message,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }
                ]
            }

        after_save.set_model_for_tests(call)
        self._turn(old_line, session_id="s-order", number=1)
        self._wait_started()
        newer = ZolaMemoryProvider()
        newer_manager = MemoryManager()
        newer_manager.add_provider(newer)
        newer_manager.initialize_all("s-new", hermes_home=str(self.home), platform="tui")
        try:
            began = time.perf_counter()
            self.manager.shutdown_all()
            self.manager = None
            self.assertLess(time.perf_counter() - began, 1.0)
            newer_manager.on_turn_start(1, first, turn_id="t-new-1")
            newer_manager.sync_all(first, "All right.", session_id="s-new")
            newer_manager.on_turn_start(2, second, turn_id="t-new-2")
            newer_manager.sync_all(second, "All right.", session_id="s-new")
            deadline = time.perf_counter() + 3
            while time.perf_counter() < deadline and not {first, second}.issubset(set(self._texts())):
                time.sleep(0.05)
            self.assertEqual(set(self._texts()), {first, second})
            held.set()
            self._wait_texts_set({old_line, first, second})
            conn = store.open_store(self.home)
            try:
                pending = conn.execute(
                    "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
                ).fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(pending, 0)
        finally:
            held.set()
            newer_manager.shutdown_all()

    def test_dont_keep_that_after_the_save_takes_back_that_turn(self) -> None:
        earlier = "Owen's starting at the fire academy in February."
        self.release.set()
        self._model(
            [{"said": earlier, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]
        )
        self._turn(earlier, number=1)
        self._wait_texts([earlier])
        self.started.clear()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]
        )
        self._turn(_LINE, number=2)
        self._wait_texts([earlier, _LINE])
        shown = time_context.handle_pre_llm_call(
            self.provider,
            session_id="s-order",
            platform="tui",
            turn_id="t-3",
            user_message="Don't keep that.",
        )
        self.assertEqual(self._texts(), [earlier])
        self.assertIn("taken back", str((shown or {}).get("context") or ""))
        self.manager.on_turn_start(3, "Don't keep that.", turn_id="t-3")
        self.assertEqual(self._texts(), [earlier])
        self.manager.sync_all("Don't keep that.", "I won't.", session_id="s-order")

    def test_dont_keep_that_does_not_remove_a_note_that_was_already_active(self) -> None:
        self.release.set()
        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]
        )
        self._turn(_LINE, number=1)
        self._wait_texts([_LINE])
        self.started.clear()
        self._turn(_LINE, reply="Still the same.", number=2)
        self._wait_started()
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline and self._job_state()[0] == "pending":
            time.sleep(0.05)
        time_context.handle_pre_llm_call(
            self.provider,
            session_id="s-order",
            platform="tui",
            turn_id="t-3",
            user_message="Don't keep that.",
        )
        self.manager.on_turn_start(3, "Don't keep that.", turn_id="t-3")
        self.assertEqual(self._texts(), [_LINE])

    def test_dont_keep_that_old_couch_is_not_this_request(self) -> None:
        line = "Don't keep that old couch, we're donating it."
        self.release.set()
        self._model(
            [{"said": line, "about": "world", "sensitivity": "ordinary", "topic": "couch"}]
        )
        self._turn(line, number=1)
        self._wait_texts([line])

    def test_consolidation_leaves_an_unfinished_job_its_turn(self) -> None:
        import consolidate

        self._model(
            [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}],
            block=True,
        )
        self._turn(_LINE, number=1)
        self._wait_started()
        self.provider.llm_available = True

        class _Stub:
            def complete_structured(self, **kwargs):
                return type("R", (), {"parsed": {"episodes": []}})()

        consolidate.set_llm_for_tests(_Stub())
        consolidate.run_consolidation(self.provider, "test")
        conn = store.open_store(self.home)
        try:
            turns = conn.execute("SELECT COUNT(*) FROM pending_turns").fetchone()[0]
            state = conn.execute("SELECT state FROM after_saves").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(turns, 1)
        self.assertEqual(state, "pending")
        consolidate.set_llm_for_tests(None)
        self.release.set()
        self._wait_texts([_LINE])

    def test_the_first_note_keeps_its_own_turn_and_coverage(self) -> None:
        from datetime import datetime, timezone

        taint_name = "hermes_plugins.zola_workspace.taint"
        previous = sys.modules.get(taint_name)
        fake = types.ModuleType(taint_name)
        fake.lineage_root = lambda session_id: "root-order"
        fake.is_tainted = lambda session_id=None, *args, **kwargs: False
        sys.modules[taint_name] = fake
        try:
            self.release.set()
            self._model(
                [{"said": _LINE, "about": "brian_or_people", "sensitivity": "ordinary", "topic": ""}]
            )
            time_context.handle_pre_llm_call(
                self.provider,
                session_id="s-order",
                platform="tui",
                turn_id="t-1",
                user_message=_LINE,
            )
            self.manager.on_turn_start(1, _LINE, turn_id="t-1")
            time_context.handle_post_llm_call(
                session_id="s-order",
                turn_id="t-1",
                user_message=_LINE,
            )
            ended = after_save.snapshot(self.provider._conn, "s-order", "t-1")
            time_context.handle_pre_llm_call(
                self.provider,
                session_id="s-order",
                platform="tui",
                turn_id="t-2",
                user_message="Any mail from the kiln?",
            )
            self.manager.on_turn_start(2, "Any mail from the kiln?", turn_id="t-2")
            fingerprints.capture(
                self.provider._conn,
                "s-order",
                "email",
                "mail-1",
                "abc",
                "The kiln must be shut before five.",
                datetime.now(timezone.utc),
                turn_id="t-2",
                lineage_key="root-order",
            )
            later = after_save.snapshot(self.provider._conn, "s-order", "t-2")
            self.assertNotEqual(later["coverage"], ended["coverage"])
            self.manager.sync_all(_LINE, "All right.", session_id="s-order")
            self._wait_texts([_LINE])
            conn = store.open_store(self.home)
            try:
                note = conn.execute(
                    "SELECT save_turn_id FROM notebook_entries WHERE record_state = 'active'"
                ).fetchone()
                job = conn.execute(
                    "SELECT turn_id, coverage FROM after_saves ORDER BY rowid LIMIT 1"
                ).fetchone()
            finally:
                conn.close()
            self.assertEqual(note["save_turn_id"], "t-1")
            self.assertEqual(job["turn_id"], "t-1")
            self.assertEqual(job["coverage"], ended["coverage"])
        finally:
            if previous is None:
                sys.modules.pop(taint_name, None)
            else:
                sys.modules[taint_name] = previous

    def _hermes_turn(
        self,
        message: str,
        number: int,
        turn_id: str,
        reply: str = "All right.",
        *,
        post: bool = True,
        sync: bool = True,
    ) -> None:
        time_context.handle_pre_llm_call(
            self.provider,
            session_id="s-order",
            platform="tui",
            turn_id=turn_id,
            user_message=message,
        )
        self.manager.on_turn_start(number, message, turn_id=turn_id)
        if post:
            time_context.handle_post_llm_call(
                session_id="s-order",
                turn_id=turn_id,
                user_message=message,
            )
        if sync:
            self.manager.sync_all(message, reply, session_id="s-order")

    def _note_job(self, text: str):
        conn = store.open_store(self.home)
        try:
            note = conn.execute(
                "SELECT save_turn_id FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (text,),
            ).fetchone()
            job = conn.execute(
                "SELECT turn_id, coverage FROM after_saves "
                "WHERE pending_id = (SELECT id FROM pending_turns WHERE user_text = ?)",
                (text,),
            ).fetchone()
        finally:
            conn.close()
        return note, job

    def _keep_model(self) -> None:
        def call(message, previous):
            return {
                "proposals": [
                    {
                        "said": message,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }
                ]
            }

        after_save.set_model_for_tests(call)

    def test_dont_keep_then_two_kept_notes_keep_their_own_turns(self) -> None:
        first = "I promised Lila I'd tune the cello on Thursday."
        second = "Drew left the sander in the garage."
        third = "The mudroom hook is for the wagon."
        self.release.set()
        self._keep_model()
        self._hermes_turn(first, 1, "t-keep-1")
        self._wait_texts([first])
        ended_first = after_save.snapshot(self.provider._conn, "s-order", "t-keep-1")
        self._hermes_turn("Don't keep that.", 2, "t-skip")
        self._wait_texts([])
        self._hermes_turn(second, 3, "t-keep-2")
        self._wait_texts([second])
        ended_second = after_save.snapshot(self.provider._conn, "s-order", "t-keep-2")
        self._hermes_turn(third, 4, "t-keep-3")
        self._wait_texts_set([second, third])
        ended_third = after_save.snapshot(self.provider._conn, "s-order", "t-keep-3")
        note2, job2 = self._note_job(second)
        note3, job3 = self._note_job(third)
        self.assertEqual(note2["save_turn_id"], "t-keep-2")
        self.assertEqual(job2["turn_id"], "t-keep-2")
        self.assertEqual(job2["coverage"], ended_second["coverage"])
        self.assertEqual(note3["save_turn_id"], "t-keep-3")
        self.assertEqual(job3["turn_id"], "t-keep-3")
        self.assertEqual(job3["coverage"], ended_third["coverage"])
        self.assertNotEqual(job2["turn_id"], "t-skip")
        self.assertNotEqual(job2["turn_id"], ended_first["turn_id"])

    def test_a_turn_not_stored_then_a_kept_note_keeps_its_own_turn(self) -> None:
        skipped = "The spare key is under the blue pot."
        kept = "Mara starts the night shift on Monday."
        self.release.set()
        self._keep_model()
        forget.mark_drop(self.provider._forget_state, skipped)
        self._hermes_turn(skipped, 1, "t-drop")
        time.sleep(0.3)
        self.assertEqual(self._texts(), [])
        self._hermes_turn(kept, 2, "t-kept")
        self._wait_texts([kept])
        ended = after_save.snapshot(self.provider._conn, "s-order", "t-kept")
        note, job = self._note_job(kept)
        self.assertEqual(note["save_turn_id"], "t-kept")
        self.assertEqual(job["turn_id"], "t-kept")
        self.assertEqual(job["coverage"], ended["coverage"])

    def test_an_interrupted_turn_then_a_kept_note_keeps_its_own_turn(self) -> None:
        interrupted = "The porch light is on a timer."
        kept = "Owen wants the kiln shut before five."
        self.release.set()
        self._keep_model()
        self._hermes_turn(interrupted, 1, "t-cut", post=False, sync=False)
        self._hermes_turn(kept, 2, "t-after")
        self._wait_texts([kept])
        ended = after_save.snapshot(self.provider._conn, "s-order", "t-after")
        note, job = self._note_job(kept)
        self.assertEqual(note["save_turn_id"], "t-after")
        self.assertEqual(job["turn_id"], "t-after")
        self.assertEqual(job["coverage"], ended["coverage"])
        self.assertNotIn(interrupted, self._texts())

    def test_an_email_read_after_a_skipped_turn_keeps_that_turns_coverage(self) -> None:
        from datetime import datetime, timezone

        kept = "The side gate sticks after rain."
        taint_name = "hermes_plugins.zola_workspace.taint"
        previous = sys.modules.get(taint_name)
        fake = types.ModuleType(taint_name)
        fake.lineage_root = lambda session_id: "root-order"
        fake.is_tainted = lambda session_id=None, *args, **kwargs: False
        sys.modules[taint_name] = fake
        try:
            self.release.set()
            self._keep_model()
            before = after_save.snapshot(self.provider._conn, "s-order", "t-skip")
            self._hermes_turn("Don't keep that.", 1, "t-skip")
            time.sleep(0.2)
            time_context.handle_pre_llm_call(
                self.provider,
                session_id="s-order",
                platform="tui",
                turn_id="t-mail",
                user_message=kept,
            )
            self.manager.on_turn_start(2, kept, turn_id="t-mail")
            fingerprints.capture(
                self.provider._conn,
                "s-order",
                "email",
                "mail-2",
                "def",
                "The kiln must be shut before five.",
                datetime.now(timezone.utc),
                turn_id="t-mail",
                lineage_key="root-order",
            )
            time_context.handle_post_llm_call(
                session_id="s-order",
                turn_id="t-mail",
                user_message=kept,
            )
            ended = after_save.snapshot(self.provider._conn, "s-order", "t-mail")
            self.assertNotEqual(ended["coverage"], before["coverage"])
            self.manager.sync_all(kept, "All right.", session_id="s-order")
            self._wait_texts([kept])
            note, job = self._note_job(kept)
            self.assertEqual(note["save_turn_id"], "t-mail")
            self.assertEqual(job["turn_id"], "t-mail")
            self.assertEqual(job["coverage"], ended["coverage"])
        finally:
            if previous is None:
                sys.modules.pop(taint_name, None)
            else:
                sys.modules[taint_name] = previous

    def test_dont_keep_after_a_skipped_turn_removes_only_the_note_just_before_it(self) -> None:
        kept_first = "Nia keeps the spare bulb in the hall cupboard."
        kept_last = "The back step needs a new board."
        self.release.set()
        self._keep_model()
        self._hermes_turn(kept_first, 1, "t-first")
        self._wait_texts([kept_first])
        self._hermes_turn("Don't keep that.", 2, "t-skip-a")
        self._wait_texts([])
        self._hermes_turn(kept_last, 3, "t-last")
        self._wait_texts([kept_last])
        self._hermes_turn("Don't keep that.", 4, "t-skip-b")
        self._wait_texts([])
        self.assertEqual(self._texts(), [])
        conn = store.open_store(self.home)
        try:
            first = conn.execute(
                "SELECT record_state, save_turn_id FROM notebook_entries WHERE text = ?",
                (kept_first,),
            ).fetchone()
            last = conn.execute(
                "SELECT record_state, save_turn_id FROM notebook_entries WHERE text = ?",
                (kept_last,),
            ).fetchone()
        finally:
            conn.close()
        self.assertEqual(first["record_state"], "forgotten")
        self.assertEqual(first["save_turn_id"], "t-first")
        self.assertEqual(last["record_state"], "forgotten")
        self.assertEqual(last["save_turn_id"], "t-last")

    def _wait_texts_set(self, expected) -> None:
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline and set(self._texts()) != set(expected):
            time.sleep(0.05)
        self.assertEqual(set(self._texts()), set(expected))


class Stop12BackgroundTests(Stop12Tests):
    def setUp(self) -> None:
        super().setUp()
        forget.set_client_origin_override_for_tests(True)
        self.release = threading.Event()
        self.release.set()
        self._managers = []

    def tearDown(self) -> None:
        after_save.set_model_for_tests(None)
        for manager in self._managers:
            manager.shutdown_all()
        forget.set_client_origin_override_for_tests(None)
        super().tearDown()

    def _save(self, said: str, message: str, session_id: str) -> dict:
        def call(user_message, previous):
            return {
                "proposals": [
                    {
                        "said": said,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }
                ]
            }

        after_save.set_model_for_tests(call)
        provider = ZolaMemoryProvider()
        manager = MemoryManager()
        manager.add_provider(provider)
        manager.initialize_all(session_id, hermes_home=str(self.home), platform="tui")
        self._managers.append(manager)
        self._turns += 1
        turn_id = "turn-%s-%s" % (session_id, self._turns)
        manager.on_turn_start(self._turns, message, turn_id=turn_id)
        time_context.handle_post_llm_call(
            session_id=session_id,
            turn_id=turn_id,
            user_message=message,
        )
        self.conn.commit()
        before = self.conn.execute("SELECT COUNT(*) FROM after_saves").fetchone()[0]
        manager.sync_all(message, "All right.", session_id=session_id)
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline:
            self.conn.commit()
            count = self.conn.execute("SELECT COUNT(*) FROM after_saves").fetchone()[0]
            pending = self.conn.execute(
                "SELECT state FROM after_saves ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
            if count > before and pending is not None and pending["state"] in ("done", "failed", "cancelled"):
                break
            time.sleep(0.05)
        manager.shutdown_all()
        self._managers.remove(manager)
        self.conn.commit()
        row = self._row(said)
        if row is None:
            return {"state": "refused", "reason": "not_kept"}
        return {"state": "complete", "reason": "saved"}


if __name__ == "__main__":
    unittest.main()
