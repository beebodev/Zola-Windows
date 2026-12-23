"""Episode attribution, limits, capture, and planted census failures."""

from __future__ import annotations

import ast
import json
import os
import sqlite3
import time
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
    sys.path.insert(0, _entry)

import consolidate
import forget
import identity
import log as memlog
import store
import taint
import turn_context
from world import claim_engine, claim_writer, fingerprints, memory_tools, stages
import read_common

NOW = "2026-06-01T12:00:00Z"


class _Store(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4r_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        forget.set_client_origin_override_for_tests(True)
        self.conn = store.open_store(self.home)
        taint.set_store_path_for_tests(self.home / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _key: None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)

    def tearDown(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        token = getattr(self, "_turn_token", None)
        if token is not None:
            from tools.approval_context import _approval_turn_id

            _approval_turn_id.reset(token)
        taint.reset_store_path_for_tests()
        turn_context.clear_all_for_tests()
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        forget.set_client_origin_override_for_tests(None)
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        self._dir.cleanup()

    def _pending(self, session_id: str) -> sqlite3.Row:
        pending_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, consolidation_generation, "
            "forget_hold, created_at, turn_fingerprint) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                pending_id,
                session_id,
                1,
                "We covered the crate today.",
                "Noted.",
                NOW,
                NOW,
                0,
                0,
                NOW,
                "fp",
            ),
        )
        self.conn.commit()
        return self.conn.execute(
            "SELECT * FROM pending_turns WHERE id = ?", (pending_id,)
        ).fetchone()

    def _commit_episode(self, row: sqlite3.Row) -> str:
        payload = {
            "episodes": [
                {
                    "summary": "A crate arrived.",
                    "significance": "event",
                    "entities": [],
                    "fact_refs": [],
                    "source_turn_range": {
                        "start_pending_id": row["id"],
                        "end_pending_id": row["id"],
                    },
                    "event_time": None,
                    "event_time_basis": "unknown",
                    "event_time_evidence": None,
                    "open_items": [],
                }
            ]
        }
        ok, episodes = consolidate.validate_episodes(payload, [row], self.conn)
        self.assertTrue(ok, episodes)
        token = forget.begin_consolidation(self.conn)
        self.assertTrue(
            consolidate._commit(_Conn(self.conn), token, [row], episodes, [row["id"]])
        )
        stored = self.conn.execute("SELECT id FROM episodes").fetchone()
        self.assertIsNotNone(stored)
        return stored["id"]


class _Conn:
    def __init__(self, conn):
        self._conn = conn
        self._shutting_down = False


class EpisodeTests(_Store):
    def test_untainted_episode_has_no_source_and_no_claim(self) -> None:
        episode_id = self._commit_episode(self._pending("s-clean"))
        rows = self.conn.execute(
            "SELECT tainted, source_channel, source_ref FROM episode_attribution WHERE episode_id = ?",
            (episode_id,),
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["tainted"], 0)
        self.assertIsNone(rows[0]["source_channel"])
        self.assertIsNone(rows[0]["source_ref"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_tainted_episode_uses_seen_items_not_principal(self) -> None:
        taint.mark_tainted("s-tainted")
        pinned = datetime.fromisoformat(NOW.replace("Z", "+00:00"))
        fingerprints.capture(
            self.conn, "s-tainted", "email", "m1", "hash", "The puppy has a blue collar.", pinned
        )
        fingerprints.capture(
            self.conn,
            "s-tainted",
            "email",
            "m-later",
            "hash",
            "A later note.",
            pinned + timedelta(days=1),
        )
        episode_id = self._commit_episode(self._pending("s-tainted"))
        rows = self.conn.execute(
            "SELECT tainted, source_channel, source_ref FROM episode_attribution WHERE episode_id = ?",
            (episode_id,),
        ).fetchall()
        self.assertEqual([(row["tainted"], row["source_channel"], row["source_ref"]) for row in rows], [(1, "email", "m1")])
        self.assertNotEqual(rows[0]["source_ref"], "principal")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)
        fingerprints.forget_item(self.conn, "m1")
        cleared = self.conn.execute(
            "SELECT source_ref FROM episode_attribution WHERE episode_id = ?",
            (episode_id,),
        ).fetchone()
        self.assertIsNone(cleared["source_ref"])
        forget.forget_cascade(
            self.conn,
            [{"id": episode_id, "kind": forget.RECORD_KIND_EPISODE}],
            reason="test",
        )
        left = self.conn.execute(
            "SELECT COUNT(*) FROM episode_attribution WHERE episode_id = ?",
            (episode_id,),
        ).fetchone()[0]
        self.assertEqual(left, 0)


class LimitTests(_Store):
    def setUp(self) -> None:
        super().setUp()
        self.person = identity.propose_entity(self.conn, "Person Gamma", "person")
        self.conn.commit()

    def _save(self, text: str, **kwargs):
        claim = {
            "subject_id": kwargs.pop("subject_id", self.person),
            "predicate": "running_state",
            "claim_kind": "condition",
            "value_text": text,
        }
        if "mask_kind" in kwargs:
            claim["mask_kind"] = kwargs.pop("mask_kind")
        with stages.use_harness(("running_state",)):
            return claim_writer.propose(
                self.conn,
                session_id=kwargs.pop("session_id", "sess"),
                turn_id="t1",
                user_message=kwargs.pop("user_message", "I left the garage door up."),
                claims=kwargs.pop("claims", [claim]),
                sources=kwargs.pop(
                    "sources",
                    [{"text": "unrelated crate", "channel": "email", "item_id": "m", "party_id": self.person, "observed_at": kwargs.pop("observed_at", None)}],
                ),
                coverage="present",
                prepared_generation=forget.get_consolidation_generation(self.conn),
            )

    def test_limits_refuse_the_claim(self) -> None:
        self.assertEqual(self._save("x" * 301)["reason"], "value_over_l1")
        copied = "alpha bravo charlie delta echo foxtrot golf hotel"
        refused = self._save(
            "garage",
            sources=[{"text": copied, "channel": "email", "item_id": "m", "party_id": self.person}],
            claims=[
                {
                    "subject_id": self.person,
                    "predicate": "running_state",
                    "claim_kind": "condition",
                    "value_text": copied,
                }
            ],
        )
        self.assertEqual(refused["reason"], "value_over_l2")
        self.assertEqual(self._save("code", mask_kind="verification_code")["reason"], "l7")
        self.assertEqual(self._save("1234567")["reason"], "l7")
        old = (datetime.now(timezone.utc) - timedelta(days=40)).strftime("%Y-%m-%dT%H:%M:%SZ")
        quoted = "The starter on Vehicle 1 is gone today."
        aged = self._save(
            "starter gone",
            user_message=quoted,
            sources=[{
                "text": quoted,
                "channel": "email",
                "item_id": "m",
                "party_id": self.person,
                "internalDate": old,
            }],
        )
        self.assertEqual(aged["reason"], "age_gate")
        missing = self._save("garage door up", subject_id="")
        self.assertEqual(missing["reason"], "l6")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 0)

    def test_reproduction_stays_under_thirty_percent(self) -> None:
        source = "garage door up " + " ".join(f"word{i}" for i in range(40))
        saved = self._save(
            "garage door up",
            user_message="I left the garage door up",
            sources=[{"text": source, "channel": "email", "item_id": "m", "party_id": self.person}],
        )
        self.assertEqual(saved["status"], "saved")
        stored = self.conn.execute("SELECT value_text FROM claims").fetchone()[0]
        source_words = source.split()
        overlap = len(set(stored.split()) & set(source_words)) / len(source_words)
        self.assertLessEqual(overlap, 0.30)
        calls = []

        class _Client:
            def complete_structured(self, **_kwargs):
                calls.append("complete")

        import types
        llm = types.ModuleType("llm")
        llm.complete_structured = _Client().complete_structured
        sys.modules["llm"] = llm
        try:
            again = self._save("garage door up")
        finally:
            sys.modules.pop("llm", None)
        self.assertEqual(again["status"], "saved")
        self.assertEqual(calls, [])
        self.assertEqual(
            self._save(
                "garage",
                sources=[{"text": source, "channel": "email", "item_id": "m", "party_id": self.person}],
                claims=[{
                    "subject_id": self.person,
                    "predicate": "running_state",
                    "claim_kind": "condition",
                    "value_text": " ".join(source.split()[:8]),
                }],
            )["reason"],
            "value_over_l2",
        )

    def test_undo_and_db_failure_are_not_a_save(self) -> None:
        saved = self._save("garage door up")
        self.assertEqual(saved["status"], "saved")
        undone = claim_writer.undo_latest(
            self.conn, session_id="sess", turn_id="t1", party_id="principal"
        )
        self.assertEqual(undone["status"], "undone")
        real = claim_engine.write_batch

        def _boom(*_args, **_kwargs):
            raise sqlite3.OperationalError("disk")

        claim_engine.write_batch = _boom
        try:
            failed = self._save("garage door up")
        finally:
            claim_engine.write_batch = real
        self.assertEqual(failed["status"], "not_saved")
        self.assertEqual(failed["reason"], "db_error")
        self.assertNotIn("noted", json.dumps(failed).lower())

    def test_writer_commit_on_the_large_store(self) -> None:
        for index in range(400):
            identity.propose_entity(self.conn, f"Person {index}", "person")
        self.conn.commit()
        times = []
        with stages.use_harness(("running_state",)):
            for index in range(20):
                started = time.perf_counter()
                saved = claim_writer.propose(
                    self.conn,
                    session_id="sess-large",
                    turn_id=f"t{index}",
                    user_message="I left the garage door up.",
                    claims=[{
                        "subject_id": self.person,
                        "predicate": "running_state",
                        "claim_kind": "condition",
                        "value_text": f"garage door up {index}",
                    }],
                    sources=[{"text": "unrelated", "channel": "email", "item_id": "m", "party_id": self.person}],
                    coverage="present",
                    prepared_generation=forget.get_consolidation_generation(self.conn),
                )
                times.append(time.perf_counter() - started)
                self.assertEqual(saved["status"], "saved")
        ordered = sorted(times)
        p50 = ordered[len(ordered) // 2]
        p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
        print(f"WRITER_COMMIT p50={p50:.4f} p95={p95:.4f} max={max(times):.4f}")
        self.assertLess(max(times), 0.5)


class CaptureTests(_Store):
    def test_capture_failure_leaves_the_tool_result(self) -> None:
        turn_context.record_pre_llm_call(
            turn_id="turn-c",
            task_id="sess-c",
            session_id="sess-c",
            platform="tui",
            user_message="Read the mail.",
        )
        from tools.approval_context import _approval_turn_id

        self._turn_token = _approval_turn_id.set("turn-c")
        payload = {"id": "m1", "subject": "Crate"}
        before = read_common.mark_then_frame(
            "gmail_read",
            payload,
            empty_key="messages",
            log_event="gmail_read",
            log_fields={"count": 1},
        )
        fingerprints.set_capture_connection_for_tests(self.conn)

        def _raise(*_args, **_kwargs):
            raise sqlite3.OperationalError("capture")

        real = fingerprints.capture
        fingerprints.capture = _raise
        try:
            after = read_common.mark_then_frame(
                "gmail_read",
                payload,
                empty_key="messages",
                log_event="gmail_read",
                log_fields={"count": 1},
            )
        finally:
            fingerprints.capture = real
        self.assertEqual(before, after)
        fingerprints.capture_shown("sess-c", "email", "m1", "The puppy has a blue collar.")
        self.assertEqual(
            self.conn.execute("SELECT state FROM fingerprint_seen WHERE item_id = 'm1'").fetchone()[0],
            "present",
        )

    def test_taint_without_capture_is_unknown(self) -> None:
        taint.mark_tainted("sess-bare")
        self.assertEqual(
            fingerprints.coverage(
                self.conn, "sess-bare", tainted=True, now=datetime.now(timezone.utc)
            ),
            "unknown",
        )


class CensusPlantTests(unittest.TestCase):
    def test_end_and_dispute_have_one_production_caller(self) -> None:
        callers = {name: [] for name in ("end_relationship", "record_dispute")}
        for path in _MEMORY.rglob("*.py"):
            if "tests" in path.parts:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if node.func.attr not in callers:
                    continue
                base = node.func.value
                if isinstance(base, ast.Name) and base.id == "claim_engine":
                    callers[node.func.attr].append(path.name)
        self.assertEqual(callers["end_relationship"], ["claim_writer.py"])
        self.assertEqual(callers["record_dispute"], ["claim_writer.py"])
        names = [item["name"] for item in memory_tools.schemas()]
        self.assertEqual(names, ["zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"])

    def test_planted_second_writer_background_model_and_state(self) -> None:
        from test_p11_t0_census import census_problems, parse_writes

        writes, meta, dynamic, _phone = parse_writes()
        planted = list(writes) + [("consolidate", "plant_write", "claims", "INSERT")]
        problems = census_problems(planted, meta, dynamic)
        self.assertTrue(any("consolidate.plant_write" in item and "claims" in item for item in problems))

        def _calls(tree, name):
            found = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                    if node.func.attr == name or node.func.attr.startswith("complete"):
                        found.append(node.func.attr)
                    base = node.func.value
                    if isinstance(base, ast.Name) and base.id == "llm":
                        found.append("llm")
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        text = ast.unparse(target)
                        if any(token in text for token in ("direct_knowledge", "pr2_promotes", "record_state")):
                            found.append(text)
            return found

        save_files = [
            _MEMORY / "world" / "claim_writer.py",
            _MEMORY / "world" / "writes.py",
            _MEMORY / "world" / "memory_tools.py",
        ]
        for path in save_files:
            hits = _calls(ast.parse(path.read_text(encoding="utf-8")), "propose")
            self.assertFalse(any(item != "propose" for item in hits), path.name)
        consolidate_hits = _calls(ast.parse((_MEMORY / "consolidate.py").read_text(encoding="utf-8")), "propose")
        self.assertNotIn("propose", consolidate_hits)
        planted_tree = ast.parse("def plant():\n    claim_writer.propose()\n    llm.complete_structured()\n    row.direct_knowledge = 1\n")
        planted_hits = _calls(planted_tree, "propose")
        self.assertIn("propose", planted_hits)
        self.assertIn("complete_structured", planted_hits)
        self.assertIn("llm", planted_hits)
        self.assertTrue(any("direct_knowledge" in item for item in planted_hits))


if __name__ == "__main__":
    unittest.main()
