"""Known save issues. A pointing field, a bare request, and a don't-keep."""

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
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import log as memlog
import store
from world import claim_writer, fingerprints, heard, meaning, memory_tools, notebook, outside

_GUARD = "hermes_plugins.zola_workspace.guards"
_HIS = (
    "Keep the thermostat at 68 overnight.",
    "Keep the dog away from chocolate.",
    "Put the notes in the hall drawer.",
)
_BARE = (
    "Keep the line about the kiln.",
    "Write down the part about the clock.",
)
_DONT = (
    "Don't keep that.",
    "Don't save that.",
    "Don't write that down.",
)
_STILL = (
    "Don't forget the truck needs new tires.",
    "Don't lose the spare key under the mat.",
)
_SHOWN = "The kiln must be shut before five."


class KnownIssueTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7known_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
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

    def _save(self, said: str, message: str, pointing: bool = False) -> dict:
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("t-known")
        self._records["t-known"] = types.SimpleNamespace(
            user_message=message, session_id="s-known", zola_context=False
        )
        heard.note("s-known", message)
        body = {"said": said, "about": "world", "sensitivity": "ordinary"}
        if pointing:
            body["pointing"] = True
        return json.loads(memory_tools.handle("zola_save", body))

    def _row(self, text: str):
        return self.conn.execute(
            "SELECT text, source_channel, record_state FROM notebook_entries WHERE text = ?",
            (text,),
        ).fetchone()

    def test_a_pointing_value_that_is_not_true_does_not_block_his_sentence(self) -> None:
        from tools.approval_context import _approval_turn_id

        sentence = "The spare key is under the blue pot."
        shape = memory_tools.save_call_shape()
        self.assertIs(shape["calls"][0]["arguments"]["pointing"], False)
        self.assertEqual(shape["calls"][0]["arguments"]["sensitivity"], "ordinary")
        self.assertEqual(shape["calls"][0]["arguments"]["about"], "brian_or_people")
        _approval_turn_id.set("t-known")
        self._records["t-known"] = types.SimpleNamespace(
            user_message=sentence, session_id="s-known", zola_context=False
        )
        heard.note("s-known", sentence)
        saved = json.loads(
            memory_tools.handle(
                "zola_save",
                {
                    "said": sentence,
                    "about": "world",
                    "sensitivity": "ordinary",
                    "pointing": "Brian",
                },
            )
        )
        self.assertEqual(saved.get("state"), "complete", saved)
        row = self._row(sentence)
        self.assertIsNotNone(row)
        self.assertFalse(str(row["source_channel"] or ""))

    def test_his_keep_sentences_are_stored_as_his(self) -> None:
        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertIn("pointing", schema["parameters"]["properties"])
        for sentence in _HIS:
            saved = self._save(sentence, sentence)
            self.assertEqual(saved.get("state"), "complete", saved)
            row = self._row(sentence)
            self.assertIsNotNone(row, sentence)
            self.assertFalse(str(row["source_channel"] or ""), sentence)

    def test_a_bare_request_is_not_stored_as_his(self) -> None:
        outside.note_turn("s-known", "t-brief")
        outside.record_surfaced(
            "s-known",
            [{
                "source": "gmail",
                "id": "mail-1",
                "gist": "The email states that the kiln must be shut down before five.",
                "subject": "Kiln",
                "body": _SHOWN,
            }],
        )
        for sentence in _BARE:
            saved = self._save(sentence, sentence)
            self.assertNotEqual(saved.get("state"), "complete", saved)
            self.assertIsNone(self._row(sentence), sentence)

    def test_pointing_stores_the_held_line_and_never_as_his(self) -> None:
        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertIn("pointing", schema["parameters"]["properties"])
        outside.note_turn("s-known", "t-show")
        outside._remember(
            "s-known",
            {"body": _SHOWN, "from_name": "Nia Cole"},
            turn_id="t-show",
            channel="email",
        )
        request = "Keep the line about the kiln."
        saved = self._save(request, request, pointing=True)
        self.assertEqual(saved.get("state"), "complete", saved)
        self.assertEqual(saved.get("stored_text"), _SHOWN)
        row = self._row(_SHOWN)
        self.assertIsNotNone(row)
        self.assertTrue(str(row["source_channel"] or ""))
        self.assertIsNone(self._row(request))
        as_his = self._save(request, request, pointing=True)
        self.assertNotEqual(as_his.get("stored_text"), request)

    def test_pointing_without_a_held_line_opens_the_email(self) -> None:
        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertIn("pointing", schema["parameters"]["properties"])
        outside.note_turn("s-known", "t-brief")
        outside.record_surfaced(
            "s-known",
            [{
                "source": "gmail",
                "id": "mail-1",
                "gist": "The email states that the kiln must be shut down before five.",
                "subject": "Kiln",
                "body": _SHOWN,
            }],
        )
        request = "Keep the line about the kiln."
        saved = self._save(request, request, pointing=True)
        self.assertNotEqual(saved.get("state"), "complete", saved)
        guidance = str(saved.get("guidance") or "")
        self.assertIn("Open that email", guidance)
        self.assertIsNone(self._row(request))
        self.assertIsNone(self._row(_SHOWN))

    def test_dont_keep_never_saves_and_dont_forget_still_does(self) -> None:
        prior = "The truck needs new tires."
        self.assertEqual(self._save(prior, prior).get("state"), "complete")
        for sentence in _DONT:
            saved = self._save(prior, sentence)
            self.assertNotEqual(saved.get("state"), "complete", saved)
            count = self.conn.execute(
                "SELECT COUNT(*) FROM notebook_entries WHERE text = ?",
                (prior,),
            ).fetchone()[0]
            self.assertEqual(count, 1, sentence)
            refused = self._save(sentence, sentence)
            self.assertNotEqual(refused.get("state"), "complete", refused)
            self.assertIsNone(self._row(sentence), sentence)
        for sentence in _STILL:
            saved = self._save(sentence, sentence)
            self.assertEqual(saved.get("state"), "complete", saved)
            stored = str(saved.get("stored_text") or "")
            self.assertTrue(stored, saved)
            self.assertIsNotNone(self._row(stored), sentence)
            if sentence.startswith("Don't forget"):
                self.assertEqual(stored, "The truck needs new tires.")
            else:
                self.assertEqual(stored, sentence)

    def test_a_recalled_note_shows_that_it_is_kept(self) -> None:
        line = "The porch light is on a timer."
        self.assertEqual(self._save(line, line).get("state"), "complete")
        row = self.conn.execute(
            "SELECT * FROM notebook_entries WHERE text = ?",
            (line,),
        ).fetchone()
        shown = notebook.recalled_line(row)
        self.assertIn("kept", shown.casefold())
        self.assertIn(line, shown)


if __name__ == "__main__":
    unittest.main()
