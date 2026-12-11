"""P11-T4 lock order, generation bumps, and forgotten-since-proposal."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import threading
import unittest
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
from world import claim_engine, stages


def _spec(subject: str, other: str, ref: str) -> dict:
    return {
        "subject_id": subject,
        "predicate": "owns",
        "claim_kind": "relationship",
        "object_kind": "entity",
        "object_entity_id": other,
        "source_party_id": subject,
        "channel": "conversation",
        "source_ref": ref,
        "lineage_root": "l1",
        "sensitivity": "ordinary",
        "observed_at": "2026-06-01T00:00:00Z",
    }


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4lock_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        self.person = identity.propose_entity(self.conn, "Person Gamma", "person")
        self.vehicle = identity.propose_entity(self.conn, "Vehicle 9", "vehicle")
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

    def _count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]


class GenerationBumpTests(_Case):
    def test_write_bumps_and_refusal_does_not(self) -> None:
        before = forget.get_consolidation_generation(self.conn)
        with stages.use_harness(("owns",)):
            refused = claim_engine.write_batch(self.conn, "", [_spec(self.person, self.vehicle, "r0")])
        self.assertFalse(refused["ok"])
        self.assertEqual(forget.get_consolidation_generation(self.conn), before)
        with stages.use_harness(("owns",)):
            saved = claim_engine.write_batch(
                self.conn, "writer", [_spec(self.person, self.vehicle, "r1")]
            )
        self.assertTrue(saved["ok"])
        self.assertEqual(forget.get_consolidation_generation(self.conn), before + 1)

    def test_correct_retract_and_undo_bump(self) -> None:
        with stages.use_harness(("owns",)):
            saved = claim_engine.write_batch(
                self.conn, "writer", [_spec(self.person, self.vehicle, "r1")]
            )
            target = saved["claim_ids"][0]
            revised = dict(_spec(self.person, self.vehicle, "r2"))
            corrected = claim_engine.correct(self.conn, "writer", target, revised)
            self.assertTrue(corrected["ok"])
            retracted = claim_engine.retract(
                self.conn, "writer", corrected["claim_ids"][0], dict(_spec(self.person, self.vehicle, "r3"))
            )
            self.assertTrue(retracted["ok"])
        undone = claim_engine.undo_batch(
            self.conn,
            retracted["batch_id"],
            "writer",
            source_party_id=self.person,
            channel="conversation",
            source_ref="undo-ref",
        )
        self.assertTrue(undone["ok"])
        self.assertEqual(forget.get_consolidation_generation(self.conn), 4)

    def test_hook_failure_rolls_back_claim_and_generation(self) -> None:
        def _boom(_conn):
            raise sqlite3.OperationalError("injected hook")

        before = forget.get_consolidation_generation(self.conn)
        with stages.use_harness(("owns",)):
            with self.assertRaises(sqlite3.OperationalError):
                claim_engine.write_batch(
                    self.conn,
                    "writer",
                    [_spec(self.person, self.vehicle, "r1")],
                    before_commit=_boom,
                )
        self.assertEqual(self._count(), 0)
        self.assertEqual(forget.get_consolidation_generation(self.conn), before)

    def test_forgotten_since_proposal_writes_nothing(self) -> None:
        seen = forget.get_consolidation_generation(self.conn)
        forget.bump_consolidation_generation_best_effort(self.conn)
        with stages.use_harness(("owns",)):
            refused = claim_engine.write_batch(
                self.conn,
                "writer",
                [_spec(self.person, self.vehicle, "r1")],
                prepared_generation=seen,
            )
        self.assertFalse(refused["ok"])
        self.assertEqual(refused["reason"], "forgotten_since_proposal")
        self.assertEqual(self._count(), 0)
        self.assertEqual(forget.get_consolidation_generation(self.conn), seen + 1)

    def test_confirm_and_resolve_bump(self) -> None:
        before = forget.get_consolidation_generation(self.conn)
        link_id = identity.add_name(self.conn, self.person, "Gamma Alias", "test")
        identity.confirm_link(self.conn, link_id, "brian")
        self.assertEqual(forget.get_consolidation_generation(self.conn), before + 1)
        other = identity.propose_entity(self.conn, "Person Delta", "person")
        mention = identity.record_mention(
            self.conn, "Delta", None, [(other, "same_name")], self.person, "test"
        )
        identity.resolve_mention(self.conn, mention, other, "brian_said", "brian")
        self.assertEqual(forget.get_consolidation_generation(self.conn), before + 2)


class LockRaceTests(_Case):
    def test_forget_waits_while_a_claim_write_holds_the_lock(self) -> None:
        entered = threading.Event()
        release = threading.Event()
        forgot = threading.Event()

        def _hold(_conn):
            entered.set()
            self.assertTrue(release.wait(2))

        def _write():
            with stages.use_harness(("owns",)):
                claim_engine.write_batch(
                    self.conn,
                    "writer",
                    [_spec(self.person, self.vehicle, "r1")],
                    before_commit=_hold,
                )

        writer = threading.Thread(target=_write)
        writer.start()
        self.assertTrue(entered.wait(2))

        def _forget():
            forget.bump_consolidation_generation_best_effort(self.conn)
            forgot.set()

        other = threading.Thread(target=_forget)
        other.start()
        self.assertFalse(forgot.wait(0.05))
        release.set()
        writer.join(2)
        other.join(2)
        self.assertTrue(forgot.is_set())
        self.assertEqual(self._count(), 1)
        self.assertGreaterEqual(forget.get_consolidation_generation(self.conn), 2)

    def test_claim_write_waits_during_consolidation_hold(self) -> None:
        holding = threading.Event()
        release = threading.Event()
        wrote = threading.Event()

        def _hold_lock():
            with store.locked(self.conn):
                holding.set()
                self.assertTrue(release.wait(2))

        holder = threading.Thread(target=_hold_lock)
        holder.start()
        self.assertTrue(holding.wait(2))

        def _write():
            other = store.open_store(self.home)
            try:
                with stages.use_harness(("owns",)):
                    result = claim_engine.write_batch(
                        other, "writer", [_spec(self.person, self.vehicle, "r1")]
                    )
                self.assertTrue(result["ok"])
            finally:
                other.close()
            wrote.set()

        writer = threading.Thread(target=_write)
        writer.start()
        self.assertFalse(wrote.wait(0.05))
        release.set()
        holder.join(2)
        writer.join(2)
        self.assertTrue(wrote.is_set())
        self.assertEqual(self._count(), 1)


if __name__ == "__main__":
    unittest.main()
