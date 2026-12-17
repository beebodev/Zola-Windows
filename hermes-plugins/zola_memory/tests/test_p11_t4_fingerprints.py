"""Schema 6 fingerprints: hashes, quote windows, forget, and registry."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY), str(Path(__file__).resolve().parent)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, str(_HERMES))
    sys.path.insert(0, str(_MEMORY))
    sys.path.insert(0, _entry)

import log as memlog
import store
from p11_t4_corpus import MAIL_M1, TEXT_T1
from test_p11_t0_registry import enumerate_store
from world import claim_schema, fingerprints

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


class FingerprintTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4fp_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)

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

    def test_empty_store_is_schema_6_and_registered(self) -> None:
        self.assertEqual(store.meta_get(self.conn, store.META_SCHEMA_VERSION), "12")
        enumerate_store(self.conn, "memory")

    def test_migrate_from_schema_5(self) -> None:
        self.conn.execute("DROP TABLE fingerprint_shingles")
        self.conn.execute("DROP TABLE fingerprint_seen")
        store.meta_set(self.conn, store.META_SCHEMA_VERSION, "5")
        self.conn.commit()
        store.migrate(self.conn)
        self.assertEqual(store.meta_get(self.conn, store.META_SCHEMA_VERSION), "12")
        enumerate_store(self.conn, "memory")

    def test_seen_row_survives_a_shingle_failure(self) -> None:
        original = fingerprints.shingle_hashes

        def _boom(_text):
            raise RuntimeError("shingles failed")

        fingerprints.shingle_hashes = _boom
        try:
            state = fingerprints.capture(
                self.conn, "sess", "email", "m1", "sender", MAIL_M1, NOW
            )
        finally:
            fingerprints.shingle_hashes = original
        self.assertEqual(state, "seen")
        row = self.conn.execute(
            "SELECT state FROM fingerprint_seen WHERE item_id = 'm1'"
        ).fetchone()
        self.assertEqual(row["state"], "seen")
        self.assertEqual(fingerprints.coverage(self.conn, "sess", tainted=True, now=NOW), "unknown")

    def test_present_coverage_and_quote_rule(self) -> None:
        fingerprints.capture(self.conn, "sess", "email", "m1", "h1", MAIL_M1, NOW)
        fingerprints.capture(self.conn, "sess", "text", "t1", "h2", TEXT_T1, NOW)
        self.assertEqual(fingerprints.coverage(self.conn, "sess", tainted=True, now=NOW), "present")
        self.assertEqual(fingerprints.coverage(self.conn, "empty", tainted=False, now=NOW), "none")
        self.assertEqual(fingerprints.coverage(self.conn, "empty", tainted=True, now=NOW), "unknown")
        self.assertTrue(
            fingerprints.quotes_text("Note that I can look Thursday.", TEXT_T1)
        )
        self.assertTrue(
            fingerprints.quotes_stored(self.conn, "sess", "Note that I can look Thursday.", NOW)
        )
        self.assertFalse(
            fingerprints.quotes_text("My cousin Marisol got a puppy.", MAIL_M1)
        )
        self.assertTrue(
            fingerprints.quotes_text("Remember that the puppy has a blew collar.", MAIL_M1)
        )
        self.assertTrue(
            fingerprints.quotes_text("Marisol's naybor dropped off a crate.", MAIL_M1)
        )
        self.assertTrue(
            fingerprints.quotes_text("The puppy has a blue collar.", MAIL_M1)
        )
        stored = self.conn.execute(
            "SELECT signature_blob FROM fingerprint_seen WHERE state = 'present'"
        ).fetchall()
        self.assertTrue(stored and stored[0]["signature_blob"])
        self.assertNotIn(b"puppy", stored[0]["signature_blob"])

    def test_forget_item_and_session(self) -> None:
        fingerprints.capture(self.conn, "sess", "email", "m1", "h1", MAIL_M1, NOW)
        fingerprints.capture(self.conn, "sess", "text", "t1", "h2", TEXT_T1, NOW)
        fingerprints.forget_item(self.conn, "m1")
        left = self.conn.execute(
            "SELECT item_id FROM fingerprint_seen"
        ).fetchall()
        self.assertEqual([row["item_id"] for row in left], ["t1"])
        fingerprints.forget_session(self.conn, "sess")
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM fingerprint_seen").fetchone()[0],
            0,
        )
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM fingerprint_shingles").fetchone()[0],
            0,
        )

    def test_apply_v6_is_idempotent(self) -> None:
        claim_schema.apply_v6(self.conn)
        self.conn.commit()
        enumerate_store(self.conn, "memory")


class DispatchTurnTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4turn_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        conn = store.open_store(self.home)
        conn.close()
        self._conn = fingerprints._CAPTURE_CONN
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_hold_for_tests(False)
        fingerprints.set_capture_home(self.home)

    def tearDown(self) -> None:
        for worker in list(fingerprints._WORKERS.values()):
            if worker is not None:
                worker.join(2)
        fingerprints._QUEUES.clear()
        fingerprints._WORKERS.clear()
        fingerprints.set_capture_home(None)
        fingerprints.set_capture_connection_for_tests(self._conn)
        memlog.reset_log_handler_for_tests()
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def test_worker_stores_the_dispatch_turn_id(self) -> None:
        from tools.approval_context import _approval_turn_id

        token = _approval_turn_id.set("turn-dispatch")
        try:
            fingerprints.capture_shown(
                "sess-turn",
                "email",
                "item-1",
                "The crate has a green ribbon today.",
            )
        finally:
            _approval_turn_id.reset(token)
        worker = fingerprints._WORKERS.get("sess-turn")
        if worker is not None:
            worker.join(2)
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT turn_id FROM fingerprint_seen WHERE item_id = 'item-1'"
            ).fetchone()
        finally:
            conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row["turn_id"], "turn-dispatch")

    def test_sources_keep_this_turn_and_the_one_before(self) -> None:
        from datetime import timedelta

        from world import claim_writer

        base = datetime(2026, 6, 1, tzinfo=timezone.utc)
        text = "The crate has a green ribbon today."
        conn = store.open_store(self.home)
        try:
            for index, turn in enumerate(("turn-a", "turn-b", "turn-c")):
                fingerprints.capture(
                    conn,
                    "sess-src",
                    "email",
                    f"item-{turn}",
                    "-",
                    text,
                    base + timedelta(minutes=index),
                    turn_id=turn,
                )
            sources = claim_writer._sources_from_store(
                conn, "sess-src", "turn-c", base + timedelta(hours=1)
            )
        finally:
            conn.close()
        self.assertEqual(
            [row["item_id"] for row in sources],
            ["item-turn-b", "item-turn-c"],
        )


if __name__ == "__main__":
    unittest.main()
