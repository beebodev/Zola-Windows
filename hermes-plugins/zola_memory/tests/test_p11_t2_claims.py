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
import identity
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

    def _undo(self, batch_id, party=None):
        return claim_engine.undo_batch(
            self.conn,
            batch_id,
            "undo-writer",
            source_party_id=party or self.other,
            channel="conversation",
            source_ref="ref-undo",
        )

    def _event_claims(self, vehicle_id, when):
        event_id = identity.propose_entity(self.conn, "Event 1", "event")
        self.conn.commit()
        about = self._spec(
            event_id,
            "about",
            claim_kind="event",
            object_id=vehicle_id,
            observed_at=when,
            source_ref="ref-about",
        )
        occurs = self._spec(
            event_id,
            "occurs_at",
            claim_kind="event",
            value_date=when,
            observed_at=when,
            source_ref="ref-when",
        )
        return event_id, [about, occurs]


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
        spec = self._spec(self.person, "friend_of", object_id=self.other)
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
            ("partner_of",),
            self._spec(self.person, "partner_of", object_id=self.other),
        )
        with stages.use_harness(("partner_of",)):
            refused = claim_engine.update_claim(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                self._spec(
                    self.person,
                    "partner_of",
                    object_id=self.other,
                    source_party_id=self.other,
                ),
            )
        self.assertEqual(refused["reason"], "same_source_required")
        third = self._entity("person", "Person C")
        self.conn.commit()
        with stages.use_harness(("partner_of",)):
            disputed = claim_engine.record_dispute(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                self._spec(
                    self.person,
                    "partner_of",
                    object_id=third,
                    source_party_id=self.other,
                    source_ref="ref-2",
                ),
            )
        self.assertTrue(disputed["ok"], disputed)
        state = self.conn.execute(
            "SELECT record_state FROM claims WHERE id = ?",
            (opened["claim_ids"][0],),
        ).fetchone()[0]
        self.assertEqual(state, "active")
        view = believed.believed(self.conn, self.person, "partner_of", at=_day(1))
        self.assertEqual(view["state"], "disputed")
        self.assertCountEqual(view["named"], opened["claim_ids"] + disputed["claim_ids"])

    def test_caller_supplied_id_is_refused(self) -> None:
        spec = self._spec(self.person, "knows", object_id=self.other)
        spec["id"] = "caller-picked"
        with stages.use_harness(("knows",)):
            refused = claim_engine.write_batch(self.conn, "test-writer", [spec])
        self.assertEqual(refused["reason"], "caller_id_refused")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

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
        _event_id, events = self._event_claims(self.vehicle, _stamp(_day(27)))
        with stages.use_harness(("owns", "about", "occurs_at")):
            closed = claim_engine.end_relationship(
                self.conn,
                "test-writer",
                opened["claim_ids"][0],
                events,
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
        self.assertEqual(len(current), 1)
        self.assertEqual(current[0]["reason"], "ended")
        self.assertEqual(current[0]["valid_to"], _stamp(_day(27)))
        self.assertEqual(current[0]["named"], [ended[0]["id"]])
        self.assertNotEqual(current[0]["reason"], "no_evidence")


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
        self.event_id, events = self._event_claims(self.vehicle, _stamp(_day(8)))
        with stages.use_harness(("running_state", "about", "occurs_at")):
            return claim_engine.end_relationship(
                self.conn,
                "test-writer",
                target,
                events,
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
        undone = self._undo(closed["batch_id"])
        self.assertTrue(undone["ok"], undone)
        history = believed.history(self.conn, self.vehicle, "running_state")
        original = [
            row for row in history
            if row["value"] == "not_running" and row["record_state"] == "superseded"
        ]
        closing = [row for row in history if row["value"] == "running"]
        reopened = [
            row for row in history
            if row["record_state"] == "active" and row["value"] == "not_running"
        ]
        self.assertEqual(len(original), 1)
        self.assertEqual(original[0]["source_party_id"], self.person)
        self.assertEqual(len(closing), 1)
        self.assertEqual(closing[0]["record_state"], "superseded")
        self.assertEqual(closing[0]["undo_reason"], "undone_by_speaker")
        self.assertIsNotNone(closing[0]["undone_at"])
        self.assertEqual(len(reopened), 1)
        self.assertEqual(reopened[0]["source_party_id"], self.person)
        self.assertEqual(reopened[0]["observed_at"], _stamp(DAY0))
        self.assertEqual(reopened[0]["writer"], "undo-writer")
        self.assertEqual(reopened[0]["batch_kind"], "undo")
        self.assertTrue(
            any(link["link_kind"] == "supersedes" for link in reopened[0]["outgoing_links"])
        )
        event_history = believed.history(self.conn, self.event_id, "occurs_at")
        retraction = [
            row for row in event_history
            if any(link["link_kind"] == "retracts" for link in row["outgoing_links"])
        ]
        retracted = [row for row in event_history if row["record_state"] == "retracted"]
        self.assertEqual(len(retraction), 1)
        self.assertEqual(retraction[0]["source_party_id"], self.other)
        self.assertEqual(retraction[0]["source_ref"], "ref-undo")
        self.assertEqual(retraction[0]["batch_kind"], "undo")
        self.assertEqual(len(retracted), 1)
        self.assertNotEqual(retracted[0]["source_party_id"], retraction[0]["source_party_id"])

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
        undone = self._undo(closed["batch_id"])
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
        revision_id = self.conn.execute(
            "SELECT id FROM claims WHERE batch_id = ? AND predicate = 'running_state'",
            (closed["batch_id"],),
        ).fetchone()[0]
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
        refused = self._undo(closed["batch_id"])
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
        refused = self._undo(batch_id)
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
        first = self._undo(closed["batch_id"])
        self.assertTrue(first["ok"], first)
        again = self._undo(closed["batch_id"])
        self.assertEqual(again["reason"], "undo_refused_already_undone")
        nested = self._undo(first["batch_id"])
        self.assertEqual(nested["reason"], "undo_refused_undo_batch")
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM claims WHERE batch_id = ?",
                (first["batch_id"],),
            ).fetchone()[0],
            3,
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
        self.assertEqual(len(view), 1)
        self.assertEqual(view[0]["state"], "uncertain")
        self.assertEqual(view[0]["reason"], "agreed_not_independent")
        self.assertEqual(view[0]["independent_lineages"], 0)
        self.assertCountEqual(view[0]["named"], first["claim_ids"] + second["claim_ids"])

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
        self.assertEqual(len(view), 2)
        self.assertTrue(all(item["state"] != "disputed" for item in view))

    def test_pr_rules_and_echo(self) -> None:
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

    def _confirm(self, target_id, source_id, lineage, when):
        confirmation = self._write(
            ("why_it_matters",),
            self._spec(
                self.vehicle,
                "why_it_matters",
                claim_kind="statement",
                value_text="confirmed",
                source_party_id="principal",
                lineage_root=lineage,
                observed_at=when,
                source_ref="ref-confirm",
            ),
        )
        self.conn.execute(
            "INSERT INTO claim_links (id, from_claim_id, to_claim_id, link_kind, "
            "support_role, batch_id, created_at) VALUES (?, ?, ?, 'supports', "
            "'confirmation', ?, ?)",
            (
                "link-" + target_id[:8],
                confirmation["claim_ids"][0],
                target_id,
                confirmation["batch_id"],
                when,
            ),
        )
        self.conn.commit()
        return confirmation

    def test_confirmation_establishes_inference_and_outside_claim(self) -> None:
        guess = self._write(
            ("why_it_matters",),
            self._spec(
                self.vehicle,
                "why_it_matters",
                claim_kind="inference",
                value_text="guess",
                lineage_root="root-inf",
                observed_at=_stamp(_day(1)),
                source_ref="ref-guess",
            ),
        )
        alone = believed.believed(self.conn, self.vehicle, "why_it_matters", at=_day(1))
        self.assertNotEqual(alone["state"], "established")
        self._confirm(guess["claim_ids"][0], self.person, "root-inf", _stamp(_day(1)))
        confirmed = believed.believed(self.conn, self.vehicle, "why_it_matters", at=_day(1))
        self.assertEqual(confirmed["state"], "established")
        self.assertEqual(confirmed["reason"], "pr1_confirmed")
        outside = self._write(
            ("why_it_matters",),
            self._spec(
                "principal",
                "why_it_matters",
                claim_kind="statement",
                value_text="outside",
                source_party_id=self.person,
                lineage_root="root-out",
                observed_at=_stamp(_day(1)),
                source_ref="ref-out",
            ),
        )
        blocked = believed.believed(self.conn, "principal", "why_it_matters", at=_day(1))
        self.assertNotEqual(blocked["state"], "established")
        self._confirm(outside["claim_ids"][0], "principal", "root-out", _stamp(_day(1)))
        # The confirmation row is also why_it_matters on the vehicle, not on principal.
        promoted = believed.believed(self.conn, "principal", "why_it_matters", at=_day(1))
        self.assertEqual(promoted["state"], "established")
        self.assertEqual(promoted["reason"], "pr1_confirmed")

    def test_sensitive_calendar_and_repeated_source(self) -> None:
        self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T17:00:00Z",
                channel="calendar",
                sensitivity="sensitive",
                observed_at=_stamp(_day(1)),
                source_ref="ref-cal",
            ),
        )
        view = believed.believed(self.conn, self.event, "occurs_at", at=_day(1))
        self.assertEqual(view["state"], "uncertain")
        self.assertEqual(view["reason"], "pr7_never")
        for step in range(3):
            self._write(
                ("friend_of",),
                self._spec(
                    self.person,
                    "friend_of",
                    object_id=self.other,
                    source_ref=f"ref-rep-{step}",
                    observed_at=_stamp(_day(1)),
                ),
            )
        repeated = believed.believed(self.conn, self.person, "friend_of", at=_day(1))
        self.assertEqual(repeated[0]["state"], "uncertain")

    def test_direct_knowledge_outranks_calendar(self) -> None:
        calendar = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T17:00:00Z",
                channel="calendar",
                source_party_id=self.other,
                observed_at=_stamp(_day(1)),
                source_ref="ref-cal",
            ),
        )
        brian = self._write(
            ("occurs_at",),
            self._spec(
                self.event,
                "occurs_at",
                claim_kind="attribute",
                value_date="2026-06-03T18:00:00Z",
                source_party_id="principal",
                direct_knowledge=1,
                observed_at=_stamp(_day(2)),
                source_ref="ref-brian",
            ),
        )
        view = believed.believed(self.conn, self.event, "occurs_at", at=_day(2))
        self.assertEqual(view["value"], "2026-06-03T18:00:00Z")
        self.assertEqual(view["state"], "uncertain")
        self.assertEqual(view["reason"], "pr2_gate_closed")
        self.assertIn(calendar["claim_ids"][0], view["named"])
        self.assertIn(brian["claim_ids"][0], view["named"])

    def test_freshness_uses_the_newest_news(self) -> None:
        self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="down",
                source_party_id="principal",
                direct_knowledge=1,
                observed_at=_stamp(DAY0),
                valid_from=_stamp(DAY0),
                valid_from_basis="stated",
                source_ref="ref-b0",
            ),
        )
        expired = believed.believed(self.conn, self.vehicle, "running_state", at=_day(11))
        self.assertEqual(expired["state"], "expired")
        self.assertEqual(expired["reason"], "window_elapsed")
        self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="down",
                observed_at=_stamp(_day(9)),
                valid_from=_stamp(_day(9)),
                valid_from_basis="stated",
                source_ref="ref-d9",
            ),
        )
        held = believed.believed(self.conn, self.vehicle, "running_state", at=_day(11))
        self.assertNotEqual(held["state"], "expired")

    def test_expired_dispute_names_both(self) -> None:
        first = self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="down",
                observed_at=_stamp(DAY0),
                source_ref="ref-a",
            ),
        )
        second = self._write(
            ("running_state",),
            self._spec(
                self.vehicle,
                "running_state",
                claim_kind="condition",
                value_text="up",
                source_party_id=self.other,
                observed_at=_stamp(DAY0),
                source_ref="ref-b",
            ),
        )
        view = believed.believed(self.conn, self.vehicle, "running_state", at=_day(11))
        self.assertEqual(view["state"], "expired")
        self.assertEqual(view["reason"], "window_elapsed")
        self.assertCountEqual(view["named"], first["claim_ids"] + second["claim_ids"])

    def test_two_cars_age_separately(self) -> None:
        second = self._entity("vehicle", "Vehicle 2")
        self.conn.commit()
        old_at = DAY0
        new_at = DAY0 + timedelta(days=37 * 30 - 10)
        judged = DAY0 + timedelta(days=37 * 30)
        self._write(
            ("owns",),
            self._spec(
                self.person,
                "owns",
                object_id=self.vehicle,
                observed_at=_stamp(old_at),
            ),
        )
        self._write(
            ("owns",),
            self._spec(
                self.person,
                "owns",
                object_id=second,
                observed_at=_stamp(new_at),
                source_ref="ref-new",
            ),
        )
        view = believed.believed(self.conn, self.person, "owns", at=judged)
        by_value = {item["value"]: item for item in view}
        self.assertEqual(by_value[self.vehicle]["state"], "expired")
        self.assertNotEqual(by_value[second]["state"], "expired")
        self.assertNotEqual(by_value[self.vehicle]["state"], "disputed")
        self.assertNotEqual(by_value[second]["state"], "disputed")

    def test_other_vehicle_is_only_a_pair_of_cars(self) -> None:
        pet = self._entity("pet", "Pet 1")
        second = self._entity("vehicle", "Vehicle 2")
        self.conn.commit()
        self._write(("owns",), self._spec(self.person, "owns", object_id=self.vehicle))
        self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=pet, source_ref="ref-pet"),
        )
        none = [
            row for row in believed.derived(self.conn, self.person, at=_day(1))
            if row["predicate"] == "other_owned_vehicle"
        ]
        self.assertEqual(none, [])
        self._write(
            ("uses",),
            self._spec(self.person, "uses", object_id=self.vehicle, source_ref="ref-use"),
        )
        same = [
            row for row in believed.derived(self.conn, self.person, at=_day(1))
            if row["predicate"] == "other_owned_vehicle"
        ]
        self.assertEqual(same, [])
        self._write(
            ("owns",),
            self._spec(self.person, "owns", object_id=second, source_ref="ref-car2"),
        )
        pair = [
            row for row in believed.derived(self.conn, self.person, at=_day(1))
            if row["predicate"] == "other_owned_vehicle"
        ]
        self.assertCountEqual(
            [row["object_id"] for row in pair],
            [self.vehicle, second],
        )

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
        self.assertEqual(view[0]["independent_lineages"], 0)
        self.assertNotEqual(view[0]["state"], "established")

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


class ContractTests(_Case):
    def test_each_stored_predicate_and_condition(self) -> None:
        made = {
            "self": "self",
            "principal": "principal",
            "person": self.person,
            "vehicle": self.vehicle,
            "event": self.event,
            "place": self.place,
        }
        second = {"person": self.other}
        for kind in vocabulary.CANONICAL_KINDS:
            if kind not in made:
                made[kind] = self._entity(kind, kind)
                second[kind] = self._entity(kind, kind + " 2")
        for kind in ("person", "vehicle", "event", "place"):
            if kind not in second:
                second[kind] = self._entity(kind, kind + " 2")
        self.conn.commit()
        for predicate in contracts.predicates():
            with self.subTest(predicate=predicate):
                rule = contracts.contract(predicate)
                subject_kind = rule["subject_kinds"][0]
                subject = made[subject_kind]
                claim_kind = "condition" if predicate in vocabulary.CONDITIONS else "attribute"
                if rule["value_type"] == "entity":
                    claim_kind = "relationship"
                good = self._shaped(subject, predicate, claim_kind, rule, made, "kept")
                if good.get("object_entity_id") and good.get("object_entity_id") == good.get("subject_id"):
                    other_kind = rule["object_kinds"][0]
                    if other_kind in second:
                        good["object_entity_id"] = second[other_kind]
                accepted = self._write((predicate,), good)
                self.assertTrue(accepted["ok"], accepted)
                bad_subject = dict(good)
                bad_subject["source_ref"] = "ref-bad-subject"
                outside = next(
                    (kind for kind in made if kind not in rule["subject_kinds"]),
                    None,
                )
                if outside:
                    bad_subject["subject_id"] = made[outside]
                    expect = "contract_shape"
                else:
                    bad_subject["subject_kind"] = "mention"
                    expect = "mention_subject_deferred"
                with stages.use_harness((predicate,)):
                    refused_subject = claim_engine.write_batch(
                        self.conn, "test-writer", [bad_subject]
                    )
                self.assertEqual(refused_subject["reason"], expect, predicate)
                bad_object = dict(good)
                bad_object["source_ref"] = "ref-bad-object"
                if rule["value_type"] in ("entity", "place"):
                    outsider = next(
                        (kind for kind in made if kind not in rule["object_kinds"]),
                        None,
                    )
                    if outsider:
                        bad_object["object_entity_id"] = made[outsider]
                    else:
                        bad_object["object_kind"] = "text"
                        bad_object["object_entity_id"] = None
                        bad_object["value_text"] = "kept"
                elif rule["value_type"] == "text":
                    bad_object["object_kind"] = "date"
                    bad_object["value_text"] = None
                    bad_object["value_date"] = _stamp(DAY0)
                else:
                    bad_object["object_kind"] = "text"
                    bad_object["value_date"] = None
                    bad_object["value_text"] = "kept"
                with stages.use_harness((predicate,)):
                    refused_object = claim_engine.write_batch(
                        self.conn, "test-writer", [bad_object]
                    )
                self.assertFalse(refused_object["ok"], predicate)
                other = self._shaped(
                    subject, predicate, claim_kind, rule, made, "other", alt=second
                )
                if (
                    other.get("object_entity_id")
                    and other.get("object_entity_id") == good.get("object_entity_id")
                ):
                    spare_kind = rule["object_kinds"][0]
                    other["object_entity_id"] = self._entity(spare_kind, spare_kind + " 3")
                    self.conn.commit()
                other["source_party_id"] = self.other
                other["source_ref"] = "ref-other"
                second_write = self._write((predicate,), other)
                self.assertTrue(second_write["ok"], second_write)
                view = believed.believed(self.conn, subject, predicate, at=DAY0)
                rows = view if isinstance(view, list) else [view]
                if rule["cardinality"] == "one":
                    self.assertEqual(rows[0]["state"], "disputed", predicate)
                    self.assertCountEqual(
                        rows[0]["named"],
                        accepted["claim_ids"] + second_write["claim_ids"],
                    )
                else:
                    self.assertGreaterEqual(len(rows), 2, predicate)
                    self.assertTrue(all(item["state"] != "disputed" for item in rows), predicate)

    def _shaped(self, subject, predicate, claim_kind, rule, pool, label, alt=None):
        spec = self._spec(
            subject,
            predicate,
            claim_kind=claim_kind,
            source_ref="ref-" + predicate + "-" + label,
        )
        if rule["value_type"] == "text":
            spec["object_kind"] = "text"
            spec["value_text"] = label
            spec.pop("object_entity_id", None)
        elif rule["value_type"] == "date":
            spec["object_kind"] = "date"
            spec["value_date"] = _stamp(DAY0 if label == "kept" else _day(1))
            spec.pop("value_text", None)
            spec.pop("object_entity_id", None)
        else:
            object_kind = rule["object_kinds"][0]
            spec["object_kind"] = "place" if rule["value_type"] == "place" else "entity"
            if label == "kept" or not alt:
                spec["object_entity_id"] = pool[object_kind]
            elif object_kind in alt and alt[object_kind] != pool[object_kind]:
                spec["object_entity_id"] = alt[object_kind]
            else:
                alternate = next(
                    (
                        kind
                        for kind in rule["object_kinds"]
                        if kind != object_kind and pool[kind] != pool[object_kind]
                    ),
                    None,
                )
                spec["object_entity_id"] = pool[alternate] if alternate else pool[object_kind]
            spec.pop("value_text", None)
        return spec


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
        derived_samples = []
        for _ in range(30):
            started = time.perf_counter()
            believed.derived(self.conn, subject, at=_day(1))
            derived_samples.append(time.perf_counter() - started)
        derived_samples.sort()
        derived_p95 = derived_samples[int(len(derived_samples) * 0.95) - 1]
        print(
            "TIMING derived p50={:.6f}s p95={:.6f}s max={:.6f}s".format(
                derived_samples[len(derived_samples) // 2],
                derived_p95,
                derived_samples[-1],
            )
        )
        self.assertGreaterEqual(
            self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0],
            5000,
        )


if __name__ == "__main__":
    unittest.main()
