"""A leading keep request is not stored. His words after it stay whole."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import log as memlog
import store
from world import claim_writer, fingerprints, heard, meaning, memory_tools, notebook, outside, phrase_scope

_GUARD = "hermes_plugins.zola_workspace.guards"


class PrefixTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7prefix_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        (self.home / "memories" / "USER.md").write_text("", encoding="utf-8")
        (self.home / "memories" / "MEMORY.md").write_text("", encoding="utf-8")
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        fingerprints.set_capture_home(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)
        self._saved = {}
        for name in list(sys.modules):
            if name == "guards" or name.endswith(".guards"):
                self._saved[name] = sys.modules.pop(name)
        fake = types.ModuleType(_GUARD)
        fake.evaluate_memory_taint = lambda *args, **kwargs: None
        sys.modules[_GUARD] = fake
        self._records = {}
        turn = types.ModuleType("hermes_plugins.zola_workspace.turn_context")
        turn.get_record = lambda turn_id: self._records.get(turn_id)
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        taint.mark_tainted = lambda session_id, task_id=None: None
        for name in (
            "hermes_plugins.zola_workspace.turn_context",
            "hermes_plugins.zola_workspace.taint",
        ):
            if name in sys.modules:
                self._saved[name] = sys.modules.pop(name)
        sys.modules[turn.__name__] = turn
        sys.modules[taint.__name__] = taint
        heard.clear_for_tests()
        meaning.set_checker_for_tests(lambda *_args: "unsure")
        outside.clear_turn_text_for_tests()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        outside.clear_turn_text_for_tests()
        heard.clear_for_tests()
        meaning.set_checker_for_tests(None)
        notebook.set_home_for_tests(None)
        for name in (
            "hermes_plugins.zola_workspace.turn_context",
            "hermes_plugins.zola_workspace.taint",
            _GUARD,
        ):
            sys.modules.pop(name, None)
        sys.modules.update(self._saved)
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("")
        self._dir.cleanup()

    def _save(self, said: str, message: str) -> dict:
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("t-prefix")
        self._records["t-prefix"] = types.SimpleNamespace(
            user_message=message, session_id="s-prefix", zola_context=False
        )
        heard.note("s-prefix", message)
        return json.loads(
            memory_tools.handle(
                "zola_save",
                {"said": said, "about": "world", "sensitivity": "ordinary"},
            )
        )

    def _active(self) -> list[str]:
        return [
            str(row["text"] or "")
            for row in self.conn.execute(
                "SELECT text FROM notebook_entries WHERE record_state = 'active'"
            )
        ]

    def _row(self, text: str):
        return self.conn.execute(
            "SELECT text, source_channel, source_party_id, record_state "
            "FROM notebook_entries WHERE text = ? AND record_state = 'active'",
            (text,),
        ).fetchone()

    def test_remember_that_stores_the_sentence_after_it(self) -> None:
        line = "Remember that the cider loft door sticks."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), "The cider loft door sticks.")
        self.assertEqual(self._active(), ["The cider loft door sticks."])

    def test_remember_to_is_a_reminder_and_stays_whole(self) -> None:
        line = "Remember to call the vet tomorrow."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), line)
        self.assertEqual(self._active(), [line])

    def test_dont_forget_to_is_a_reminder_and_stays_whole(self) -> None:
        line = "Don't forget to pick up the kelp rake."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), line)
        self.assertEqual(self._active(), [line])

    def test_other_reminder_to_forms_stay_whole(self) -> None:
        for line in (
            "Do not forget to pick up the kelp rake.",
            "dont forget to pick up the kelp rake.",
            "Make a note to call the vet tomorrow.",
        ):
            self.conn.execute("DELETE FROM notebook_entries")
            self.conn.commit()
            saved = self._save(line, line)
            self.assertEqual(saved.get("state"), "complete", saved)
            self.assertEqual(saved.get("stored_text"), line, line)
            self.assertEqual(self._active(), [line])

    def test_remember_that_still_drops_the_leading_request(self) -> None:
        line = "Remember that the vet moved."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), "The vet moved.")
        self.assertEqual(self._active(), ["The vet moved."])

    def test_remember_comma_stores_the_sentence_after_it(self) -> None:
        line = "remember, the gate code changed"
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), "The gate code changed")
        self.assertEqual(self._active(), ["The gate code changed"])

    def test_dont_forget_that_stores_the_sentence_after_it(self) -> None:
        line = "Don't forget that Tobin's recital is Friday."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), "Tobin's recital is Friday.")
        self.assertEqual(self._active(), ["Tobin's recital is Friday."])

    def test_a_hedge_and_a_negative_stay_after_the_request(self) -> None:
        line = "Remember that I don't think the boiler is fixed."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), "I don't think the boiler is fixed.")
        self.assertEqual(self._active(), ["I don't think the boiler is fixed."])
        self.assertNotIn("the boiler is fixed.", [text.casefold() for text in self._active()])

    def test_a_hedged_line_without_a_request_is_unchanged(self) -> None:
        line = "I think the boiler is fixed."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), line)
        self.assertEqual(self._active(), [line])

    def test_remember_when_is_not_a_request_to_keep(self) -> None:
        line = "Remember when we went to the coast?"
        saved = self._save(line, line)
        self.assertNotEqual(saved.get("stored_text"), "When we went to the coast?")
        self.assertNotIn("When we went to the coast?", self._active())
        if saved.get("state") == "complete":
            self.assertEqual(saved.get("stored_text"), line)

    def test_a_request_that_is_not_at_the_start_is_unchanged(self) -> None:
        line = "My sister said remember that the vet moved."
        saved = self._save(line, line)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), line)
        self.assertEqual(self._active(), [line])

    def test_a_text_that_starts_with_remember_that_stays_the_senders(self) -> None:
        body = "Remember that the cider loft door sticks."
        outside.note_turn("s-prefix", "t-prefix")
        outside._remember("s-prefix", {"body": body, "from": "Kessa"}, "t-prefix", channel="text")
        saved = self._save(body, "Keep that.")
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), body)
        row = self._row(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_channel"] or ""), "text")
        self.assertNotEqual(str(row["source_party_id"] or ""), "principal")
        self.assertIsNone(self._row("The cider loft door sticks."))
        same = self._save(body, body)
        self.assertEqual(same.get("stored_text"), body)
        again = self._row(body)
        self.assertIsNotNone(again)
        self.assertEqual(str(again["source_channel"] or ""), "text")
        self.assertIsNone(self._row("The cider loft door sticks."))

    def test_whose_words_still_sees_the_whole_sentence(self) -> None:
        seen = []
        real = claim_writer.decide_stored

        def wrap(conn, session_id, message, **kwargs):
            seen.append(message)
            return real(conn, session_id, message, **kwargs)

        line = "Remember that the cider loft door sticks."
        claim_writer.decide_stored = wrap
        try:
            saved = self._save(line, line)
        finally:
            claim_writer.decide_stored = real
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertTrue(seen, seen)
        self.assertEqual(seen[0], line)

    def test_a_prefixed_note_is_found_by_forget_and_matches_on_resave(self) -> None:
        planted = "Remember that the cider loft door sticks."
        notebook.save_entry(
            self.conn,
            self.home,
            planted,
            "ordinary",
            about="world",
            session_id="s-prefix",
            turn_id="t-plant",
        )
        self.assertEqual(self._active(), [planted])
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("t-forget")
        self._records["t-forget"] = types.SimpleNamespace(
            user_message="Forget the cider loft door.",
            session_id="s-prefix",
            zola_context=False,
        )
        forgotten = json.loads(
            phrase_scope.handle(
                self.conn,
                self.home,
                scope="fact",
                about="the cider loft door",
                session_id="s-prefix",
            )
        )
        self.assertEqual(forgotten.get("state"), "complete", forgotten)
        self.assertEqual(self._active(), [])
        notebook.save_entry(
            self.conn,
            self.home,
            planted,
            "ordinary",
            about="world",
            session_id="s-prefix",
            turn_id="t-replant",
        )
        # A held line stays set aside. Plant a fresh prefixed note for the re-save match.
        self.conn.execute("DELETE FROM notebook_entries")
        self.conn.commit()
        notebook.save_entry(
            self.conn,
            self.home,
            planted,
            "ordinary",
            about="world",
            session_id="s-prefix",
            turn_id="t-legacy",
        )
        again = self._save(planted, planted)
        self.assertEqual(again.get("state"), "complete", again)
        self.assertEqual(again.get("reason"), "already", again)
        active = self._active()
        self.assertEqual(len(active), 1, active)
        self.assertEqual(active[0], planted)
