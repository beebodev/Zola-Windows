"""Asked saves only. She confirms in a few words of her own."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_REPO = Path(__file__).resolve().parents[3]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import forget
import log as memlog
import store
from world import claim_writer, heard, meaning, memory_tools, notebook, outside

_GUARD = "hermes_plugins.zola_workspace.guards"
_SOUL = (
    "I use my memory tool myself only when he asks me to keep, correct, or undo something, "
    "and then I confirm in a few words of my own."
)


class QuietSaveTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7quiet_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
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

    def _save_raw(self, body: dict) -> dict:
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("t-quiet")
        self._records["t-quiet"] = types.SimpleNamespace(
            user_message="The truck needs new tires.",
            session_id="s-quiet",
            zola_context=False,
        )
        return json.loads(memory_tools.handle("zola_save", body))

    def _save(self, said: str, message: str) -> dict:
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("t-quiet")
        self._records["t-quiet"] = types.SimpleNamespace(
            user_message=message, session_id="s-quiet", zola_context=False
        )
        heard.note("s-quiet", message)
        return json.loads(
            memory_tools.handle(
                "zola_save",
                {"said": said, "about": "world", "sensitivity": "ordinary"},
            )
        )

    def test_the_three_instructions_agree(self) -> None:
        import time_context

        rule = time_context._SAVE_RULE
        description = next(
            item["description"] for item in memory_tools.schemas() if item["name"] == "zola_save"
        )
        for text in (rule, description):
            folded = text.casefold()
            self.assertIn("only when he asks", folded)
            self.assertIn("few words of", folded)
            self.assertNotIn("do not mention", folded)
            self.assertNotIn("even if he didn't ask", folded)
            self.assertNotIn("I'll remember", text)
            self.assertNotIn("I've kept it", text)
            self.assertNotIn("quote stored_text", folded)
        soul = (_REPO / "zola-architecture" / "identity" / "SOUL.md").read_text(encoding="utf-8")
        self.assertIn(_SOUL, soul)
        self.assertNotIn("even if he didn't ask", soul)
        self.assertNotIn("When I save something on my own", soul)

    def test_an_asked_save_gets_a_few_words_of_her_own(self) -> None:
        line = "The spare key is under the mat."
        saved = self._save(line, "Remember that the spare key is under the mat.")
        self.assertEqual(saved["state"], "complete", saved)
        guidance = saved["guidance"].casefold()
        self.assertIn("few words of your own", guidance)
        self.assertIn("complete", guidance)
        self.assertNotIn("quote stored_text", guidance)

    def test_the_client_speaks_a_lookup_line_at_once(self) -> None:
        client = _REPO / "windows-client" / "Zola.Client"
        self.assertFalse((client / "Speech" / "InterimHold.cs").exists())
        main = (client / "MainWindow.xaml.cs").read_text(encoding="utf-8")
        self.assertNotIn("InterimHold", main)
        self.assertNotIn("ReleaseHeldInterim", main)
        self.assertIn("speak+show once", main)

    def test_the_every_turn_line_carries_the_save_call_shape(self) -> None:
        import time_context

        shape = memory_tools.save_call_shape()
        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        self.assertEqual(shape["calls"][0]["name"], "zola_save")
        self.assertEqual(
            set(shape["calls"][0]["arguments"]),
            set(schema["parameters"]["properties"]),
        )
        self.assertEqual(schema["parameters"].get("required"), ["said"])
        line = time_context.save_rule()
        self.assertIn(json.dumps(shape, separators=(",", ":")), line)
        self.assertIn("tool_call", line)
        self.assertIn("only when a tool's parameters are unknown", line)

    def test_bad_save_arguments_are_rejected_before_the_tool_runs(self) -> None:
        from tools.registry import registry
        from tools.tool_search import validate_deferred_call_args

        schema = next(item for item in memory_tools.schemas() if item["name"] == "zola_save")
        previous = registry.get_schema("zola_save") if hasattr(registry, "get_schema") else None
        registry.register(
            name="zola_save",
            handler=lambda *_args, **_kwargs: self.fail("zola_save ran"),
            schema=schema,
            toolset=memory_tools.TOOLSET,
        )
        self.addCleanup(lambda: registry.deregister("zola_save"))
        missing = validate_deferred_call_args("zola_save", {"about": "world"})
        self.assertIsNotNone(missing)
        self.assertIn("NOT invoked", missing)
        bad = self._save_raw({"said": 12, "about": "world", "sensitivity": "ordinary"})
        self.assertNotEqual(bad.get("state"), "complete")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM notebook_entries").fetchone()[0],
            0,
        )

    def test_kept_today_lists_active_notes_oldest_first(self) -> None:
        first = "The truck needs new tires."
        second = "The spare key is under the mat."
        self.assertEqual(self._save(first, first)["state"], "complete")
        self.assertEqual(self._save(second, second)["state"], "complete")
        self.conn.execute(
            "UPDATE notebook_entries SET record_state = 'forgotten' WHERE text = ?",
            (second,),
        )
        self.conn.execute(
            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
            "record_state, indexed_at, in_file, check_ran) "
            "VALUES ('aside-1', 'memory', 'The hall light is on a timer.', 'aside-key', 'save', "
            "'ordinary', 'set_aside', '2026-12-18T18:00:00Z', 0, 1)"
        )
        self.conn.execute(
            "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
            "record_state, indexed_at, in_file, check_ran) "
            "VALUES ('priv-1', 'memory', 'A private line.', 'priv-key', 'save', "
            "'sensitive', 'active', '2026-12-18T19:00:00Z', 0, 1)"
        )
        self.conn.execute(
            "UPDATE notebook_entries SET indexed_at = '2026-12-18T17:00:00Z' WHERE text IN (?, ?)",
            (first, second),
        )
        self.conn.commit()
        listed = json.loads(memory_tools.handle("zola_kept_today", {"day": "2026-12-18"}))
        texts = [item["text"] for item in listed["notes"]]
        self.assertEqual(texts, [first])
        self.assertEqual(listed["notes"][0]["whose"], "him")
        self.assertEqual(listed["private_count"], 1)
        blob = json.dumps(listed)
        self.assertNotIn("A private line.", blob)
        self.assertNotIn("forgotten", blob.casefold())
        self.assertNotIn("set_aside", blob.casefold())
        self.assertNotIn("set aside", blob.casefold())
        asked = json.loads(
            memory_tools.handle("zola_kept_today", {"include_private": True, "day": "2026-12-18"})
        )
        self.assertIn("A private line.", [item["text"] for item in asked["notes"]])

    def test_a_long_kept_today_list_is_summed_and_outside_notes_say_so(self) -> None:
        day = "2026-12-18T18:00:00Z"
        for index in range(12):
            self.conn.execute(
                "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
                "record_state, indexed_at, in_file, check_ran, source_channel) "
                "VALUES (?, 'memory', ?, ?, 'save', 'ordinary', 'active', ?, 0, 1, ?)",
                (
                    "long-%s" % index,
                    "Note number %s about the week." % index,
                    "long-key-%s" % index,
                    day,
                    "gmail" if index == 0 else ("sms" if index == 1 else ""),
                ),
            )
        self.conn.commit()
        listed = json.loads(memory_tools.handle("zola_kept_today", {"day": "2026-12-18"}))
        self.assertEqual(listed["count"], 12)
        guidance = (listed.get("guidance") or "").casefold()
        self.assertIn("number", guidance)
        self.assertIn("main", guidance)
        self.assertIn("rest", guidance)
        self.assertNotIn("read the notes in order", guidance)
        lines = " ".join(item.get("line") or "" for item in listed["notes"]).casefold()
        self.assertIn("email", lines)
        self.assertIn("text", lines)

    def test_a_summed_kept_today_list_offers_the_rest(self) -> None:
        day = "2026-12-18T18:00:00Z"
        for index in range(12):
            self.conn.execute(
                "INSERT INTO notebook_entries (id, target, text, import_key, origin_class, sensitivity, "
                "record_state, indexed_at, in_file, check_ran) "
                "VALUES (?, 'memory', ?, ?, 'save', 'ordinary', 'active', ?, 0, 1)",
                (
                    "rest-%s" % index,
                    "Note number %s about the week." % index,
                    "rest-key-%s" % index,
                    day,
                ),
            )
        self.conn.commit()
        listed = json.loads(memory_tools.handle("zola_kept_today", {"day": "2026-12-18"}))
        guidance = (listed.get("guidance") or "").casefold()
        self.assertGreater(listed["count"], 8)
        self.assertIn("if you do not read every note", guidance)
        self.assertIn("offer the rest", guidance)
        self.assertIn("do not stop after the summary", guidance)

    def test_a_refusal_is_spoken_only_when_he_asked_or_it_was_a_code(self) -> None:
        asked = self._save("The porch light is on a timer.", "Remember that the truck needs new tires.")
        self.assertNotEqual(asked["state"], "complete")
        self.assertIn("did not keep", (asked.get("guidance") or "").casefold())
        code = self._save("The gate code is 4821.", "The gate code is 4821.")
        self.assertEqual(code["state"], "refused")
        self.assertIn("could not keep", (code.get("guidance") or "").casefold())
        self.assertNotIn("4821", code.get("guidance") or "")
        keypad = self._save("The side keypad is 5520.", "The side keypad is 5520.")
        self.assertEqual(keypad["state"], "refused")
        self.assertNotIn("5520", keypad.get("guidance") or "")

    def test_the_same_words_are_one_active_note(self) -> None:
        from tools.approval_context import _approval_turn_id

        line = "Remember that the porch bulb is warm white."
        _approval_turn_id.set("t-quiet")
        self._records["t-quiet"] = types.SimpleNamespace(
            user_message=line, session_id="s-quiet", zola_context=False
        )
        heard.note("s-quiet", line)
        first = json.loads(
            memory_tools.handle(
                "zola_save",
                {"said": line, "about": "brian_or_people", "sensitivity": "ordinary"},
            )
        )
        second = json.loads(
            memory_tools.handle(
                "zola_save",
                {"said": line, "about": "world", "sensitivity": "ordinary"},
            )
        )
        rows = list(
            self.conn.execute(
                "SELECT id FROM notebook_entries WHERE text = ? AND record_state = 'active'",
                ("The porch bulb is warm white.",),
            )
        )
        self.assertEqual(first["state"], "complete", first)
        self.assertEqual(second.get("reason"), "already", second)
        self.assertEqual(len(rows), 1)

    def test_taking_a_note_back_does_not_say_the_notebook_was_changed(self) -> None:
        line = "Nell can't stand nutmeg."
        saved = notebook.save_entry(
            self.conn,
            self.home,
            line,
            "ordinary",
            about="brian_or_people",
            session_id="s-quiet",
            turn_id="t-quiet",
        )
        self.assertEqual(saved["state"], "complete", saved)
        store.meta_set(self.conn, store.META_NOTEBOOK_NOTICE, "0")
        self.conn.commit()
        taken = notebook.take_back_turn(self.conn, self.home, "s-quiet", "t-quiet")
        self.assertEqual(taken["state"], "complete", taken)
        self.assertEqual(store.meta_get(self.conn, store.META_NOTEBOOK_NOTICE), "0")
        user = (self.home / "memories" / "USER.md").read_text(encoding="utf-8")
        self.assertNotIn(line, user)
        asides = list((self.home / "memories").glob("USER.md.aside.*"))
        self.assertEqual(asides, [])
        path = self.home / "memories" / "USER.md"
        path.write_text(path.read_text(encoding="utf-8") + "An outside line.\n", encoding="utf-8")
        notebook.render(self.conn, self.home)
        self.assertEqual(store.meta_get(self.conn, store.META_NOTEBOOK_NOTICE), "1")
        self.assertNotIn("An outside line.", path.read_text(encoding="utf-8"))

    def test_taking_a_note_back_also_drops_that_turn_from_later_recall(self) -> None:
        from world import assembler

        line = "Omar can't stand cloves."
        saved = notebook.save_entry(
            self.conn,
            self.home,
            line,
            "ordinary",
            about="brian_or_people",
            session_id="s-quiet",
            turn_id="t-quiet",
        )
        self.assertEqual(saved["state"], "complete", saved)
        stamp = "2026-12-18T21:17:24Z"
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, assistant_text, "
            "user_time, assistant_time, consolidation_generation, forget_hold, created_at) "
            "VALUES ('pend-quiet', 's-quiet', 1, ?, 'All right.', ?, ?, 0, 0, ?)",
            (line, stamp, stamp, stamp),
        )
        self.conn.execute(
            "INSERT INTO after_saves (pending_id, session_id, state, attempts, coverage, lineage_key, turn_id) "
            "VALUES ('pend-quiet', 's-quiet', 'done', 1, '', '', 't-quiet')"
        )
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
            "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
            "source_turn_end, recorded_at, source_user_time) "
            "VALUES ('ep-quiet', ?, 1, ?, 'said', '', '[]', 's-quiet', 1, 1, ?, ?)",
            (line, stamp, stamp, stamp),
        )
        self.conn.execute(
            "INSERT INTO episodes_fts (episode_id, summary) VALUES ('ep-quiet', ?)",
            (line,),
        )
        self.conn.commit()
        taken = notebook.take_back_turn(self.conn, self.home, "s-quiet", "t-quiet")
        self.assertEqual(taken["state"], "complete", taken)
        self.assertIsNone(
            self.conn.execute(
                "SELECT id FROM notebook_entries WHERE text = ? AND record_state = 'active'",
                (line,),
            ).fetchone()
        )
        self.assertIsNone(
            self.conn.execute("SELECT id FROM pending_turns WHERE id = 'pend-quiet'").fetchone()
        )
        self.assertIsNone(
            self.conn.execute("SELECT id FROM episodes WHERE id = 'ep-quiet'").fetchone()
        )
        recalled = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="What can't Omar stand?",
            budget_chars=2000,
        )
        self.assertNotIn(line, recalled.text)
        from world import journal

        records = journal.read_records(journal.journal_path(self.home))
        self.assertTrue(any(row.get("scope_kind") == "take_back" for row in records))
        self.assertIsNotNone(
            self.conn.execute(
                "SELECT id FROM audit_tombstones WHERE scope_kind = 'take_back'"
            ).fetchone()
        )
        forget.replay_journal(self.conn, self.home)
        recalled = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="What can't Omar stand?",
            budget_chars=2000,
        )
        self.assertNotIn(line, recalled.text)
        self.assertIsNone(
            self.conn.execute("SELECT id FROM pending_turns WHERE user_text = ?", (line,)).fetchone()
        )


if __name__ == "__main__":
    unittest.main()
