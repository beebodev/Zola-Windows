"""Lock-hold and prefetch timing.

The first cascade hold in each test (a fresh contended run) may take up to
2.0 s. Every later hold sample and prefetch p95 stay under 500 ms.
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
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
import log as memlog
import store
from provider import ZolaMemoryProvider

PASS_SECONDS = 0.5
FIRST_CASCADE_HOLD_SECONDS = 2.0
ROUNDS = 20
PERSON = "PersonA"


class _Reader:
    def __init__(self, conn) -> None:
        self._conn = conn
        self._lock = threading.RLock()
        self._platform = "tui"
        self._parent_session_id = ""
        self._session_id = "s-timing"


class LockTimingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t0_time_")
        self.home = Path(self._dir.name)
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(True)
        self.holds: list[float] = []
        store.set_lock_hold_samples_for_tests(self.holds)
        self.conn = store.open_store(self.home)
        self.other = store.open_store(self.home)

    def tearDown(self) -> None:
        store.set_lock_hold_samples_for_tests(None)
        forget.set_client_origin_override_for_tests(None)
        try:
            self.conn.close()
        except Exception:
            pass
        try:
            self.other.close()
        except Exception:
            pass
        memlog.reset_log_handler_for_tests()
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home
        self._dir.cleanup()

    def _seed(
        self,
        episodes: int,
        facts: int,
        pending: int,
        extra_entities: int = 0,
    ) -> None:
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?,?,?,?)",
            ("ent-persona", PERSON, "person", now),
        )
        self.conn.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            ("ent-persona", PERSON),
        )
        self.conn.executemany(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, recorded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"ep-{i}",
                    f"PersonA parked Vehicle {i} behind the shop.",
                    "synthetic",
                    now,
                    "stated",
                    "",
                    "[]",
                    "s-timing",
                    1,
                    1,
                    now,
                )
                for i in range(episodes)
            ],
        )
        self.conn.executemany(
            "INSERT INTO episodes_fts (episode_id, summary) VALUES (?, ?)",
            [
                (f"ep-{i}", f"PersonA parked Vehicle {i} behind the shop.")
                for i in range(episodes)
            ],
        )
        self.conn.executemany(
            "INSERT INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            [(f"ep-{i}", "ent-persona") for i in range(min(episodes, 20))],
        )
        self.conn.executemany(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"fact-{i}",
                    "memory",
                    f"Vehicle {i} stays in the side yard.",
                    "",
                    "active",
                    now,
                    now,
                    now,
                    None,
                    "notify",
                )
                for i in range(facts)
            ],
        )
        self.conn.executemany(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, consolidation_generation, "
            "forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"pend-{i}",
                    "s-timing",
                    i,
                    f"note {i}",
                    "",
                    now,
                    now,
                    0,
                    0,
                    now,
                    f"fp-{i}",
                )
                for i in range(pending)
            ],
        )
        if extra_entities:
            self.conn.executemany(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?,?,?,?)",
                [
                    (f"ent-bulk-{i}", f"Topic Thing {i}", "topic", now)
                    for i in range(extra_entities)
                ],
            )
            self.conn.executemany(
                "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
                [
                    (f"ent-bulk-{i}", f"Topic Thing {i}")
                    for i in range(extra_entities)
                ],
            )
            self.conn.executemany(
                "INSERT INTO identity_links ("
                "id, entity_id, link_kind, identifier_type, value, source, state, "
                "created_at, reverses, provenance) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        f"link-bulk-{i}",
                        f"ent-bulk-{i}",
                        "name",
                        "alias",
                        f"Thing {i}",
                        "test",
                        "active",
                        now,
                        None,
                        "identity",
                    )
                    for i in range(extra_entities)
                ],
            )
            self.conn.executemany(
                "INSERT INTO identity_mentions ("
                "id, subject_entity_id, text_form, state, source, episode_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        f"mention-bulk-{i}",
                        f"ent-bulk-{i}",
                        f"Topic Thing {i}",
                        "open",
                        "test",
                        None,
                        now,
                    )
                    for i in range(extra_entities)
                ],
            )
        self.conn.commit()

    def _contend(
        self,
        episodes: int,
        facts: int,
        pending: int,
        extra_entities: int = 0,
    ) -> None:
        self._seed(episodes, facts, pending, extra_entities)
        if extra_entities:
            entities = self.conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
            mentions = self.conn.execute(
                "SELECT COUNT(*) FROM identity_mentions"
            ).fetchone()[0]
            names = self.conn.execute(
                "SELECT COUNT(*) FROM identity_links WHERE link_kind = 'name'"
            ).fetchone()[0]
            self.assertGreaterEqual(entities, 410)
            self.assertGreaterEqual(mentions, 410)
            self.assertGreaterEqual(names, 410)
        # Drop open/seed holds so the pass line measures the contended work.
        self.holds.clear()
        reader = _Reader(self.conn)
        prefetch_times: list[float] = []
        started = threading.Event()
        errors: list[BaseException] = []
        first_hold = {"s": 0.0}
        later: list[float] = []

        def cascade_and_commit() -> None:
            try:
                started.set()
                for i in range(ROUNDS):
                    before = len(self.holds)
                    forget.forget_cascade(
                        self.other,
                        [{"id": f"ep-{i}", "kind": "episode"}],
                        reason="tool",
                        terms_source=PERSON,
                    )
                    cascade_chunk = self.holds[before:]
                    if i == 0:
                        first_hold["s"] = max(cascade_chunk) if cascade_chunk else 0.0
                    else:
                        later.extend(cascade_chunk)
                    before = len(self.holds)
                    with store.locked(self.other):
                        self.other.execute("BEGIN IMMEDIATE")
                        self.other.execute(
                            "INSERT INTO facts (id, target, text, tag, state, learned_at, "
                            "indexed_at, updated_at, superseded_at, source) "
                            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (
                                f"fact-commit-{i}",
                                "memory",
                                f"Commit row {i} for the timing sample.",
                                "",
                                "active",
                                "2026-06-02T00:00:00Z",
                                "2026-06-02T00:00:00Z",
                                "2026-06-02T00:00:00Z",
                                None,
                                "notify",
                            ),
                        )
                        self.other.execute("COMMIT")
                        store.sanitize_after_erase(self.other)
                    later.extend(self.holds[before:])
            except BaseException as exc:
                errors.append(exc)

        worker = threading.Thread(target=cascade_and_commit)
        worker.start()
        self.assertTrue(started.wait(5))
        for _ in range(ROUNDS):
            t0 = time.perf_counter()
            ZolaMemoryProvider.prefetch(reader, PERSON, session_id="s-timing")
            prefetch_times.append(time.perf_counter() - t0)
        worker.join(30)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(self.holds), ROUNDS)
        self.assertEqual(len(prefetch_times), ROUNDS)
        ordered = sorted(prefetch_times)
        p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
        self.first_cascade_hold_s = first_hold["s"]
        self.later_max_hold_s = max(later) if later else 0.0
        self.prefetch_p95_s = p95
        self.assertLessEqual(
            first_hold["s"],
            FIRST_CASCADE_HOLD_SECONDS,
            first_hold["s"],
        )
        self.assertLessEqual(self.later_max_hold_s, PASS_SECONDS, self.later_max_hold_s)
        self.assertLessEqual(p95, PASS_SECONDS, p95)

    def test_timing_on_the_small_store(self) -> None:
        self._contend(20, 30, 40)

    def test_timing_on_the_thousand_episode_store(self) -> None:
        self._contend(1000, 200, 100)

    def test_timing_on_the_large_identity_store(self) -> None:
        self._contend(20, 30, 40, extra_entities=410)


if __name__ == "__main__":
    unittest.main()
