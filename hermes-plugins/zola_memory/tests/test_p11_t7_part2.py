"""Part 2 path: resolver, check grammar, confirmation, and the name scan."""

from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

from world import after_save, bound, meaning, stages

_KEEP_SHA = "e235971ea5ef3a5d003af11d888c2eaa0c546acda1678df83da82eddfd21f58b"
_FACT_SHA = "c0b734478170a7f599a640a8dd2c2ee76ee3a3c80c5dc23f52469d3c17fd3e0d"
_SKIP_DIRS = {
    "tests", "slowtests", "slowlive", "aftertests", "cutovertests",
    "slowforget", "hold", "__pycache__",
}


class Part2BoundTests(unittest.TestCase):
    def setUp(self) -> None:
        self.seen = []

        def checker(clause, fact, previous=""):
            self.seen.append(str(fact or ""))
            return "yes"

        meaning.set_checker_for_tests(checker)

    def tearDown(self) -> None:
        meaning.set_checker_for_tests(None)

    def test_keep_and_fact_prompts_stay_frozen(self) -> None:
        keep = after_save.PROMPT
        self.assertEqual(len(keep), 811)
        self.assertEqual(hashlib.sha256(keep.encode("utf-8")).hexdigest(), _KEEP_SHA)
        fact = after_save.FACT_PROMPT.strip()
        self.assertEqual(hashlib.sha256(fact.encode("utf-8")).hexdigest(), _FACT_SHA)

    def test_c29_check_sees_i_drive(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "I", "what": "the Tacoma"},
            "I drive the Tacoma to work.",
        )
        self.assertTrue(self.seen, decided)
        self.assertEqual(self.seen[-1], "I drive the Tacoma.")
        self.assertNotIn("I drives", self.seen[-1])
        self.assertEqual(decided["label"], "claim")

    def test_c13_check_sees_i_use_the_old_van(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "I", "what": "the old van"},
            "I use the old van for hauling.",
        )
        self.assertTrue(self.seen, decided)
        self.assertEqual(self.seen[-1], "I use the old van.")
        self.assertEqual(decided["label"], "claim")

    def test_pronoun_check_keeps_he(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "He", "what": "a green 4Runner"},
            "He drives a green 4Runner.",
            previous="My son's name is Tobin.",
        )
        self.assertTrue(self.seen, decided)
        self.assertEqual(self.seen[-1], "he drives a green 4Runner.")
        self.assertEqual(decided["label"], "claim")
        self.assertEqual(decided["parts"][0]["who"], "Tobin")

    def test_role_phrase_without_a_plain_name_stays_a_note(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "my wife", "what": "the Civic"},
            "My wife drives the Civic.",
        )
        self.assertEqual(decided["label"], "note")

    def test_role_phrase_with_a_plain_name_resolves(self) -> None:
        decided = bound.decide(
            {"predicate": "owns", "who": "my brother Cal", "what": "The Tacoma"},
            "The Tacoma belongs to my brother Cal.",
        )
        self.assertEqual(decided["label"], "claim")
        self.assertEqual(decided["parts"][0]["who"], "Cal")

    def test_kind_vehicle_tied_to_one_person_is_a_fact(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "Soren", "what": "a blue truck"},
            "Soren drives a blue truck.",
        )
        self.assertEqual(decided["label"], "claim")
        self.assertIn("blue truck", decided["parts"][0]["what"])

    def test_two_stored_vehicles_of_the_same_kind_ask(self) -> None:
        decided = bound.decide(
            {"predicate": "uses", "who": "Wren", "what": "the Ridge"},
            "Wren drives the Ridge.",
            stored=[
                {"phrase": "the Ridge", "owner": ""},
                {"phrase": "the Ridge", "owner": ""},
            ],
        )
        self.assertEqual(decided["label"], "note")
        self.assertEqual(decided.get("reason"), "which_vehicle")
        self.assertEqual(decided.get("ask"), "which ridge?")

    def test_kind_vehicle_with_no_owner_and_none_on_record_stays_a_note(self) -> None:
        decided = bound.decide(
            {"predicate": "running_state", "what": "the van"},
            "The van won't start.",
        )
        self.assertEqual(decided["label"], "note")
        self.assertEqual(decided.get("reason"), "which_vehicle")

    def test_kind_vehicle_is_found_in_the_sentence_when_what_is_empty(self) -> None:
        decided = bound.decide(
            {"predicate": "running_state", "what": ""},
            "The van won't start.",
        )
        self.assertEqual(decided["label"], "note")
        self.assertEqual(decided.get("reason"), "which_vehicle")

    def test_son_name_in_the_previous_message_resolves(self) -> None:
        self.assertEqual(
            bound.role_plain_name("my son", "", "My son's name is Tobin."),
            "Tobin",
        )

    def test_lease_and_rent_are_uses(self) -> None:
        leased = bound.decide(
            {"predicate": "uses", "who": "Wren", "what": "the van"},
            "Wren leases the van.",
        )
        self.assertEqual(leased["label"], "claim")
        self.assertEqual(leased["parts"][0]["predicate"], "uses")
        rented = bound.decide(
            {"predicate": "uses", "who": "Lina", "what": "the hatchback"},
            "Lina is renting the hatchback.",
        )
        self.assertEqual(rented["label"], "claim")
        self.assertEqual(rented["parts"][0]["predicate"], "uses")

    def test_girlfriend_is_partner_of(self) -> None:
        decided = bound.decide(
            {"predicate": "partner_of", "who": "Tamsin", "what": "Corin"},
            "Tamsin is Corin's girlfriend.",
        )
        self.assertEqual(decided["label"], "claim")
        self.assertEqual(decided["parts"][0]["predicate"], "partner_of")

    def test_sibling_stays_a_note(self) -> None:
        decided = bound.decide(
            {"predicate": "", "who": "Kell", "what": "I"},
            "Kell is my brother.",
        )
        self.assertEqual(decided["label"], "note")

    def test_speaker_is_the_self_record(self) -> None:
        decided = bound.decide(
            {"predicate": "parent_of", "who": "Ruth", "what": "me"},
            "Ruth is my mom.",
        )
        self.assertEqual(decided["label"], "claim")
        self.assertEqual(decided["parts"][0]["what"], "principal")
        self.assertNotIn("Brian", decided.get("fact") or "")

    def test_existing_principal_anchor_is_renamed_to_the_self_record(self) -> None:
        import identity
        import store

        folder = tempfile.TemporaryDirectory(prefix="p11t7p2id_", ignore_cleanup_errors=True)
        home = Path(folder.name)
        old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(home)
        try:
            conn = store.open_store(home)
            try:
                conn.execute(
                    "UPDATE entities SET name = ? WHERE id = 'principal'",
                    ("OldSpeaker",),
                )
                conn.commit()
            finally:
                conn.close()
            conn = store.open_store(home)
            try:
                name = conn.execute(
                    "SELECT name FROM entities WHERE id = 'principal'"
                ).fetchone()[0]
            finally:
                conn.close()
            self.assertEqual(name, "principal")
        finally:
            if old is None:
                os.environ.pop("HERMES_HOME", None)
            else:
                os.environ["HERMES_HOME"] = old
            folder.cleanup()

    def test_stage_one_predicates_are_on(self) -> None:
        for predicate in ("parent_of", "partner_of", "owns", "uses", "running_state", "in_shop"):
            self.assertTrue(stages.allows(predicate), predicate)
        self.assertFalse(stages.allows("leases"))
        self.assertFalse(stages.allows("friend_of"))


class Part2ScanTests(unittest.TestCase):
    def test_production_code_has_no_speaker_name(self) -> None:
        keep = after_save.PROMPT
        self.assertEqual(hashlib.sha256(keep.encode("utf-8")).hexdigest(), _KEEP_SHA)
        found = []
        for path in _MEMORY.rglob("*.py"):
            if any(part in _SKIP_DIRS for part in path.parts):
                continue
            text = path.read_text(encoding="utf-8")
            if path.name == "after_save.py":
                start = text.index("PROMPT = (")
                end = text.index("\n)\n", start) + 3
                text = text[:start] + text[end:]
            for index, line in enumerate(text.splitlines(), start=1):
                if "Brian" in line or "brian" in line:
                    found.append("%s:%d:%s" % (path.relative_to(_MEMORY), index, line.strip()))
        self.assertEqual(found, [])


class Part2ConfirmTests(unittest.TestCase):
    def test_yes_thats_right_refers_to_the_previous_message(self) -> None:
        from world import save_gate

        self.assertTrue(save_gate._refers_back("Yes, that's right."))
        self.assertFalse(save_gate._refers_back("The weather is fine."))
