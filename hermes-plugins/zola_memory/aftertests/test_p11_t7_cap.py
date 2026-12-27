"""After a burst of texts, his own line is still checked against them."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import types
import unittest
from datetime import datetime, timezone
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
from world import after_save, fingerprints, meaning, outside


_SESSION = "s-cap"
_OWN = "My son Niall drives a green Curlew."
_TEXTS = [
    "The first boat leaves the harbour at seven.",
    "The second boat leaves the harbour at eight.",
    "The third boat leaves the harbour at nine.",
    "The fourth boat leaves the harbour at ten.",
    "The fifth boat leaves the harbour at eleven.",
    "The sixth boat leaves the harbour at noon.",
    "The seventh boat leaves the harbour at one.",
    "The eighth boat leaves the harbour at two.",
    "The ninth boat leaves the harbour at three.",
    "The tenth boat leaves the harbour at four.",
    "The eleventh boat leaves the harbour at dusk.",
    "The twelfth boat leaves the harbour at night.",
]


class CapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7cap_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        (self.home / "memories").mkdir()
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        forget.set_client_origin_override_for_tests(True)
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._saved = {}
        for name in list(sys.modules):
            if name == "taint" or name.endswith(".taint") or name == "ranker" or name.endswith(".ranker"):
                self._saved[name] = sys.modules.pop(name)
        taint = types.ModuleType("hermes_plugins.zola_workspace.taint")
        taint.is_tainted = lambda session_id="": False
        taint.lineage_root = lambda session_id: session_id
        taint.mark_tainted = lambda session_id, task_id=None: None
        ranker = types.ModuleType("hermes_plugins.zola_workspace.ranker")
        ranker._redact = lambda text: text
        sys.modules[taint.__name__] = taint
        sys.modules[ranker.__name__] = ranker
        self.provider = ZolaMemoryProvider()
        self.provider.initialize(_SESSION, hermes_home=str(self.home), platform="tui")
        after_save.set_model_for_tests(lambda message, previous: {"proposals": []})
        after_save.set_fact_model_for_tests(lambda said, previous: {"proposals": []})
        self._turn_n = 0

    def tearDown(self) -> None:
        fingerprints.set_capture_hold_for_tests(False)
        self._drain()
        self._wait_after()
        fingerprints.set_capture_cap_for_tests(8)
        after_save.set_capture_wait_for_tests(None)
        after_save.set_model_for_tests(None)
        after_save.set_fact_model_for_tests(None)
        meaning.set_checker_for_tests(None)
        outside.clear_shown(_SESSION)
        self.provider.shutdown()
        after_save.reset_for_tests()
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(None)
        fingerprints._QUEUES.clear()
        fingerprints._DEFERRED.clear()
        fingerprints._CAPPED.clear()
        fingerprints._WORKERS.clear()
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

    def _shown(self, index: int) -> dict:
        return {
            "source": "sms",
            "id": "sms-cap-%s" % index,
            "body": _TEXTS[index],
            "sender_hash": "phonehash-cap-%s" % (index % 2),
            "when_ms": int(datetime.now(timezone.utc).timestamp() * 1000),
        }

    def _drain(self) -> None:
        fingerprints.set_capture_hold_for_tests(False)
        start = False
        with fingerprints._QUEUE_LOCK:
            worker = fingerprints._WORKERS.get(_SESSION)
            if worker is None or not worker.is_alive():
                worker = threading.Thread(target=fingerprints._drain, args=(_SESSION,))
                fingerprints._WORKERS[_SESSION] = worker
                start = True
        if start:
            worker.start()
        worker.join(8)
        deadline = time.perf_counter() + 4
        while time.perf_counter() < deadline:
            queued = fingerprints._QUEUES.get(_SESSION) or []
            deferred = fingerprints._DEFERRED.get(_SESSION) or []
            capped = fingerprints._CAPPED.get(_SESSION) or 0
            live = fingerprints._WORKERS.get(_SESSION)
            if not queued and not deferred and not capped and (live is None or not live.is_alive()):
                return
            time.sleep(0.02)

    def _wait_after(self) -> None:
        deadline = time.perf_counter() + 8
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

    def _turn(self, message: str, reply: str = "All right.", shown=None, drain: bool = True) -> None:
        self._turn_n += 1
        turn_id = "t-cap-%s" % self._turn_n
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        if shown is not None:
            outside.record_surfaced(_SESSION, shown, turn_id=turn_id)
        after_save.note_turn_end(self.provider, _SESSION, turn_id, message)
        self.provider.sync_turn(message, reply, session_id=_SESSION)
        if drain:
            self._drain()
        self._wait_after()

    def _hold_twelve(self) -> None:
        fingerprints.set_capture_hold_for_tests(True)
        self._turn_n += 1
        turn_id = "t-cap-%s" % self._turn_n
        message = "Did anyone text me?"
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        outside.record_surfaced(_SESSION, [self._shown(i) for i in range(12)], turn_id=turn_id)
        after_save.note_turn_end(self.provider, _SESSION, turn_id, message)
        self.provider.sync_turn(message, "Twelve texts came in.", session_id=_SESSION)

    def _coverage(self) -> str:
        conn = store.open_store(self.home)
        try:
            return fingerprints.coverage(
                conn,
                _SESSION,
                tainted=True,
                now=datetime.now(timezone.utc),
                lineage_key=_SESSION,
            )
        finally:
            conn.close()

    def _note(self, text: str):
        conn = store.open_store(self.home)
        try:
            return conn.execute(
                "SELECT text, check_ran, source_channel, source_label FROM notebook_entries "
                "WHERE record_state = 'active' AND text = ?",
                (text,),
            ).fetchone()
        finally:
            conn.close()

    def _claims(self):
        conn = store.open_store(self.home)
        try:
            return conn.execute(
                "SELECT c.predicate, sub.name, obj.name, c.source_party_id FROM claims c "
                "JOIN entities sub ON sub.id = c.subject_id "
                "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
                "WHERE c.record_state = 'active'"
            ).fetchall()
        finally:
            conn.close()

    def _states(self):
        conn = store.open_store(self.home)
        try:
            return {
                str(row["item_id"]): str(row["state"])
                for row in conn.execute(
                    "SELECT item_id, state FROM fingerprint_seen WHERE session_id = ?",
                    (_SESSION,),
                )
            }
        finally:
            conn.close()

    def test_twelve_shown_texts_are_present_after_the_drain(self) -> None:
        self._hold_twelve()
        self._drain()
        self._wait_after()
        states = self._states()
        present = [item_id for item_id, state in states.items() if state == "present"]
        self.assertEqual(len(present), 12, states)
        self.assertEqual(self._coverage(), "present")

    def test_his_line_is_a_fact_and_a_text_twin_is_not_his(self) -> None:
        def keep(message, previous):
            if _OWN in message:
                return {
                    "proposals": [{
                        "said": _OWN,
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }]
                }
            if _TEXTS[10] in message:
                return {
                    "proposals": [{
                        "said": _TEXTS[10],
                        "about": "brian_or_people",
                        "sensitivity": "ordinary",
                        "topic": "",
                    }]
                }
            return {"proposals": []}

        def facts(said, previous):
            if "Niall" in said:
                return {
                    "proposals": [
                        {"who": "I", "predicate": "parent_of", "what": "Niall"},
                        {"who": "Niall", "predicate": "uses", "what": "a green Curlew"},
                    ]
                }
            return {"proposals": []}

        after_save.set_model_for_tests(keep)
        after_save.set_fact_model_for_tests(facts)
        self._hold_twelve()
        self._drain()
        self._wait_after()
        self._turn(_OWN)
        note = self._note(_OWN)
        self.assertIsNotNone(note, "his line was not kept")
        self.assertEqual(int(note["check_ran"]), 1)
        self.assertEqual(str(note["source_channel"] or ""), "")
        found = {(row[0], row[1], row[2]) for row in self._claims()}
        self.assertIn(("parent_of", "principal", "Niall"), found)
        self.assertTrue(any(row[0] == "uses" and row[1] == "Niall" for row in found), found)

        self._turn(_TEXTS[10])
        twin = self._note(_TEXTS[10])
        if twin is not None and str(twin["source_channel"] or "") == "":
            self.fail("the text sentence was kept as his")
        conn = store.open_store(self.home)
        try:
            credited = conn.execute(
                "SELECT source_party_id FROM claims WHERE record_state = 'active' "
                "AND value_text = ? AND source_party_id = 'principal'",
                (_TEXTS[10],),
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual(credited, [])

    def test_his_line_stays_unchecked_when_capture_does_not_finish(self) -> None:
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": _OWN,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
            if _OWN in message
            else {"proposals": []}
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "I", "predicate": "parent_of", "what": "Niall"}]
            }
        )
        after_save.set_capture_wait_for_tests(0.4)
        fingerprints.set_capture_hold_for_tests(True)
        self._turn(
            "Did anyone text me?",
            reply="Twelve texts came in.",
            shown=[self._shown(i) for i in range(12)],
            drain=False,
        )
        self._turn(_OWN, drain=False)
        note = self._note(_OWN)
        self.assertIsNotNone(note, "his line was not kept")
        self.assertEqual(int(note["check_ran"]), 0)
        self.assertEqual(self._claims(), [])
        self.assertEqual(self._coverage(), "unknown")

    def test_a_text_forgotten_while_queued_is_not_shingled_back(self) -> None:
        fingerprints.set_capture_hold_for_tests(True)
        self._hold_twelve()
        forgotten_id = "sms-cap-10"
        conn = store.open_store(self.home)
        try:
            forget.run_source_forget(
                conn,
                {"item_id": forgotten_id, "session_id": _SESSION, "source_key": "sms:" + forgotten_id},
            )
        finally:
            conn.close()
        self._drain()
        self._wait_after()
        conn = store.open_store(self.home)
        try:
            row = conn.execute(
                "SELECT state FROM fingerprint_seen WHERE item_id = ?",
                (forgotten_id,),
            ).fetchone()
            present = conn.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE item_id = ? AND state = 'present'",
                (forgotten_id,),
            ).fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(present, 0)
        if row is not None:
            self.assertNotEqual(str(row["state"]), "present")
        self.assertNotEqual(self._coverage(), "present")

    def test_showing_twelve_texts_does_not_wait_for_the_drain(self) -> None:
        fingerprints.set_capture_hold_for_tests(True)
        started = time.perf_counter()
        for index in range(12):
            fingerprints.capture_shown(
                _SESSION,
                "text",
                "sms-cap-%s" % index,
                _TEXTS[index],
                "phonehash-cap",
            )
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 0.5, elapsed)
        queued = fingerprints._QUEUES.get(_SESSION) or []
        self.assertLessEqual(len(queued), 8)

    def test_a_restart_mid_drain_leaves_held_rows_seen(self) -> None:
        after_save.set_model_for_tests(
            lambda message, previous: {
                "proposals": [{
                    "said": _OWN,
                    "about": "brian_or_people",
                    "sensitivity": "ordinary",
                    "topic": "",
                }]
            }
            if _OWN in message
            else {"proposals": []}
        )
        after_save.set_fact_model_for_tests(
            lambda said, previous: {
                "proposals": [{"who": "I", "predicate": "parent_of", "what": "Niall"}]
            }
        )
        fingerprints.set_capture_hold_for_tests(True)
        self._hold_twelve()
        held = list(fingerprints._DEFERRED.get(_SESSION) or [])
        self.assertTrue(held, "held texts were not kept for the drain")
        fingerprints._DEFERRED.pop(_SESSION, None)
        fingerprints.set_capture_hold_for_tests(False)
        worker = threading.Thread(target=fingerprints._drain, args=(_SESSION,))
        worker.start()
        worker.join(4)
        states = self._states()
        present = [item_id for item_id, state in states.items() if state == "present"]
        seen = [item_id for item_id, state in states.items() if state == "seen"]
        self.assertEqual(len(present), 8, states)
        self.assertEqual(len(seen), 4, states)
        conn = store.open_store(self.home)
        try:
            bare = conn.execute(
                "SELECT item_id FROM fingerprint_seen WHERE session_id = ? AND state = 'present' "
                "AND (signature_blob IS NULL OR signature_blob = '')",
                (_SESSION,),
            ).fetchall()
            held_signed = conn.execute(
                "SELECT item_id FROM fingerprint_seen WHERE session_id = ? AND state = 'seen' "
                "AND signature_blob IS NOT NULL AND signature_blob != ''",
                (_SESSION,),
            ).fetchall()
        finally:
            conn.close()
        self.assertEqual(bare, [])
        self.assertEqual(held_signed, [])
        self.assertEqual(self._coverage(), "unknown")
        self.assertTrue(fingerprints.capture_idle(_SESSION))
        after_save.set_capture_wait_for_tests(2.0)
        started = time.perf_counter()
        self._turn(_OWN, drain=False)
        elapsed = time.perf_counter() - started
        note = self._note(_OWN)
        self.assertIsNotNone(note, "his line was not kept")
        self.assertEqual(int(note["check_ran"]), 0)
        self.assertEqual(self._claims(), [])
        self.assertEqual(self._coverage(), "unknown")
        self.assertLess(elapsed, 0.8, elapsed)
        again = self._states()
        self.assertEqual(
            [item_id for item_id, state in again.items() if state == "present"],
            present,
        )

    def test_after_save_stops_when_the_store_closes(self) -> None:
        fingerprints.set_capture_hold_for_tests(True)
        self._turn_n += 1
        turn_id = "t-cap-%s" % self._turn_n
        message = "Did anyone text me?"
        self.provider.on_turn_start(self._turn_n, message, turn_id=turn_id)
        outside.record_surfaced(_SESSION, [self._shown(i) for i in range(12)], turn_id=turn_id)
        after_save.note_turn_end(self.provider, _SESSION, turn_id, message)
        self.provider.sync_turn(message, "Twelve texts came in.", session_id=_SESSION)
        started = time.perf_counter()
        self.provider.shutdown()
        deadline = time.perf_counter() + 3
        while time.perf_counter() < deadline:
            alive = [
                thread for thread in threading.enumerate()
                if thread.name == "zola-after-save" and thread.is_alive()
            ]
            if not alive:
                break
            time.sleep(0.05)
        self.assertLess(time.perf_counter() - started, 3)
        self.assertFalse(
            any(thread.name == "zola-after-save" and thread.is_alive() for thread in threading.enumerate())
        )

    def test_after_save_keeps_waiting_while_coverage_is_still_unknown(self) -> None:
        fingerprints.set_capture_hold_for_tests(True)
        self._hold_twelve()
        self.assertFalse(fingerprints.capture_idle(_SESSION))
        self.assertEqual(self._coverage(), "unknown")

        def finish() -> None:
            time.sleep(0.2)
            self._drain()

        worker = threading.Thread(target=finish)
        worker.start()
        snap = {"coverage": "unknown", "lineage_key": _SESSION}
        after_save.set_capture_wait_for_tests(1.5)
        live = store.open_store(self.home)
        try:
            after_save._wait_shown_capture(live, _SESSION, snap)
        finally:
            live.close()
        worker.join(4)
        self.assertEqual(snap["coverage"], "present")
        self.assertEqual(self._coverage(), "present")
