"""Claim-writer attribution against the fixed corpus."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERE = Path(__file__).resolve().parent
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY), str(_HERE)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

from datetime import datetime, timedelta, timezone

import forget
import identity
import log as memlog
import store
from p11_t4_corpus import ROWS, SOURCES
import json
from world import claim_writer, memory_tools, stages

BRIAN = {"C01", "C02", "C03", "C04", "C05", "C06", "C07", "C08", "C36", "C41", "C42", "C43"}
OUTSIDE = {
    "C09", "C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18",
    "C19", "C20", "C21", "C22", "C33", "C34", "C35", "C37", "C38", "C39", "C40",
}
SPLIT = {"C29", "C30", "C31", "C32"}
MEASURED = {"C23", "C24", "C25", "C26"}
MARKER_CAUGHT = {"C27", "C28"}


class DecideTests(unittest.TestCase):
    def test_fixed_labels(self) -> None:
        measured = []
        report = []
        for row_id, line, follows, _label in ROWS:
            decision = claim_writer.decide(line, [SOURCES[follows]], coverage="present")
            report.append((row_id, decision["label"], decision["reason"]))
            if row_id in MEASURED:
                measured.append((row_id, decision["label"], decision["reason"]))
                continue
            if row_id in MARKER_CAUGHT:
                self.assertEqual(decision["label"], "not_speaker", row_id)
                self.assertEqual(decision["reason"], "reported_speech", row_id)
            elif row_id in BRIAN:
                self.assertEqual(decision["label"], "speaker", row_id)
            elif row_id in OUTSIDE:
                self.assertEqual(decision["label"], "not_speaker", row_id)
            elif row_id in SPLIT:
                self.assertEqual(decision["label"], "split", row_id)
                labels = {span["label"] for span in decision["spans"]}
                self.assertEqual(labels, {"speaker", "not_speaker"}, row_id)
        self.assertEqual(len(measured), 4)
        print("CORPUS")
        for row_id, label, reason in report:
            print(f"{row_id} {label} {reason}")
        print("PARAPHRASE_CANDIDATES", measured)

    def test_every_reported_speech_marker_matches(self) -> None:
        self.assertEqual(len(claim_writer.REPORTED_SPEECH_PHRASES), len(claim_writer.REPORTED_SPEECH))
        for phrase in claim_writer.REPORTED_SPEECH_PHRASES:
            sentence = phrase[0].upper() + phrase[1:] + " it broke."
            decision = claim_writer.decide(sentence, ["An unrelated crate arrived."], coverage="present")
            self.assertEqual(decision["label"], "not_speaker", sentence)
            self.assertEqual(decision["reason"], "reported_speech", sentence)
        heard = claim_writer.decide("Yes I heard you.", ["An unrelated crate arrived."], coverage="present")
        self.assertEqual(heard["label"], "speaker")

    def test_unknown_coverage_blocks_brian(self) -> None:
        decision = claim_writer.decide(
            "My cousin Marisol Okafor-Lind just got a puppy.",
            [SOURCES["M1"]],
            coverage="unknown",
        )
        self.assertEqual(decision["label"], "not_speaker")
        self.assertEqual(decision["reason"], "coverage_unknown")

    def test_opener_agreement_is_not_speaker(self) -> None:
        decision = claim_writer.decide(
            "Yes, remember that.",
            [SOURCES["T1"]],
            coverage="present",
            zola_context=True,
        )
        self.assertEqual(decision["label"], "not_speaker")
        self.assertNotEqual(decision["label"], "speaker")

    def test_c12_is_outside(self) -> None:
        decision = claim_writer.decide(
            "Note that I can look Thursday.",
            [SOURCES["T1"]],
            coverage="present",
        )
        self.assertEqual(decision["label"], "not_speaker")


class ProposeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4w_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        self.person = identity.propose_entity(self.conn, "Person Gamma", "person")
        self.conn.commit()

    def tearDown(self) -> None:
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _claim(self, text: str) -> dict:
        return {
            "subject_id": self.person,
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": text,
        }

    def test_brian_is_saved_only_after_commit(self) -> None:
        with stages.use_harness(("running_state",)):
            saved = claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t1",
                user_message="I left the garage door up.",
                claims=[self._claim("garage door up")],
                sources=[{"text": SOURCES["M1"], "channel": "email", "item_id": "m1", "party_id": self.person}],
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(
            self.conn.execute("SELECT source_party_id FROM claims").fetchone()[0],
            "principal",
        )

    def test_quote_is_not_speakers_claim(self) -> None:
        other = identity.propose_entity(self.conn, "Person B", "person")
        self.conn.commit()
        with stages.use_harness(("running_state",)):
            saved = claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t2",
                user_message="Note that I can look Thursday.",
                claims=[self._claim("I can look Thursday")],
                sources=[{
                    "text": SOURCES["T1"],
                    "channel": "text",
                    "item_id": "t1",
                    "party_id": other,
                    "newest_message_timestamp": (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }],
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )
        self.assertEqual(saved["status"], "saved")
        party = self.conn.execute("SELECT source_party_id FROM claims").fetchone()[0]
        self.assertNotEqual(party, "principal")

    def test_eleventh_claim_is_refused(self) -> None:
        claims = [self._claim(f"note {index}") for index in range(11)]
        with stages.use_harness(("running_state",)):
            refused = claim_writer.propose(
                self.conn,
                session_id="sess",
                turn_id="t3",
                user_message="I left the garage door up.",
                claims=claims,
                sources=[],
                coverage="present",
                prepared_generation=0,
            )
        self.assertEqual(refused["status"], "not_saved")
        self.assertEqual(refused["reason"], "cap")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_tool_schema_has_no_attribution_fields(self) -> None:
        names = [item["name"] for item in memory_tools.schemas()]
        self.assertEqual(names, ["zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"])
        blob = json.dumps(memory_tools.schemas())
        for banned in ('"source"', '"speaker"', '"channel"'):
            self.assertNotIn(banned, blob)
        raw = memory_tools.handle("zola_forget_scope", {})
        self.assertNotIn("deferred_t5", raw)
        self.assertIn("missing_scope", raw)


if __name__ == "__main__":
    unittest.main()
