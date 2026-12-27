"""Notebook-full review v1.1: forget hides old chats, pronouns, stale facts, parent links."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import forget
import log as memlog
import store
from provider import ZolaMemoryProvider
from world import after_save, assembler, meaning, notebook, phrase_scope


class _Agent:
    def __init__(self, session_id, db):
        self.session_id = session_id
        self._db = db
        self._current_turn_id = "turn-search"
        self._current_api_request_id = ""
        self._memory_manager = None
        self.valid_tool_names = {"session_search"}
        self.enabled_toolsets = None
        self.disabled_toolsets = None

    def _get_session_db_for_recall(self):
        return self._db


class ReviewV11Tests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7v11_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        (self.home / "config.yaml").write_text(
            "memory:\n  user_char_limit: 4000\n  memory_char_limit: 4400\n"
            "agent:\n  disabled_toolsets: [memory]\n",
            encoding="utf-8",
        )
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._saved = {}
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        ranker = types.ModuleType("hermes_plugins.zola_workspace.ranker")
        ranker._redact = lambda text: text
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        self._records = {}
        turn.get_record = lambda turn_id: self._records.get(turn_id)
        turn.record_pre_llm_call = self._record_turn
        for name, module in (
            ("hermes_plugins.zola_workspace.taint", taint),
            ("hermes_plugins.zola_workspace.ranker", ranker),
            ("hermes_plugins.zola_workspace.turn_context", turn),
        ):
            self._saved[name] = sys.modules.get(name)
            sys.modules[name] = module
        self.provider = ZolaMemoryProvider()
        self.provider.initialize("s-v11", hermes_home=str(self.home), platform="tui")
        self._turn_n = 0
        self._hooks = []
        self._middleware = []
        self._install_plugin_routes()

    def tearDown(self) -> None:
        self._remove_plugin_routes()
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
        self.provider.shutdown()
        after_save.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        for name, module in self._saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _record_turn(self, turn_id="", session_id="", task_id="", platform="", user_message=""):
        self._records[turn_id] = types.SimpleNamespace(
            user_message=user_message, session_id=session_id, zola_context=False
        )

    def _install_plugin_routes(self) -> None:
        from hermes_cli.plugins import get_plugin_manager

        manager = get_plugin_manager()
        manager._discovered = True
        try:
            from . import command_forward
        except ImportError:
            import command_forward

        if hasattr(command_forward, "forward_tool_execution"):
            callback = command_forward.forward_tool_execution
            manager._middleware.setdefault("tool_execution", []).append(callback)
            self._middleware.append(callback)

    def _remove_plugin_routes(self) -> None:
        from hermes_cli.plugins import get_plugin_manager

        manager = get_plugin_manager()
        bucket = manager._middleware.get("tool_execution") or []
        manager._middleware["tool_execution"] = [
            item for item in bucket if item not in self._middleware
        ]

    def _turn(self, message: str, reply: str = "All right.") -> None:
        self._turn_n += 1
        turn_id = "t-v11-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        after_save.note_turn_end(self.provider, "s-v11", turn_id, message)
        self.provider.sync_turn(message, reply, session_id="s-v11")
        deadline = time.perf_counter() + 4
        while time.perf_counter() < deadline:
            conn = store.open_store(self.home)
            try:
                pending = conn.execute(
                    "SELECT COUNT(*) FROM after_saves WHERE state = 'pending'"
                ).fetchone()[0]
            finally:
                conn.close()
            if pending == 0:
                return
            time.sleep(0.05)

    def _say(self, message: str) -> None:
        from tools.approval_context import _approval_turn_id

        turn_id = "turn-s-v11"
        self._record_turn(
            turn_id=turn_id,
            session_id="s-v11",
            task_id="s-v11",
            platform="tui",
            user_message=message,
        )
        _approval_turn_id.set(turn_id)

    def _keep(self, line: str, facts) -> None:
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(lambda said, previous: {"proposals": facts(said)})
        self._turn(line)

    def _search_db(self):
        from hermes_state import SessionDB

        return SessionDB(self.home / "state.db")

    def _search(self, query: str) -> str:
        from agent.agent_runtime_helpers import invoke_tool

        db = self._search_db()
        try:
            return invoke_tool(
                _Agent("s-v11", db),
                "session_search",
                {"query": query, "detail": "full", "limit": 5},
                "s-v11",
                tool_call_id="call-search",
            )
        finally:
            db.close()

    def _past(self, session_id: str, text: str) -> None:
        db = self._search_db()
        try:
            db.create_session(session_id, source="cli")
            db.append_message(session_id, role="user", content=text)
            db._conn.commit()
        finally:
            db.close()

    def _transcript_has(self, text: str) -> bool:
        db = self._search_db()
        try:
            row = db._conn.execute(
                "SELECT COUNT(*) FROM messages WHERE content LIKE ?",
                ("%" + text + "%",),
            ).fetchone()
            return int(row[0]) > 0
        finally:
            db.close()

    def _forget_person(self, name: str) -> None:
        conn = store.open_store(self.home)
        try:
            self._say("Forget %s." % name)
            first = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="person_or_thing",
                    about=name,
                    session_id="s-v11",
                )
            )
            if first.get("state") == "ask":
                self._say("Yes.")
                done = json.loads(
                    phrase_scope.handle(
                        conn,
                        self.home,
                        scope="person_or_thing",
                        about=name,
                        session_id="s-v11",
                        confirm=True,
                    )
                )
                self.assertEqual(done.get("state"), "complete", done)
            else:
                self.assertEqual(first.get("state"), "complete", first)
        finally:
            conn.close()

    def test_forget_hides_a_person_from_old_chat_search(self) -> None:
        name = "Corin"
        line = "My son's name is %s." % name
        self._keep(line, lambda said: [{"who": "I", "predicate": "parent_of", "what": name}])
        self._past("past-corin", line)
        before = self._search(name)
        self.assertIn(name, before, before)
        self._forget_person(name)
        shown = self._search(name)
        self.assertNotIn(name, shown, shown)
        self.assertTrue(self._transcript_has(name))

    def test_forget_hides_a_topic_from_old_chat_search(self) -> None:
        name = "Corin"
        vehicle = "Outback"
        line = "My son %s drives a green %s." % (name, vehicle)
        self._keep(
            line,
            lambda said: [
                {"who": "I", "predicate": "parent_of", "what": name},
                {"who": name, "predicate": "uses", "what": "a green " + vehicle},
            ],
        )
        self._past("past-topic", line)
        self.assertIn(vehicle, self._search(vehicle))
        conn = store.open_store(self.home)
        try:
            self._say("Forget what %s drives." % name)
            done = json.loads(
                phrase_scope.handle(
                    conn,
                    self.home,
                    scope="topic",
                    about="%s ownership" % name,
                    session_id="s-v11",
                )
            )
            self.assertEqual(done.get("state"), "complete", done)
        finally:
            conn.close()
        shown = self._search(vehicle)
        self.assertNotIn(vehicle, shown, shown)
        self.assertTrue(self._transcript_has(vehicle))

    def test_forget_hides_a_source_from_old_chat_search(self) -> None:
        sentence = "The crate on the porch has a green ribbon."
        self._past("past-source", sentence)
        self.assertIn("ribbon", self._search("ribbon"))
        import proactive_store

        pconn = proactive_store.connect(self.home / "proactive" / "proactive.db")
        try:
            inserted = proactive_store.insert_item(
                pconn,
                source="gmail",
                message_id="src-crate",
                subject="the crate",
                body=sentence,
            )
            self.assertTrue(inserted.get("created"), inserted)
        finally:
            pconn.close()
        conn = store.open_store(self.home)
        try:
            conn.execute(
                "INSERT INTO fingerprint_seen (session_id, item_id, channel, sender_hash, "
                "turn_id, state, seen_at, expires_at) "
                "VALUES ('s-v11', 'src-crate', 'email', '', 't-src', 'present', "
                "'2026-12-25T00:00:00Z', '2026-12-26T00:00:00Z')"
            )
            conn.commit()
            done = forget.journaled_apply(
                conn,
                {"scope_kind": "source", "item_id": "src-crate", "source_key": "gmail:src-crate"},
                self.home,
            )
            self.assertEqual(done.get("reason"), "forgotten", done)
        finally:
            conn.close()
        shown = self._search("ribbon")
        self.assertNotIn("ribbon", shown, shown)
        self.assertTrue(self._transcript_has("ribbon"))

    def test_the_person_named_just_before_is_meant(self) -> None:
        self._keep(
            "My son's name is Hale.",
            lambda said: [{"who": "I", "predicate": "parent_of", "what": "Hale"}],
        )
        first = "My son's name is Corin."
        self._keep(first, lambda said: [{"who": "I", "predicate": "parent_of", "what": "Corin"}])
        self._turn(first, reply="Got it — your son's name is Corin.")
        pronoun = "He drives a green Outback."
        self.provider.on_turn_start(self._turn_n + 1, pronoun, turn_id="t-pronoun")
        conn = store.open_store(self.home)
        try:
            previous = assembler._previous_exchange(conn, "s-v11")
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query=pronoun,
                budget_chars=4000,
                session_id="s-v11",
            )
        finally:
            conn.close()
        self.assertIn("Corin", previous)
        self.assertIn("He means Corin.", shown.text, shown.text)
        self.assertNotIn("More than one person matches.", shown.text, shown.text)

    def test_clarification_does_not_duplicate_and_correction_ends_every_match(self) -> None:
        self._keep(
            "My son's name is Hale.",
            lambda said: [{"who": "I", "predicate": "parent_of", "what": "Hale"}],
        )
        first = "My son's name is Corin."
        pronoun = "He drives a green Outback."
        answer = "Corin."
        correction = "Actually Corin drives the Tacoma now."
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": message,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": (
                    [{"who": "I", "predicate": "parent_of", "what": "Corin"}]
                    if "name is Corin" in said
                    else [{"who": "Corin", "predicate": "uses", "what": "a green Outback"}]
                    if "Outback" in said or said.strip() == "Corin."
                    else [{"who": "Corin", "predicate": "uses", "what": "the Tacoma", "ended": True}]
                    if "Tacoma" in said
                    else []
                )
            }
        )
        self._turn(first, reply="Got it — your son's name is Corin.")
        self._turn(pronoun, reply="Which son do you mean?")
        self._turn(answer, reply="Corin drives a green Outback.")
        conn = store.open_store(self.home)
        try:
            after_answer = conn.execute(
                "SELECT obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin' "
                "AND c.record_state = 'active' AND (c.valid_to IS NULL OR c.valid_to = '')"
            ).fetchall()
        finally:
            conn.close()
        outbacks = [str(row[0]) for row in after_answer if "Outback" in str(row[0])]
        self.assertEqual(len(outbacks), 1, after_answer)
        self._turn(correction, reply="Corin drives the Tacoma now.")
        conn = store.open_store(self.home)
        try:
            current = conn.execute(
                "SELECT obj.name FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.predicate = 'uses' AND sub.name = 'Corin' "
                "AND c.record_state = 'active' AND (c.valid_to IS NULL OR c.valid_to = '')"
            ).fetchall()
        finally:
            conn.close()
        names = [str(row[0]) for row in current]
        self.assertTrue(any("Tacoma" in name for name in names), names)
        self.assertFalse(any("Outback" in name for name in names), names)

    def test_a_parent_link_said_today_never_reads_uncertain(self) -> None:
        self._keep(
            "My son's name is Corin.",
            lambda said: [{"who": "I", "predicate": "parent_of", "what": "Corin"}],
        )
        conn = store.open_store(self.home)
        try:
            shown = assembler.assemble(
                conn,
                caller="hermes_turn",
                purpose="conversation",
                query="Who is Corin?",
                budget_chars=4000,
            )
        finally:
            conn.close()
        self.assertIn("parent_of: Corin", shown.text, shown.text)
        self.assertNotIn("uncertain", shown.text.casefold(), shown.text)
        self.assertNotIn("single_source", shown.text, shown.text)
