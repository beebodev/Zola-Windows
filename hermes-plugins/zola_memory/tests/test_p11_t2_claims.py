"""P11-T2 claim engine, view, contracts, and forget."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import forget
import log as memlog
import store
import store_registry
import time_context
import vocabulary
from world import believed, claim_engine, contracts, stages

DAY0 = datetime(2026, 6, 3, tzinfo=timezone.utc)


def _day(n: int) -> datetime:
    return DAY0 + timedelta(days=n)


def _stamp(moment: datetime) -> str:
    return time_context.utc_stamp(moment)


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t2_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        self.conn = store.open_store(self.home)
        self.person = self._entity("person", "Person A")
        self.other = self._entity("person", "Person B")
        self.vehicle = self._entity("vehicle", "Vehicle 1")
        self.event = self._entity("event", "Event 1")
        self.place = self._entity("place", "Place 1")
        self.conn.commit()

    def tearDown(self) -> None:
        time_context.set_clock_for_tests(None)
        try:
            self.conn.close()
        except Exception:
            pass
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _entity(self, kind: str, name: str) -> str:
        entity_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, ?, ?)",
            (entity_id, name, kind, _stamp(DAY0)),
        )
        return entity_id

    def _spec(self, subject, predicate, **extra):
        spec = {
            "subject_id": subject,
            "predicate": predicate,
            "claim_kind": extra.pop("claim_kind", "relationship"),
            "source_party_id": extra.pop("source_party_id", self.person),
            "channel": extra.pop("channel", "conversation"),
            "source_ref": extra.pop("source_ref", "ref-1"),
            "lineage_root": extra.pop("lineage_root", "unknown"),
            "sensitivity": extra.pop("sensitivity", "ordinary"),
            "observed_at": extra.pop("observed_at", _stamp(DAY0)),
        }
        if "object_id" in extra:
            spec["object_kind"] = "entity"
            spec["object_entity_id"] = extra.pop("object_id")
        elif "place_id" in extra:
            spec["object_kind"] = "place"
            spec["object_entity_id"] = extra.pop("place_id")
        elif "value_date" in extra:
            spec["object_kind"] = "date"
            spec["value_date"] = extra.pop("value_date")
        else:
            spec["object_kind"] = "text"
            spec["value_text"] = extra.pop("value_text", "kept")
        spec.update(extra)
        return spec

    def _write(self, predicates, spec):
        with stages.use_harness(predicates):
            return claim_engine.write_batch(self.conn, "test-writer", [spec])


class EngineTests(_Case):
    def test_missing_source_party_or_channel_is_refused(self) -> None:
        spec = self._spec(self.vehicle, "running_state", claim_kind="condition", value_text="down")
        spec.pop("source_party_id")
        with stages.use_harness(("running_state",)):
            missing = claim_engine.write_batch(self.conn, "test-writer", [spec])
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["reason"], "missing_source_party")
        spec = self._spec(self.vehicle, "running_state", claim_kind="condition", value_text="down")
        spec["channel"] = ""
        with stages.use_harness(("running_state",)):
            channel = claim_engine.write_batch(self.conn, "test-writer", [spec])
        self.assertEqual(channel["reason"], "missing_channel")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_derived_predicate_and_long_value_are_refused(self) -> None:
        derived = self._spec(self.person, "sibling_of", object_id=self.other)
        with stages.use_harness(("sibling_of",)):
            refused = claim_engine.write_batch(self.conn, "test-writer", [derived])
        self.assertEqual(refused["reason"], "derived_predicate")
        long = self._spec(self.vehicle, "why_it_matters", claim_kind="attribute", value_text="x" * 301)
        with stages.use_harness(("why_it_matters",)):
            over = claim_engine.write_batch(self.conn, "test-writer", [long])
        self.assertEqual(over["reason"], "value_over_l1")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_stage_off_writes_nothing(self) -> None:
        spec = self._spec(self.vehicle, "running_state", claim_kind="condition", value_text="down")
        refused = claim_engine.write_batch(self.conn, "test-writer", [spec])
        self.assertEqual(refused["reason"], "stage_off")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_direct_knowledge_requires_principal(self) -> None:
        spec = self._spec(
            self.vehicle,
            "running_state",
            claim_kind="condition",
            value_text="down",
            direct_knowledge=1,
        )
        with stages.use_harness(("running_state",)):
            refused = claim_engine.write_batch(self.conn, "test-writer", [spec])
        self.assertEqual(refused["reason"], "direct_knowledge_refused")

    def test_two_occurs_at_values_both_write(self) -> None:
        first = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T17:00:00Z",
                channel="email",
                observed_at=_stamp(_day(2)),
            ),
        )
        second = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T18:00:00Z",
                source_party_id=self.other,
                channel="email",
                observed_at=_stamp(_day(3)),
                source_ref="ref-2",
            ),
        )
        self.assertTrue(first["ok"] and second["ok"])
        view = believed.believed(self.conn, self.event, "occurs_at", at=_day(4))
        self.assertEqual(view["state"], "disputed")
        self.assertEqual(view["value"], None)
        self.assertCountEqual(view["named"], first["claim_ids"] + second["claim_ids"])

    def test_same_source_update_supersedes(self) -> None:
        opened = self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=self.vehicle, claim_kind="relationship"),
        )
        target = opened["claim_ids"][0]
        with stages.use_harness(("owns",)):
            updated = claim_engine.update_claim(
                self.conn,
                "test-writer",
                target,
                self._spec(self.person, "owns", object_id=self.vehicle, source_ref="ref-2"),
            )
        self.assertTrue(updated["ok"], updated)
        old = self.conn.execute(
            "SELECT record_state, source_party_id FROM claims WHERE id = ?",
            (target,),
        ).fetchone()
        self.assertEqual(old["record_state"], "superseded")
        link = self.conn.execute(
            "SELECT link_kind, to_claim_id FROM claim_links WHERE from_claim_id = ?",
            (updated["claim_ids"][0],),
        ).fetchone()
        self.assertEqual(link["link_kind"], "supersedes")
        self.assertEqual(link["to_claim_id"], target)

    def test_other_source_does_not_supersede(self) -> None:
        opened = self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=self.vehicle),
        )
        with stages.use_harness(("owns",)):
            refused = claim_engine.update_claim(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                self._spec(self.person, "owns", object_id=self.vehicle, source_party_id=self.other),
            )
        self.assertEqual(refused["reason"], "same_source_required")
        with stages.use_harness(("owns",)):
            disputed = claim_engine.record_dispute(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                self._spec(self.other, "owns", object_id=self.vehicle, source_party_id=self.other),
            )
        self.assertTrue(disputed["ok"], disputed)
        state = self.conn.execute(
            "SELECT record_state FROM claims WHERE id = ?",
            (opened["claim_ids"][0],),
        ).fetchone()[0]
        self.assertEqual(state, "active")
        view = believed.believed(self.conn, self.other, "owns", at=_day(1))
        self.assertIn(disputed["claim_ids"][0], view["named"])

    def test_correct_keeps_the_original_source(self) -> None:
        opened = self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=self.vehicle),
        )
        target = opened["claim_ids"][0]
        with stages.use_harness(("owns",)):
            corrected = claim_engine.correct(
                self.conn,
                "test-writer",
                target,
                self._spec(
                    self.person,
                    "owns",
                    object_id=self.vehicle,
                    source_party_id="principal",
                    source_ref="ref-b",
                ),
            )
        self.assertTrue(corrected["ok"], corrected)
        old_source = self.conn.execute(
            "SELECT source_party_id FROM claims WHERE id = ?",
            (target,),
        ).fetchone()[0]
        self.assertEqual(old_source, self.person)

    def test_sold_in_june_closes_owns_and_keeps_history(self) -> None:
        opened = self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=self.vehicle, observed_at=_stamp(_day(0))),
        )
        with stages.use_harness(("owns", "why_it_matters")):
            closed = claim_engine.end_relationship(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                self._spec(
                    self.vehicle,
                    "why_it_matters",
                    claim_kind="event",
                    value_text="sold",
                    observed_at=_stamp(_day(10)),
                    source_ref="ref-sold",
                ),
                self._spec(
                    self.person,
                    "owns",
                    object_id=self.vehicle,
                    valid_to=_stamp(_day(27)),
                    valid_to_basis="stated",
                    observed_at=_stamp(_day(10)),
                    source_ref="ref-owns-end",
                ),
            )
        self.assertTrue(closed["ok"], closed)
        rows = believed.history(self.conn, self.person, "owns")
        self.assertEqual(len(rows), 2)
        ended = [row for row in rows if row["valid_to"]]
        self.assertEqual(len(ended), 1)
        current = believed.believed(self.conn, self.person, "owns", at=_day(40))
        self.assertEqual(current["state"], "unknown")


class UndoTests(_Case):
    def _condition(self):
        return self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="not_running",
                observed_at=_stamp(DAY0),
                valid_from=_stamp(DAY0),
                valid_from_basis="stated",
                source_ref="ref-day0",
            ),
        )

    def _close(self, target):
        with stages.use_harness(("running_state", "why_it_matters")):
            return claim_engine.end_relationship(
                self.conn,
                "test-writer",
                target,
                self._spec(
                    self.vehicle,
                    "why_it_matters",
                    claim_kind="event",
                    value_text="repaired",
                    observed_at=_stamp(_day(8)),
                    source_ref="ref-event",
                ),
                self._spec(
                    self.vehicle,
                    "running_state",
                    claim_kind="condition",
                    value_text="running",
                    valid_to=_stamp(_day(8)),
                    valid_to_basis="stated",
                    observed_at=_stamp(_day(8)),
                    source_ref="ref-close",
                ),
            )

    def test_undo_reverses_both_records(self) -> None:
        time_context.set_clock_for_tests(lambda: _day(8))
        opened = self._condition()
        closed = self._close(opened["claim_ids"][0])
        undone = claim_engine.undo_batch(self.conn, closed["batch_id"], "undo-writer")
        self.assertTrue(undone["ok"], undone)
        event_id = closed["claim_ids"][0]
        event = self.conn.execute(
            "SELECT record_state FROM claims WHERE id = ?",
            (event_id,),
        ).fetchone()
        self.assertEqual(event["record_state"], "retracted")
        reopened = self.conn.execute(
            "SELECT source_party_id, observed_at, writer, value_text, record_state "
            "FROM claims WHERE id = ?",
            (undone["claim_ids"][1],),
        ).fetchone()
        self.assertEqual(reopened["record_state"], "active")
        self.assertEqual(reopened["value_text"], "not_running")
        self.assertEqual(reopened["source_party_id"], self.person)
        self.assertEqual(reopened["observed_at"], _stamp(DAY0))
        self.assertEqual(reopened["writer"], "undo-writer")
        batch = self.conn.execute(
            "SELECT undone_at, undo_reason, batch_kind FROM claim_batches WHERE id = ?",
            (closed["batch_id"],),
        ).fetchone()
        self.assertIsNotNone(batch["undone_at"])
        self.assertEqual(batch["undo_reason"], "undone_by_brian")
        links = self.conn.execute(
            "SELECT to_claim_id FROM claim_links WHERE link_kind = 'supersedes' "
            "AND from_claim_id = ?",
            (undone["claim_ids"][1],),
        ).fetchone()
        self.assertEqual(links["to_claim_id"], closed["claim_ids"][1])
        history = believed.history(self.conn, self.vehicle, "running_state")
        active = [row for row in history if row["record_state"] == "active"]
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["value"], "not_running")
        self.assertEqual(active[0]["observed_at"], _stamp(DAY0))

    def test_undo_restores_the_prior_belief(self) -> None:
        time_context.set_clock_for_tests(lambda: _day(8))
        self._condition()
        before = believed.believed(self.conn, self.vehicle, "running_state", at=_day(8))
        self.assertEqual(before["state"], "uncertain")
        self.assertEqual(before["reason"], "no_news_days=8")
        self.assertEqual(before["value"], "not_running")
        opened = self.conn.execute(
            "SELECT id, batch_id FROM claims WHERE predicate = 'running_state'"
        ).fetchone()
        closed = self._close(opened["id"])
        undone = claim_engine.undo_batch(self.conn, closed["batch_id"], "undo-writer")
        self.assertTrue(undone["ok"], undone)
        after = believed.believed(self.conn, self.vehicle, "running_state", at=_day(8))
        self.assertEqual(after["state"], before["state"])
        self.assertEqual(after["reason"], before["reason"])
        self.assertEqual(after["value"], before["value"])
        later = believed.believed(self.conn, self.vehicle, "running_state", at=_day(11))
        self.assertEqual(later["state"], "expired")
        self.assertEqual(later["reason"], "window_elapsed")

    def test_undo_refuses_after_a_later_revision(self) -> None:
        opened = self._condition()
        closed = self._close(opened["claim_ids"][0])
        revision_id = closed["claim_ids"][1]
        with stages.use_harness(("running_state",)):
            later = claim_engine.update_claim(
                self.conn,
                "test-writer",
                revision_id,
                self._spec(
                    self.vehicle,
                    "running_state",
                    claim_kind="condition",
                    value_text="waiting",
                    observed_at=_stamp(_day(9)),
                    source_ref="ref-later",
                ),
            )
        self.assertTrue(later["ok"], later)
        before = self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        refused = claim_engine.undo_batch(self.conn, closed["batch_id"], "undo-writer")
        self.assertEqual(refused["reason"], "undo_refused_later_revision")
        self.assertIn(later["claim_ids"][0], refused["blocking_ids"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], before)
        row = self.conn.execute(
            "SELECT record_state, value_text FROM claims WHERE id = ?",
            (later["claim_ids"][0],),
        ).fetchone()
        self.assertEqual(row["record_state"], "active")
        self.assertEqual(row["value_text"], "waiting")
        marked = self.conn.execute(
            "SELECT undone_at FROM claim_batches WHERE id = ?",
            (closed["batch_id"],),
        ).fetchone()
        self.assertIsNone(marked["undone_at"])
        text = (self.home / "logs" / "zola_memory.log").read_text(encoding="utf-8")
        self.assertIn("zola_memory.claim_undo_refused", text)
        self.assertIn("undo_refused_later_revision", text)
        self.assertNotIn("waiting", text)

    def test_undo_refuses_after_forget(self) -> None:
        opened = self._write(
            ("owns", "why_it_matters"),
            self._spec(self.person, "owns", object_id=self.vehicle),
        )
        # A second claim in the same batch is added by a direct second write; forget one.
        first = opened["claim_ids"][0]
        batch_id = opened["batch_id"]
        self.conn.execute("DELETE FROM claims WHERE id = ?", (first,))
        self.conn.execute("DELETE FROM claim_links WHERE from_claim_id = ? OR to_claim_id = ?", (first, first))
        self.conn.commit()
        refused = claim_engine.undo_batch(self.conn, batch_id, "undo-writer")
        self.assertEqual(refused["reason"], "undo_refused_forgotten")
        self.assertEqual(refused["blocking_ids"], [first])
        self.assertIsNone(
            self.conn.execute("SELECT id FROM claims WHERE id = ?", (first,)).fetchone()
        )
        self.assertIsNone(
            self.conn.execute(
                "SELECT undone_at FROM claim_batches WHERE id = ?",
                (batch_id,),
            ).fetchone()["undone_at"]
        )

    def test_batch_row_survives_until_every_claim_is_gone(self) -> None:
        with stages.use_harness(("owns", "uses")):
            written = claim_engine.write_batch(
                self.conn,
                "test-writer",
                [
                    self._spec(self.person, "owns", object_id=self.vehicle),
                    self._spec(self.other, "uses", object_id=self.vehicle, source_party_id=self.other),
                ],
            )
        self.assertTrue(written["ok"], written)
        self.conn.execute("DELETE FROM claims WHERE id = ?", (written["claim_ids"][0],))
        self.conn.execute(
            "DELETE FROM claim_batches WHERE NOT EXISTS ("
            "SELECT 1 FROM claims WHERE claims.batch_id = claim_batches.id)"
        )
        self.conn.commit()
        self.assertIsNotNone(
            self.conn.execute("SELECT id FROM claims WHERE id = ?", (written["claim_ids"][1],)).fetchone()
        )
        self.assertIsNotNone(
            self.conn.execute(
                "SELECT id FROM claim_batches WHERE id = ?",
                (written["batch_id"],),
            ).fetchone()
        )
        self.conn.execute("DELETE FROM claims WHERE id = ?", (written["claim_ids"][1],))
        self.conn.execute(
            "DELETE FROM claim_batches WHERE NOT EXISTS ("
            "SELECT 1 FROM claims WHERE claims.batch_id = claim_batches.id)"
        )
        self.conn.commit()
        self.assertIsNone(
            self.conn.execute(
                "SELECT id FROM claim_batches WHERE id = ?",
                (written["batch_id"],),
            ).fetchone()
        )

    def test_undo_refuses_an_undone_batch_and_an_undo_batch(self) -> None:
        opened = self._condition()
        closed = self._close(opened["claim_ids"][0])
        first = claim_engine.undo_batch(self.conn, closed["batch_id"], "undo-writer")
        self.assertTrue(first["ok"], first)
        again = claim_engine.undo_batch(self.conn, closed["batch_id"], "undo-writer")
        self.assertEqual(again["reason"], "undo_refused_already_undone")
        nested = claim_engine.undo_batch(self.conn, first["batch_id"], "undo-writer")
        self.assertEqual(nested["reason"], "undo_refused_undo_batch")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM claims WHERE batch_id = ?",
                (first["batch_id"],),
            ).fetchone()[0],
            2,
        )


class ViewTests(_Case):
    def test_runner_day8_uncertain_day11_expired(self) -> None:
        self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="not_running",
                observed_at=_stamp(DAY0),
                valid_from=_stamp(DAY0),
                valid_from_basis="stated",
            ),
        )
        day8 = believed.believed(self.conn, self.vehicle, "running_state", at=_day(8))
        self.assertEqual(day8["state"], "uncertain")
        self.assertEqual(day8["reason"], "no_news_days=8")
        self.assertEqual(day8["value"], "not_running")
        self.assertIsNotNone(day8["about_time"])
        day11 = believed.believed(self.conn, self.vehicle, "running_state", at=_day(11))
        self.assertEqual(day11["state"], "expired")
        self.assertEqual(day11["reason"], "window_elapsed")

    def test_agreeing_sources_are_not_a_dispute(self) -> None:
        first = self._write(
            ("friend_of",),
            self._spec(self.person, "friend_of", object_id=self.other),
        )
        second = self._write(
            ("friend_of",),
            self._spec(
                self.person,
                "friend_of",
                object_id=self.other,
                source_party_id=self.other,
                source_ref="ref-2",
            ),
        )
        view = believed.believed(self.conn, self.person, "friend_of", at=_day(1))
        self.assertEqual(view["state"], "uncertain")
        self.assertEqual(view["reason"], "agreed_not_independent")
        self.assertEqual(view["independent_lineages"], 0)
        self.assertCountEqual(view["named"], first["claim_ids"] + second["claim_ids"])

    def test_calendar_outranks_a_newer_email(self) -> None:
        email = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T18:00:00Z",
                channel="email",
                observed_at=_stamp(_day(5)),
                source_ref="ref-mail",
            ),
        )
        calendar = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T17:00:00Z",
                channel="calendar",
                observed_at=_stamp(_day(1)),
                source_party_id=self.other,
                source_ref="ref-cal",
                lineage_root="cal-root",
            ),
        )
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
            "support_role, batch_id, created_at) VALUES (?, ?, ?, 'disputes', "
            "NULL, ?, ?)",
            (
                "link-cal",
                calendar["claim_ids"][0],
                email["claim_ids"][0],
                calendar["batch_id"],
                _stamp(_day(1)),
            ),
        )
        self.conn.commit()
        view = believed.believed(self.conn, self.event, "occurs_at", at=_day(6))
        self.assertEqual(view["state"], "established")
        self.assertEqual(view["reason"], "pr4_outranks")
        self.assertEqual(view["value"], "2026-06-03T17:00:00Z")
        self.assertIn(email["claim_ids"][0], view["named"])
        self.assertIn(calendar["claim_ids"][0], view["named"])

    def test_owns_two_vehicles_is_not_a_contradiction(self) -> None:
        second = self._entity("vehicle", "Vehicle 2")
        self.conn.commit()
        self._write(("owns",), self._spec(self.person, "owns", object_id=self.vehicle))
        self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=second, source_ref="ref-2"),
        )
        view = believed.believed(self.conn, self.person, "owns", at=_day(1))
        self.assertNotEqual(view["state"], "disputed")

    def test_pr_rules_and_echo(self) -> None:
        self.assertFalse(believed.pr2_promotes({}))
        self.assertFalse(believed.pr3_promotes([]))
        self.assertIsNone(believed.pr5_weight({}))
        self.assertFalse(believed.pr6_promotes([]))
        self.assertFalse(believed.pr7_promotes({}))
        self.assertFalse(believed.pr8_promotes({}))
        self.assertFalse(believed.e1_adds_lineage({}))
        opened = self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="not_running",
                observed_at=_stamp(_day(1)),
                lineage_root="root-1",
            ),
        )
        echo = self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="not_running",
                source_party_id="principal",
                observed_at=_stamp(_day(1)),
                lineage_root="root-1",
                source_ref="ref-echo",
            ),
        )
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
            "support_role, batch_id, created_at) VALUES (?, ?, ?, 'supports', "
            "'echo', ?, ?)",
            (
                "link-echo",
                echo["claim_ids"][0],
                opened["claim_ids"][0],
                echo["batch_id"],
                _stamp(_day(1)),
            ),
        )
        self.conn.commit()
        view = believed.believed(self.conn, self.vehicle, "running_state", at=_day(1))
        self.assertEqual(view["state"], "established")
        self.assertEqual(view["reason"], "pr1_confirmed")
        self.assertEqual(view["independent_lineages"], 0)
        guess = self._write(
            ("why_it_matters",),
            self._spec(
                self.vehicle,
                "why_it_matters",
                claim_kind="inference",
                value_text="guess",
                source_ref="ref-guess",
            ),
        )
        inferred = believed.believed(self.conn, self.vehicle, "why_it_matters", at=_day(1))
        self.assertNotEqual(inferred["state"], "established")
        self.assertTrue(guess["ok"])

    def test_unknown_lineage_is_not_independent(self) -> None:
        self._write(("knows",), self._spec(self.person, "knows", object_id=self.other, lineage_root="unknown"))
        self._write(
            ("knows",),
            self._spec(
                self.person,
                "knows",
                object_id=self.other,
                source_party_id=self.other,
                lineage_root="unknown",
                source_ref="ref-2",
            ),
        )
        view = believed.believed(self.conn, self.person, "knows", at=_day(1))
        self.assertEqual(view["independent_lineages"], 0)
        self.assertNotEqual(view["state"], "established")

    def test_full_or_half_unknown_is_not_half_sibling(self) -> None:
        child_a = self._entity("person", "Person C")
        child_b = self._entity("person", "Person D")
        self.conn.commit()
        self._write(("parent_of",), self._spec(self.person, "parent_of", object_id=child_a))
        self._write(
            ("parent_of",),
            self._spec(self.person, "parent_of", object_id=child_b, source_ref="ref-2"),
        )
        rows = believed.derived(self.conn, child_a, at=_day(1))
        unknown = [
            row for row in rows
            if row["predicate"] == "sibling_of" and row["detail"] == "full_or_half_unknown"
        ]
        half = [row for row in rows if row["predicate"] == "half_sibling_of"]
        self.assertEqual(len(unknown), 1)
        self.assertEqual(unknown[0]["object_id"], child_b)
        self.assertTrue(unknown[0]["from_claim_ids"])
        self.assertEqual(unknown[0]["state"], "uncertain")
        self.assertEqual(half, [])

    def test_full_sibling_and_half_sibling_and_grandparent(self) -> None:
        parent_b = self._entity("person", "Person E")
        child_a = self._entity("person", "Person F")
        child_b = self._entity("person", "Person G")
        other_parent = self._entity("person", "Person H")
        grandchild = self._entity("person", "Person I")
        self.conn.commit()
        for child, source_ref in ((child_a, "ref-a1"), (child_b, "ref-b1")):
            self._write(
                ("parent_of",),
                self._spec(self.person, "parent_of", object_id=child, source_ref=source_ref),
            )
            self._write(
                ("parent_of",),
                self._spec(
                    parent_b,
                    "parent_of",
                    object_id=child,
                    source_party_id=parent_b,
                    source_ref=source_ref + "b",
                ),
            )
        full = [
            row for row in believed.derived(self.conn, child_a, at=_day(1))
            if row["predicate"] == "sibling_of" and row["detail"] == "full"
        ]
        self.assertEqual(len(full), 1)
        self.assertEqual(full[0]["object_id"], child_b)
        half_child = self._entity("person", "Person J")
        self.conn.commit()
        self._write(
            ("parent_of",),
            self._spec(self.person, "parent_of", object_id=half_child, source_ref="ref-h1"),
        )
        self._write(
            ("parent_of",),
            self._spec(
                other_parent,
                "parent_of",
                object_id=half_child,
                source_party_id=other_parent,
                source_ref="ref-h2",
            ),
        )
        # child_a has two parents; half_child shares self.person and has a different other parent.
        # Give child_a only... child_a already has two parents including self.person and parent_b.
        # Shared is self.person, only_mine is parent_b, only_theirs is other_parent. That is half.
        half = [
            row for row in believed.derived(self.conn, child_a, at=_day(1))
            if row["predicate"] == "half_sibling_of" and row["object_id"] == half_child
        ]
        self.assertEqual(len(half), 1)
        self._write(
            ("parent_of",),
            self._spec(child_a, "parent_of", object_id=grandchild, source_ref="ref-g"),
        )
        grands = [
            row for row in believed.derived(self.conn, self.person, at=_day(1))
            if row["predicate"] == "grandparent_of" and row["object_id"] == grandchild
        ]
        self.assertEqual(len(grands), 1)
        self.assertGreaterEqual(len(grands[0]["from_claim_ids"]), 2)
        stored = self.conn.execute(
            "SELECT COUNT(*) FROM claims WHERE predicate = 'grandparent_of'"
        ).fetchone()[0]
        self.assertEqual(stored, 0)

    def test_contracts_cover_every_stored_predicate_and_condition(self) -> None:
        expected = set(vocabulary.STORED_PREDICATES) | set(vocabulary.CONDITIONS)
        self.assertEqual(set(contracts.predicates()), expected)
        self.assertTrue(set(vocabulary.CONDITIONS).isdisjoint(vocabulary.STORED_PREDICATES))
        self.assertEqual(contracts.contract("owns")["cardinality"], "many")
        self.assertEqual(contracts.contract("occurs_at")["cardinality"], "one")
        self.assertEqual(contracts.contract("occurs_at")["contradiction"], "one_current")
        self.assertEqual(contracts.contract("owns")["contradiction"], "none")
        self.assertEqual(contracts.freshness_seconds("running_state"), 10 * 86400)
        self.assertEqual(contracts.freshness_seconds("located_at"), 6 * 3600)
        self.assertIsNone(contracts.freshness_seconds("parent_of"))
        for predicate in expected:
            row = contracts.contract(predicate)
            self.assertIn(row["cardinality"], ("one", "many"))
            self.assertTrue(row["subject_kinds"])


class ForgetTests(_Case):
    def test_forget_entity_removes_claims_as_subject_and_object(self) -> None:
        self._write(("owns",), self._spec(self.person, "owns", object_id=self.vehicle))
        self._write(
            ("owns",),
            self._spec(self.other, "owns", object_id=self.person, source_party_id=self.other, source_ref="ref-obj"),
        )
        self.conn.commit()
        forget._delete_claims_for_entity(self.conn, self.person)
        self.conn.commit()
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM claims WHERE subject_id = ? OR object_entity_id = ?",
                (self.person, self.person),
            ).fetchone()[0],
            0,
        )
        anchors = {
            row[0]
            for row in self.conn.execute(
                "SELECT id FROM entities WHERE id IN ('self', 'principal')"
            )
        }
        self.assertEqual(anchors, {"self", "principal"})

    def test_planted_wrong_forget_key_fails(self) -> None:
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, "
            "batch_kind, claim_ids) VALUES ('b-plant', 'test', ?, NULL, NULL, 'write', '[]')",
            (_stamp(DAY0),),
        )
        self.conn.execute(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "'c-plant', 'entity', ?, 'why_it_matters', 'text', NULL, NULL, ?, NULL, NULL, "
            "'attribute', 'principal', 'conversation', 'ref-plant', 'unknown', ?, "
            "NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', 'active', 'ordinary', "
            "'test', 'b-plant', 0, NULL)",
            (self.person, "Person A", _stamp(DAY0)),
        )
        self.conn.commit()
        copied = [dict(obj) for obj in store_registry.objects("memory") if obj["name"] == "claims"]
        copied[0]["forget_key"] = "session_id"
        from tests.test_p11_t0_registry import assert_marker_gone

        with self.assertRaises(AssertionError) as caught:
            assert_marker_gone(self.conn, "memory", "Person A", copied)
        self.assertIn("wrong forget key", str(caught.exception))
        print("DEMO forget key:", caught.exception)


class TimingTests(_Case):
    def test_believed_timing_on_the_large_scratch_store(self) -> None:
        now = _stamp(DAY0)
        entities = []
        for index in range(500):
            entity_id = f"ent-{index}"
            entities.append(entity_id)
            self.conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
                (entity_id, f"Person {index}", now),
            )
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, "
            "batch_kind, claim_ids) VALUES ('b-time', 'test', ?, NULL, NULL, 'write', '[]')",
            (now,),
        )
        rows = []
        for entity_id in entities:
            for step in range(10):
                rows.append(
                (
                    f"c-{entity_id}-{step}",
                    entity_id,
                    "kept" if step == 0 else "later",
                    now,
                    "superseded" if step else "active",
                )
                )
        self.conn.executemany(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "?, 'entity', ?, 'why_it_matters', 'text', NULL, NULL, ?, NULL, NULL, "
            "'attribute', 'principal', 'conversation', 'ref-time', 'unknown', ?, "
            "NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', ?, 'ordinary', "
            "'test', 'b-time', 0, NULL)",
            rows,
        )
        self.conn.commit()
        subject = entities[0]
        believed.believed(self.conn, subject, "why_it_matters", at=_day(1))
        samples = []
        for _ in range(30):
            started = time.perf_counter()
            believed.believed(self.conn, subject, "why_it_matters", at=_day(1))
            samples.append(time.perf_counter() - started)
        samples.sort()
        p50 = samples[len(samples) // 2]
        p95 = samples[int(len(samples) * 0.95) - 1]
        worst = samples[-1]
        print(f"TIMING believed p50={p50:.6f}s p95={p95:.6f}s max={worst:.6f}s")
        self.assertLessEqual(p95, 0.05, p95)
        self.assertGreaterEqual(
            self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0],
            5000,
        )


if __name__ == "__main__":
    unittest.main()
