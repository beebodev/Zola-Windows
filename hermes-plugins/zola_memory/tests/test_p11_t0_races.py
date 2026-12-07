"""KI-S51M-LOCK race tests. Each one must fail on unchanged production code.

Barriers are events and monkeypatches. No sleeps. Invented names only.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import consolidate
import fact_index
import forget
import log as memlog
import pending
import proactive_store
import retrieve
import store
from provider import ZolaMemoryProvider


MARKER = "VehicleOne"
PERSON = "PersonA"
SUMMARY = "PersonA parked VehicleOne behind the shop."
FACT_TEXT = "PersonA keeps VehicleOne in the side yard."


class _Reader:
    def __init__(self, conn) -> None:
        self._conn = conn
        self._lock = threading.RLock()
        self._platform = "tui"
        self._parent_session_id = ""
        self._session_id = "s-race"


class _ForgetProvider:
    def __init__(self, conn) -> None:
        self._platform = "tui"
        self._parent_session_id = ""
        self._conn = conn
        self._forget_state = forget.ForgetSessionState()
        self._current_user_message = ""
        self._session_id = "s-race"
        self._hermes_home = None


class RaceBase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t0_race_")
        self.home = Path(self._dir.name)
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memories = self.home / "memories"
        memories.mkdir(parents=True)
        (memories / "USER.md").write_text("", encoding="utf-8")
        (memories / "MEMORY.md").write_text("", encoding="utf-8")
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(True)
        forget.set_erase_failure_hook(None)
        self.conn = store.open_store(self.home)

    def tearDown(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
        forget.set_client_origin_override_for_tests(None)
        forget.set_erase_failure_hook(None)
        memlog.reset_log_handler_for_tests()
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home
        self._dir.cleanup()

    def _seed_episode(self) -> str:
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES (?,?,?,?)",
            ("ent-persona", PERSON, "person", now),
        )
        self.conn.execute(
            "INSERT INTO entities_fts (entity_id, name) VALUES (?, ?)",
            ("ent-persona", PERSON),
        )
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, recorded_at, "
            "source_user_time) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "ep-persona",
                SUMMARY,
                "event",
                now,
                "stated",
                "",
                "[]",
                "s-race",
                1,
                1,
                now,
                now,
            ),
        )
        self.conn.execute(
            "INSERT INTO episodes_fts (episode_id, summary) VALUES (?, ?)",
            ("ep-persona", SUMMARY),
        )
        self.conn.execute(
            "INSERT INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            ("ep-persona", "ent-persona"),
        )
        self.conn.commit()
        return SUMMARY

    def _seed_fact(self) -> str:
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "fact-persona",
                "memory",
                FACT_TEXT,
                "",
                "active",
                now,
                now,
                now,
                None,
                "notify",
            ),
        )
        self.conn.execute(
            "INSERT INTO facts_fts (fact_id, text) VALUES (?, ?)",
            ("fact-persona", FACT_TEXT),
        )
        self.conn.commit()
        return "fact-persona"


class PrefetchStaleReadTests(RaceBase):
    def test_prefetch_returns_text_snapshotted_before_forget(self) -> None:
        """Read snapshots, forget commits, read returns. The return must be empty."""
        self._seed_episode()
        other = store.open_store(self.home)
        did = {"done": False}
        real = memlog.write_event

        def write_event(event, *args, **kwargs):
            if event == memlog.LOG_EVENT_PREFETCH and not did["done"]:
                did["done"] = True
                forget.forget_cascade(
                    other,
                    [{"id": "ep-persona", "kind": "episode"}],
                    reason="tool",
                    terms_source=PERSON,
                )
            return real(event, *args, **kwargs)

        reader = _Reader(self.conn)
        try:
            with mock.patch.object(memlog, "write_event", write_event):
                text = ZolaMemoryProvider.prefetch(reader, PERSON, session_id="s-race")
        finally:
            other.close()
        self.assertTrue(did["done"])
        self.assertEqual("", text)

    def test_second_connection_read_sees_row_forgotten_on_the_other(self) -> None:
        """A second connection commits a forget while this read still holds its row."""
        self._seed_episode()
        other = store.open_store(self.home)
        real = retrieve.format_episode_line

        def format_episode_line(**kwargs):
            forget.forget_cascade(
                other,
                [{"id": "ep-persona", "kind": "episode"}],
                reason="tool",
                terms_source=PERSON,
            )
            return real(**kwargs)

        try:
            with mock.patch.object(retrieve, "format_episode_line", format_episode_line):
                text = retrieve.retrieve_episodes(
                    self.conn, PERSON, platform="tui", parent_session_id=""
                )
        finally:
            other.close()
        self.assertEqual("", text)


class SearchMixTests(RaceBase):
    def test_search_candidates_mixes_across_commit(self) -> None:
        """A fact already copied into the result is deleted before search returns.

        The barrier is the episode scan, which runs after the fact rows are
        copied. sqlite3.Connection.execute cannot be patched.
        """
        fact_id = self._seed_fact()
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO episodes (id, summary, significance, event_time, "
            "event_time_basis, event_time_evidence, open_items_json, "
            "source_session_id, source_turn_start, source_turn_end, recorded_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "ep-unrelated",
                "A note about the weather.",
                "synthetic",
                now,
                "stated",
                "",
                "[]",
                "s-race",
                1,
                1,
                now,
            ),
        )
        self.conn.commit()
        other = store.open_store(self.home)
        fired = {"done": False}
        real_blob = forget._episode_blob

        def episode_blob(row):
            if not fired["done"]:
                fired["done"] = True
                other.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
                other.commit()
                forget.bump_consolidation_generation_best_effort(other)
            return real_blob(row)

        try:
            with mock.patch.object(forget, "_episode_blob", episode_blob):
                found = forget.search_candidates(self.conn, PERSON)
        finally:
            other.close()
        self.assertTrue(fired["done"])
        self.assertNotIn(fact_id, [row["id"] for row in found])


class ForgetToolRaceTests(RaceBase):
    def setUp(self) -> None:
        super().setUp()
        proactive_store.set_ticket_override_for_tests(True)
        proactive_store.set_db_path_for_tests(self.home / "proactive" / "proactive.db")
        self.proactive = proactive_store.connect(
            self.home / "proactive" / "proactive.db", retry=False
        )
        import contact_index

        contact_index.reset_for_tests()
        self.provider = _ForgetProvider(self.conn)
        self.provider._hermes_home = self.home

    def tearDown(self) -> None:
        import contact_index

        try:
            self.proactive.close()
        except Exception:
            pass
        contact_index.reset_for_tests()
        proactive_store.set_ticket_override_for_tests(None)
        proactive_store.set_db_path_for_tests(None)
        super().tearDown()

    def _install_person(self) -> None:
        import address_hash
        import contact_index
        import phone_ids

        contact_index.set_people_for_tests(
            [
                contact_index.Person(
                    handle="c_persona",
                    display_name=PERSON,
                    numbers=("+15555550123",),
                    number_hashes=frozenset({phone_ids.hash("+15555550123")}),
                    emails=("persona@example.com",),
                    email_hashes=frozenset({address_hash.address_hash("persona@example.com")}),
                )
            ]
        )

    def _write_notebook(self, text: str) -> None:
        from tools.memory_tool import MemoryStore

        disk = MemoryStore()
        disk.load_from_disk()
        added = disk.add("memory", text)
        self.assertTrue(added.get("success"), added)

    def _confirm_person(self) -> str:
        self._install_person()
        self._seed_episode()
        self.provider._current_user_message = "Forget " + PERSON
        listed = json.loads(
            forget.handle_forget_memory(
                self.provider,
                {"description": PERSON, "confirm": False},
            )
        )
        self.assertTrue(listed.get("ok"), listed)
        ids = [
            candidate["id"]
            for group in listed.get("groups") or []
            for candidate in group.get("candidates") or []
        ]
        self.assertIn("person:c_persona", ids, listed)
        return "person:c_persona"

    def test_file_check_cannot_run_between_cascade_and_sweep(self) -> None:
        """run_file_check must not enter while cascade has returned and sweep has not."""
        target = self._confirm_person()
        self._write_notebook(FACT_TEXT)
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "fact-notebook",
                "memory",
                FACT_TEXT,
                "",
                "active",
                now,
                now,
                now,
                None,
                "notify",
            ),
        )
        self.conn.commit()

        gap_opened = threading.Event()
        allow_sweep = threading.Event()
        in_gap = {"v": False}
        saw = {"during": None}
        real_cascade = forget.forget_cascade
        real_sweep = forget._sweep_notebook
        real_load = fact_index._load_file_entry_set

        def cascade(*args, **kwargs):
            result = real_cascade(*args, **kwargs)
            # The sweep's own fact erase calls cascade again. Only the outer
            # return opens the gap the checker is looking for.
            if not gap_opened.is_set():
                in_gap["v"] = True
                gap_opened.set()
            return result

        def sweep(*args, **kwargs):
            held = getattr(store, "process_lock_held_by_current_thread", lambda: False)()
            if not held:
                allow_sweep.wait(5)
            in_gap["v"] = False
            return real_sweep(*args, **kwargs)

        def load(home):
            if saw["during"] is None:
                saw["during"] = in_gap["v"]
            return real_load(home)

        other = store.open_store(self.home)
        outcome = {}
        worker = threading.Thread(target=lambda: None)

        def run_forget() -> None:
            self.provider._current_user_message = "Yes forget " + PERSON
            outcome["body"] = json.loads(
                forget.handle_forget_memory(
                    self.provider,
                    {
                        "description": PERSON,
                        "confirm": True,
                        "target_ids": [target],
                    },
                )
            )

        try:
            with mock.patch.object(forget, "forget_cascade", cascade), mock.patch.object(
                forget, "_sweep_notebook", sweep
            ), mock.patch.object(fact_index, "_load_file_entry_set", load):
                worker = threading.Thread(target=run_forget)
                worker.start()
                opened = gap_opened.wait(5)
                if opened:
                    fact_index.run_file_check(other, self.home, force=True)
        finally:
            allow_sweep.set()
            worker.join(10)
            other.close()
        self.assertTrue(opened, outcome)
        self.assertFalse(worker.is_alive())
        self.assertFalse(
            saw["during"],
            "file_check ran between the cascade commit and the notebook sweep",
        )

    def test_read_during_forget_network_step_returns_nothing(self) -> None:
        """A second connection reads while forget is in its network step."""
        target = self._confirm_person()
        entered = threading.Event()
        release = threading.Event()
        real = forget._run_bound_proactive

        def network(conn, snapshot, turn_id=""):
            entered.set()
            release.wait(8)
            return real(conn, snapshot, turn_id)

        other = store.open_store(self.home)
        read = {"text": None}

        def reader() -> None:
            self.assertTrue(entered.wait(5))
            read["text"] = retrieve.retrieve_episodes(
                other, PERSON, platform="tui", parent_session_id=""
            )

        watcher = threading.Thread(target=reader)
        worker = threading.Thread(target=lambda: None)
        try:
            with mock.patch.object(forget, "_run_bound_proactive", network):
                self.provider._current_user_message = "Yes forget " + PERSON

                def run_forget() -> None:
                    forget.handle_forget_memory(
                        self.provider,
                        {
                            "description": PERSON,
                            "confirm": True,
                            "target_ids": [target],
                        },
                    )

                worker = threading.Thread(target=run_forget)
                worker.start()
                watcher.start()
                watcher.join(8)
        finally:
            release.set()
            watcher.join(8)
            worker.join(8)
            other.close()
        self.assertFalse(watcher.is_alive())
        self.assertEqual("", read["text"])

    def test_second_forget_waits_instead_of_taking_the_marker(self) -> None:
        """A second forget that starts during the network step waits.

        The first thread keeps the marker through its cascade and sweep.
        The marker is clear after both finish.
        """
        target = self._confirm_person()
        self._write_notebook(FACT_TEXT)
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO facts (id, target, text, tag, state, learned_at, indexed_at, "
            "updated_at, superseded_at, source) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                "fact-notebook",
                "memory",
                FACT_TEXT,
                "",
                "active",
                now,
                now,
                now,
                None,
                "notify",
            ),
        )
        self.conn.commit()
        other = store.open_store(self.home)
        provider2 = _ForgetProvider(other)
        provider2._hermes_home = self.home
        provider2._current_user_message = "Forget " + PERSON
        listed = json.loads(
            forget.handle_forget_memory(
                provider2,
                {"description": PERSON, "confirm": False},
            )
        )
        self.assertTrue(listed.get("ok"), listed)

        first_in = threading.Event()
        observed = threading.Event()
        progress = threading.Event()
        first_ident = {"id": None}
        where = {"v": ""}
        order: list[str] = []
        owned = {"cascade": False, "sweep": False}
        real_network = forget._run_bound_proactive
        real_cascade = forget.forget_cascade
        real_sweep = forget._sweep_notebook

        def on_wait() -> None:
            if not where["v"]:
                where["v"] = "waiting"
            progress.set()

        def network(conn, snapshot, turn_id=""):
            if not first_in.is_set():
                first_ident["id"] = threading.get_ident()
                order.append("first-network")
                first_in.set()
                observed.wait(8)
            else:
                order.append("second-network")
                if not where["v"]:
                    where["v"] = "network"
                progress.set()
            return real_network(conn, snapshot, turn_id)

        def cascade(*args, **kwargs):
            ident = threading.get_ident()
            if ident == first_ident["id"] and "first-cascade" not in order:
                order.append("first-cascade")
                owned["cascade"] = store.forget_owned_by_current_thread()
            elif ident != first_ident["id"] and "second-cascade" not in order:
                order.append("second-cascade")
            return real_cascade(*args, **kwargs)

        def sweep(provider, name):
            if threading.get_ident() == first_ident["id"]:
                order.append("first-sweep")
                owned["sweep"] = store.forget_owned_by_current_thread()
            else:
                order.append("second-sweep")
            return real_sweep(provider, name)

        def run(provider) -> None:
            provider._current_user_message = "Yes forget " + PERSON
            forget.handle_forget_memory(
                provider,
                {
                    "description": PERSON,
                    "confirm": True,
                    "target_ids": [target],
                },
            )

        hook = getattr(store, "set_marker_wait_hook_for_tests", None)
        if hook is not None:
            hook(on_wait)
        first = threading.Thread(target=run, args=(self.provider,), daemon=True)
        second = threading.Thread(target=run, args=(provider2,), daemon=True)
        try:
            # The restart check takes store.locked before the marker. On the
            # old writer wait that holds this thread until the first forget
            # finishes, so the marker race would never be reached.
            with mock.patch.object(
                forget, "expire_orphan_hold_on_restart", lambda _provider: None
            ), mock.patch.object(forget, "_run_bound_proactive", network), mock.patch.object(
                forget, "forget_cascade", cascade
            ), mock.patch.object(forget, "_sweep_notebook", sweep):
                first.start()
                self.assertTrue(first_in.wait(5))
                second.start()
                self.assertTrue(progress.wait(5), order)
                self.assertEqual(
                    where["v"],
                    "waiting",
                    "the second forget took the marker during the first network step",
                )
                observed.set()
                first.join(10)
                second.join(10)
        finally:
            observed.set()
            first.join(10)
            second.join(10)
            if hook is not None:
                hook(None)
            other.close()
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertLess(order.index("first-cascade"), order.index("second-network"), order)
        self.assertLess(order.index("first-sweep"), order.index("second-network"), order)
        self.assertTrue(owned["cascade"], order)
        self.assertTrue(owned["sweep"], order)
        self.assertFalse(store.forget_in_progress())

    def test_hung_network_step_does_not_block_writers(self) -> None:
        """A proactive call stuck before the cascade does not block writers.

        Pending writes, the file check, and a consolidation commit finish
        while that call is still blocked. They only share the process lock
        with the cascade and the sweep, which have not started.
        """
        target = self._confirm_person()
        now = "2026-06-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, consolidation_generation, "
            "forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "pend-weather",
                "s-race",
                2,
                "A note about the weather.",
                "",
                now,
                now,
                0,
                0,
                now,
                "fp-weather",
            ),
        )
        self.conn.commit()
        entered = threading.Event()
        release = threading.Event()
        held = {"during": None}
        real = forget._run_bound_proactive

        def network(conn, snapshot, turn_id=""):
            held["during"] = store.process_lock_held_by_current_thread()
            entered.set()
            release.wait(8)
            return real(conn, snapshot, turn_id)

        other = store.open_store(self.home)
        commit_provider = _ForgetProvider(other)
        outcome = {"error": None, "pending_id": None, "check": None, "committed": None}

        def operations() -> None:
            try:
                self.assertTrue(entered.wait(5))
                with store.locked(other):
                    outcome["pending_id"] = pending.write_pending(
                        other,
                        session_id="s-race",
                        turn_index=3,
                        user_text="A later note about the yard.",
                        assistant_text="",
                        user_time=now,
                        assistant_time=now,
                        disposition="keep",
                    )
                outcome["check"] = fact_index.run_file_check(other, self.home, force=True)
                if other.in_transaction:
                    other.rollback()
                token = forget.begin_consolidation(other)
                if other.in_transaction:
                    other.rollback()
                rows = list(other.execute("SELECT * FROM pending_turns"))
                if other.in_transaction:
                    other.rollback()
                weather = [row["id"] for row in rows if row["id"] == "pend-weather"]
                outcome["committed"] = consolidate._commit(
                    commit_provider,
                    token,
                    rows,
                    [],
                    weather,
                )
            except BaseException as exc:
                outcome["error"] = exc

        worker = threading.Thread(target=operations, daemon=True)
        forget_thread = threading.Thread(target=lambda: None, daemon=True)
        finished_during_hang = False
        try:
            with mock.patch.object(forget, "_run_bound_proactive", network):
                self.provider._current_user_message = "Yes forget " + PERSON

                def run_forget() -> None:
                    forget.handle_forget_memory(
                        self.provider,
                        {
                            "description": PERSON,
                            "confirm": True,
                            "target_ids": [target],
                        },
                    )

                forget_thread = threading.Thread(target=run_forget, daemon=True)
                forget_thread.start()
                worker.start()
                self.assertTrue(entered.wait(5))
                worker.join(5)
                finished_during_hang = not worker.is_alive()
        finally:
            release.set()
            worker.join(8)
            forget_thread.join(8)
            other.close()
        self.assertTrue(
            finished_during_hang,
            "writers waited out the hung network step",
        )
        self.assertFalse(worker.is_alive())
        self.assertIsNone(outcome["error"])
        self.assertFalse(held["during"])
        self.assertTrue(outcome["pending_id"])
        self.assertIsInstance(outcome["check"], dict)
        self.assertTrue(outcome["committed"])
        self.assertFalse(forget_thread.is_alive())


if __name__ == "__main__":
    unittest.main()
