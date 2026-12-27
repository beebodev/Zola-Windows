"""P11-T3 Phase 4 review items (Claude Phase 3 not accepted)."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock
_PDT = timezone(timedelta(hours=-7), name="PDT")

_MEMORY = Path(__file__).resolve().parents[1]
_FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_WORKSPACE = _MEMORY.parent / "zola_workspace"
for _entry in (str(_HERMES), str(_WORKSPACE), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_WORKSPACE))
sys.path.insert(0, str(_MEMORY))

import consolidate
import forget
import identity
import log as memlog
import origin
import retrieve
import store
import time_context
import turn_context
import vocabulary
from agent.memory_manager import build_memory_context_block
from agent.turn_context import compose_user_api_content
from provider import ZolaMemoryProvider
from world import assembler, claim_engine, generation as read_gen, identifier_lookup, interface, sensitivity, stages
from world import hermes_adapter as adapter_mod

DAY0 = datetime(2026, 6, 3, tzinfo=timezone.utc)
PERSON = "Person Phase4"
SUMMARY = "Person Phase4 toured Harbor 9."


def _stamp(moment: datetime) -> str:
    return time_context.utc_stamp(moment)


def _day(n: int) -> datetime:
    return DAY0 + timedelta(days=n)


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t4_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        interface.reset_session_tracking_for_tests()
        read_gen.set_assemble_mid_hook_for_tests(None)
        adapter_mod.set_adapter_stall_for_tests(0.0)
        forget.set_client_origin_override_for_tests(None)
        self.conn = store.open_store(self.home)
        forget._origin_override = True

    def tearDown(self) -> None:
        forget._origin_override = None
        read_gen.set_assemble_mid_hook_for_tests(None)
        adapter_mod.set_adapter_stall_for_tests(0.0)
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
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

    def _episode(self, summary: str, entity_id: str) -> str:
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, summary, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity_id),
        )
        self.conn.commit()
        return episode_id


class StaleContextTests(_Case):
    def test_forget_after_read_start_withholds_context(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        eid = self._episode(SUMMARY, entity)
        start = read_gen.current_read_generation(self.conn)

        def _bump_mid(_conn):
            forget.forget_cascade(
                _conn,
                [{"id": eid, "kind": "episode"}],
                reason="tool",
                terms_source=PERSON,
            )

        read_gen.set_assemble_mid_hook_for_tests(_bump_mid)
        out = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            PERSON,
            platform="tui",
        )
        self.assertEqual(out["text"], "")
        self.assertGreater(read_gen.current_read_generation(self.conn), start)

    def test_harness_correction_bump_during_assembly_withholds(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)

        def _correction_during_assemble(conn) -> None:
            read_gen.harness_bump_read_generation_for_tests(conn)

        read_gen.set_assemble_mid_hook_for_tests(_correction_during_assemble)
        out = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            PERSON,
            platform="tui",
        )
        self.assertEqual(out["text"], "")


class AdapterRecallTests(_Case):
    def setUp(self) -> None:
        super().setUp()
        forget._origin_override = None
        entity = consolidate._upsert_entity(self.conn, None, "Alpine Quill", "person", None)
        self._episode(
            "Brian discussed the Cedar demo with Alpine Quill · still open: call Cedar",
            entity,
        )

    def test_adapter_returns_episode_block_with_ticket(self) -> None:
        import registry

        origin.grant_turn_for_tests("turn-p4", "Tell me about Alpine Quill Cedar demo")
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("sess-p4", provider)
        turn_context.pre_llm_call_hook(
            session_id="sess-p4",
            turn_id="turn-p4",
            task_id="task-p4",
            platform="tui",
            parent_session_id="",
            user_message="Tell me about Alpine Quill Cedar demo",
        )
        result = adapter_mod.pre_llm_call_hook(
            session_id="sess-p4",
            turn_id="turn-p4",
            task_id="task-p4",
            platform="tui",
            parent_session_id="",
            user_message="Tell me about Alpine Quill Cedar demo",
        )
        self.assertIsNotNone(result)
        text = str(result.get("context") or "")
        self.assertIn(retrieve.EPISODES_BLOCK_HEADER, text)
        self.assertIn("Cedar", text)
        self.assertNotIn("<memory-context>", text)


class B7AdapterPathRecallTests(_Case):
    """Adapter-path equivalents for episode recall cases (B7)."""

    def _adapter_with_ticket(
        self,
        *,
        session_id: str,
        turn_id: str,
        query: str,
        platform: str = "tui",
        parent: str = "",
    ):
        import registry

        origin.grant_turn_for_tests(turn_id, query)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = platform
        provider._parent_session_id = parent
        registry.put(session_id, provider)
        turn_context.pre_llm_call_hook(
            session_id=session_id,
            turn_id=turn_id,
            task_id=turn_id,
            platform=platform,
            parent_session_id=parent,
            user_message=query,
        )
        return adapter_mod.pre_llm_call_hook(
            session_id=session_id,
            turn_id=turn_id,
            task_id=turn_id,
            platform=platform,
            parent_session_id=parent,
            user_message=query,
        )

    def setUp(self) -> None:
        super().setUp()
        forget._origin_override = None

    def test_adapter_block_shape_matches_episode_recall(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, "Alpine Quill", "person", None)
        eid = str(uuid.uuid4())
        src = "2026-10-03T15:00:00-07:00"
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                eid,
                "Brian chose Alpine Quill for the Cedar demo project.",
                "2026-10-02",
                '["call Cedar"]',
                src,
            ),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (eid, entity),
        )
        self.conn.commit()
        now = datetime(2026, 10, 4, 12, 0, tzinfo=_PDT)
        time_context.set_clock_for_tests(lambda: now, timezone=_PDT)
        query = "Tell me about Alpine Quill Cedar demo"
        result = self._adapter_with_ticket(
            session_id="sess-b7-shape",
            turn_id="turn-b7-shape",
            query=query,
        )
        self.assertIsNotNone(result)
        text = str(result.get("context") or "")
        self.assertIn(retrieve.EPISODES_BLOCK_HEADER, text)
        self.assertIn("still open: call Cedar", text)
        self.assertIn("yesterday", text)
        self.assertNotIn("hours ago", text)

    def test_adapter_empty_for_unrelated_or_non_brian(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, "Alpine Quill", "person", None)
        eid = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                eid,
                "Brian chose Alpine Quill for the Cedar demo project.",
                "2026-10-02",
                "[]",
                "2026-10-03T15:00:00-07:00",
            ),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (eid, entity),
        )
        self.conn.commit()
        miss = self._adapter_with_ticket(
            session_id="sess-b7-miss",
            turn_id="turn-b7-miss",
            query="What's a good movie for tonight?",
        )
        self.assertTrue(miss is None or not str(miss.get("context") or "").strip())
        origin.clear_for_tests()
        origin.grant_turn_for_tests("turn-cron", "Alpine Quill Cedar demo project")
        import registry

        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "cron"
        provider._parent_session_id = ""
        registry.put("sess-cron", provider)
        blocked = adapter_mod.pre_llm_call_hook(
            session_id="sess-cron",
            turn_id="turn-cron",
            platform="cron",
            parent_session_id="",
            user_message="Alpine Quill Cedar demo project",
        )
        self.assertTrue(blocked is None or not str(blocked.get("context") or "").strip())


class SensitivityAndCallerTests(_Case):
    def test_sensitive_claim_withheld_for_both_callers(self) -> None:
        vehicle = consolidate._upsert_entity(self.conn, None, "Vehicle S", "vehicle", None)
        self.conn.commit()
        with stages.use_harness(("owns",)):
            written = claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "predicate": "owns",
                        "claim_kind": "relationship",
                        "object_kind": "entity",
                        "object_entity_id": vehicle,
                        "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "channel": "conversation",
                        "source_ref": "ref-s",
                        "lineage_root": "l-s",
                        "sensitivity": "sensitive",
                        "observed_at": _stamp(DAY0),
                    }
                ],
            )
        self.assertTrue(written.get("ok"), written)
        with stages.use_harness(("owns",)):
            for caller, purpose in (
                ("hermes_turn", "conversation"),
                ("background", "judgment"),
            ):
                out = interface.read_context(
                    self.conn, caller, purpose, "Vehicle S", platform="tui"
                )
                self.assertNotIn("Vehicle S", out.get("text") or "")
                self.assertGreater(out.get("withheld_sensitive") or 0, 0)

    def test_unknown_caller_and_purpose_get_nothing(self) -> None:
        out_c = interface.read_context(self.conn, "model_tool", "conversation", "x")
        self.assertFalse(out_c["ok"])
        out_p = interface.read_context(self.conn, "hermes_turn", "recall_tool", "x")
        self.assertFalse(out_p["ok"])

    def test_who_is_refuses_bad_pair(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        identity.add_identifier(self.conn, entity, "phone", "hash-bad-pair", "test")
        self.conn.commit()
        out = identifier_lookup.who_is(self.conn, "cron_agent", "hash-bad-pair", "phone")
        self.assertFalse(out["ok"])
        self.assertEqual(out["reason"], "unknown_caller")


class FailureTableTests(_Case):
    def test_store_gate_unavailable_yields_no_episode_text(self) -> None:
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)
        with mock.patch.object(store, "gate_memory_read", return_value=None):
            text = retrieve.retrieve_episodes(
                self.conn, PERSON, platform="tui", parent_session_id=""
            )
        self.assertEqual(text, "")

    def test_adapter_deadline_with_forget_marker_held(self) -> None:
        import registry

        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(SUMMARY, entity)
        forget._origin_override = None
        origin.grant_turn_for_tests("turn-lock", PERSON)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("sess-lock", provider)

        def _hold_forget() -> None:
            store.mark_forget_started()
            time.sleep(adapter_mod.ADAPTER_DEADLINE_S + 1.0)
            store.mark_forget_finished()

        threading.Thread(target=_hold_forget, daemon=True).start()
        t0 = time.perf_counter()
        result = adapter_mod.pre_llm_call_hook(
            session_id="sess-lock",
            turn_id="turn-lock",
            platform="tui",
            parent_session_id="",
            user_message=PERSON,
        )
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, adapter_mod.ADAPTER_DEADLINE_S + 0.75)
        self.assertLess(elapsed, 30.0)
        self.assertTrue(result is None or not str((result or {}).get("context") or "").strip())


class RenderAndDedupeTests(_Case):
    def test_runner_harness_render_has_source_and_date(self) -> None:
        vehicle = consolidate._upsert_entity(self.conn, None, "Vehicle 4Runner", "vehicle", None)
        owned = consolidate._upsert_entity(self.conn, None, "Vehicle Ended", "vehicle", None)
        event = consolidate._upsert_entity(self.conn, None, "Event Dispute", "event", None)
        other = consolidate._upsert_entity(self.conn, None, "Person Other", "person", None)
        self.conn.commit()
        observed = _stamp(DAY0)
        with stages.use_harness(("running_state",)):
            claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": vehicle,
                        "predicate": "running_state",
                        "claim_kind": "condition",
                        "object_kind": "text",
                        "value_text": "not_running",
                        "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "channel": "conversation",
                        "source_ref": "ref-run",
                        "lineage_root": "l-run",
                        "sensitivity": "ordinary",
                        "observed_at": observed,
                        "valid_from": observed,
                        "valid_from_basis": "stated",
                    }
                ],
            )
            time_context.set_clock_for_tests(lambda: _day(8))
            day8 = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Vehicle 4Runner",
                platform="tui",
            )
            self.assertIn("conversation", day8["text"])
            self.assertIn(observed, day8["text"])
            self.assertIn("not_running", day8["text"])
            self.assertIn("unknown whether this is still so", day8["text"])
            time_context.set_clock_for_tests(lambda: _day(11))
            day11 = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Vehicle 4Runner running_state",
                platform="tui",
            )
            self.assertIn("as of last evidence", day11["text"])
            self.assertIn(observed, day11["text"])
        with stages.use_harness(("occurs_at",)):
            first = claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": event,
                        "predicate": "occurs_at",
                        "claim_kind": "attribute",
                        "object_kind": "date",
                        "value_date": "2026-06-03T18:00:00Z",
                        "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "channel": "conversation",
                        "source_ref": "ref-d1",
                        "lineage_root": "l-d1",
                        "sensitivity": "ordinary",
                        "observed_at": _stamp(_day(3)),
                    }
                ],
            )
            claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": event,
                        "predicate": "occurs_at",
                        "claim_kind": "attribute",
                        "object_kind": "date",
                        "value_date": "2026-06-04T18:00:00Z",
                        "source_party_id": other,
                        "channel": "email",
                        "source_ref": "ref-d2",
                        "lineage_root": "l-d2",
                        "sensitivity": "ordinary",
                        "observed_at": _stamp(_day(4)),
                    }
                ],
            )
            dispute = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Event Dispute",
                platform="tui",
            )
            self.assertIn("these reports do not agree", dispute["text"])
            self.assertIn("conversation", dispute["text"])
            self.assertIn("email", dispute["text"])
            self.assertTrue(first.get("ok"), first)
        with stages.use_harness(("owns",)):
            claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "predicate": "owns",
                        "claim_kind": "relationship",
                        "object_kind": "entity",
                        "object_entity_id": owned,
                        "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "channel": "conversation",
                        "source_ref": "ref-own",
                        "lineage_root": "l-own",
                        "sensitivity": "ordinary",
                        "observed_at": observed,
                        "valid_from": observed,
                        "valid_from_basis": "stated",
                        "valid_to": _stamp(_day(5)),
                        "valid_to_basis": "stated",
                    }
                ],
            )
            time_context.set_clock_for_tests(lambda: _day(8))
            ended = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "Vehicle Ended",
                platform="tui",
            )
            self.assertIn("ended", ended["text"])
            self.assertIn("conversation", ended["text"])
            self.assertIn(observed, ended["text"])

    def test_episode_text_dedupes_matching_claim_value(self) -> None:
        marker = "shared-marker-phrase"
        ent = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        self._episode(f"Brief note mentioning {marker}.", ent)
        with stages.use_harness(("why_it_matters",)):
            claim_engine.write_batch(
                self.conn,
                "t4-writer",
                [
                    {
                        "subject_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "predicate": "why_it_matters",
                        "claim_kind": "attribute",
                        "object_kind": "text",
                        "value_text": marker,
                        "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                        "channel": "conversation",
                        "source_ref": "ref-ded",
                        "lineage_root": "l-ded",
                        "sensitivity": "ordinary",
                        "observed_at": _stamp(DAY0),
                    }
                ],
            )
            out = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                f"{PERSON} {marker}",
                platform="tui",
            )
        self.assertIn(marker, out["text"])
        self.assertEqual(out["text"].count("why_it_matters:"), 0)

    def test_entity_anchored_parent_respects_query(self) -> None:
        child = consolidate._upsert_entity(self.conn, None, "Child Son", "person", None)
        other = consolidate._upsert_entity(self.conn, None, "Other Kid", "person", None)
        self.conn.commit()
        with stages.use_harness(("parent_of",)):
            for obj, ref in ((child, "ref-1"), (other, "ref-2")):
                claim_engine.write_batch(
                    self.conn,
                    "t4-writer",
                    [
                        {
                            "subject_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                            "predicate": "parent_of",
                            "claim_kind": "relationship",
                            "object_kind": "entity",
                            "object_entity_id": obj,
                            "source_party_id": vocabulary.ANCHOR_PRINCIPAL_ID,
                            "channel": "conversation",
                            "source_ref": ref,
                            "lineage_root": ref,
                            "sensitivity": "ordinary",
                            "observed_at": _stamp(DAY0),
                        }
                    ],
                )
        with stages.use_harness(("parent_of",)):
            on = interface.read_context(
                self.conn,
                "hermes_turn",
                "conversation",
                "How is my son doing?",
                platform="tui",
            )
        self.assertIn("Related: Child Son", on["text"])
        self.assertNotIn("Other Kid", on["text"])
        off = interface.read_context(
            self.conn,
            "hermes_turn",
            "conversation",
            "How is my son doing?",
            platform="tui",
        )
        self.assertIn("Related: Child Son", off["text"])
        self.assertNotIn("Other Kid", off["text"])


class CensusReadPathTests(unittest.TestCase):
    _READ_MODULES = (
        _MEMORY / "world" / "interface.py",
        _MEMORY / "world" / "assembler.py",
        _MEMORY / "world" / "identifier_lookup.py",
        _MEMORY / "world" / "hermes_adapter.py",
    )
    _WRITE_PAT = re.compile(
        r"\.commit\s*\(|executemany\s*\(|execute\s*\(\s*[\"'](?:INSERT|UPDATE|DELETE|REPLACE)"
    )

    def test_read_paths_have_no_commits_or_mutating_sql(self) -> None:
        problems = []
        for path in self._READ_MODULES:
            text = path.read_text(encoding="utf-8")
            if self._WRITE_PAT.search(text):
                problems.append(str(path.name))
        self.assertEqual(problems, [], problems)

    def test_planted_assembler_claim_read_fails_census(self) -> None:
        import importlib.util

        census_path = _MEMORY / "tests" / "test_p11_t0_census.py"
        spec = importlib.util.spec_from_file_location("p11_census", census_path)
        census = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(census)
        planted = census.claim_reads() + [("world.assembler", "plant_read", "claims")]
        problems = census.claim_read_problems(planted)
        self.assertTrue(any("world.assembler.plant_read" in p for p in problems))

    def test_planted_assembler_state_read_fails_census(self) -> None:
        import importlib.util

        census_path = _MEMORY / "tests" / "test_p11_t0_census.py"
        spec = importlib.util.spec_from_file_location("p11_census", census_path)
        census = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(census)
        planted = census.claim_reads() + [
            ("world.assembler", "plant_state_read", "claims")
        ]
        problems = census.claim_read_problems(planted)
        self.assertTrue(any("world.assembler.plant_state_read" in p for p in problems))

    def test_planted_assembler_claim_engine_read_fails_census(self) -> None:
        import importlib.util

        census_path = _MEMORY / "tests" / "test_p11_t0_census.py"
        spec = importlib.util.spec_from_file_location("p11_census", census_path)
        census = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(census)
        planted = census.claim_engine_read_calls() + [
            ("world.assembler", "plant_engine_read", "load_claims_by_ids")
        ]
        problems = census.claim_engine_read_call_problems(planted)
        self.assertTrue(
            any(
                "world.assembler.plant_engine_read calls claim_engine.load_claims_by_ids" in p
                for p in problems
            ),
            problems,
        )

    def test_planted_interface_write_fails_census(self) -> None:
        import importlib.util

        census_path = _MEMORY / "tests" / "test_p11_t0_census.py"
        spec = importlib.util.spec_from_file_location("p11_census", census_path)
        census = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(census)
        writes, meta_writes, dynamic, _phone = census.parse_writes()
        planted = list(writes) + [("world.interface", "plant_write", "claims", "INSERT")]
        problems = census.census_problems(planted, meta_writes, dynamic)
        self.assertTrue(
            any("world.interface.plant_write" in p for p in problems),
            problems,
        )


class SnapshotCompareTests(unittest.TestCase):
    def test_snapshot_sections_match_base_fixture(self) -> None:
        from tests import p11_t3_context_snapshot_harness as harness

        fixture_path = _FIXTURES / "p11_t3_snapshot_base.json"
        base_doc = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(base_doc.get("base_commit"), harness._BASE_COMMIT)
        tip_sections = harness.capture_tip_sections()
        for scenario, tip in tip_sections.items():
            with self.subTest(scenario=scenario):
                harness.assert_tip_matches_base_rules(
                    base_doc["scenarios"][scenario],
                    tip,
                    scenario,
                )

    def _profile_with_switch(self, root: Path, *, apply_switch: bool) -> Path:
        home = root / ("switched" if apply_switch else "plain")
        plugins = home / "plugins"
        for name in ("zola_memory", "zola_tools", "zola_workspace"):
            shutil.copytree(
                _MEMORY.parent / name,
                plugins / name,
                ignore=shutil.ignore_patterns("tests", "slowtests", "__pycache__", "*.pyc"),
            )
        lines = [
            "memory:",
            "  provider: zola_memory",
            "plugins:",
            "  enabled:",
            "    - zola_tools",
            "    - zola_workspace",
            "    - zola_memory",
        ]
        if apply_switch:
            lines[0:0] = ["agent:", "  disabled_toolsets: [memory]"]
        (home / "config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return home

    def test_dev_tool_names_unchanged_base_vs_tip(self) -> None:
        from tests import p11_t3_context_snapshot_harness as harness

        with tempfile.TemporaryDirectory(prefix="p11-tool-names-") as tmp:
            root = Path(tmp)
            plain = self._profile_with_switch(root, apply_switch=False)
            switched = self._profile_with_switch(root, apply_switch=True)
            base_names, _base_described = harness.resolve_profile_tools(plain)
            tip_names, described = harness.resolve_profile_tools(switched)
        removed = set(base_names) - set(tip_names)
        added = set(tip_names) - set(base_names)
        self.assertEqual(removed, {"memory", "forget_memory"})
        self.assertEqual(added, {"zola_save", "zola_kept_today", "zola_undo", "zola_forget_scope"})
        approved = {
            "zola_save": "14d2a925e1fc4352b5a9e3bba4e5d394ab1de5f560a09029b455b38c0d5582f9",
            "zola_kept_today": "ef557cd6b300d8f3c953727d67597a4659ef286f12293c99beaf11bfc28466d9",
            "zola_undo": "ebf5d1fa3d4ddec0a6e64e620783a6f38ff78f33036addcd1d3584f713413e65",
            "zola_forget_scope": "49ec55f359655cea2e69026dc7bc048c79eb353435b1ea808be7e02c4b689b69",
        }
        for name, digest in approved.items():
            self.assertEqual(hashlib.sha256(described[name].encode()).hexdigest(), digest)
        shared = set(base_names) & set(tip_names)
        self.assertIn("workspace_status", shared)
        self.assertIn("calculate", shared)
        for name in shared:
            self.assertNotIn(name, harness._ZOLA_MEMORY_CMDS_TOOLS)
            self.assertEqual(len(hashlib.sha256(described.get(name, "").encode()).hexdigest()), 64)


class BelievedViewPinTests(_Case):
    def test_believed_views_match_base_fixture(self) -> None:
        from tests import p11_t3_believed_view_pin as pin

        fixture_path = _FIXTURES / "p11_t3_believed_view_base.json"
        base_doc = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(base_doc.get("base_commit"), pin._BASE_COMMIT)
        pin.seed_pin_store(self.conn)
        tip_views = pin.capture_pin_views(self.conn)
        pin.assert_views_match_base(base_doc["views"], tip_views)


class LargeStoreTimingTests(_Case):
    def test_read_context_p95_on_large_scratch_store(self) -> None:
        now = _stamp(DAY0)
        entities = []
        for index in range(200):
            entity_id = f"ent-large-{index}"
            entities.append(entity_id)
            self.conn.execute(
                "INSERT INTO entities (id, name, kind, created_at) VALUES (?, ?, 'person', ?)",
                (entity_id, f"Person {index}", now),
            )
        for index in range(200):
            eid = str(uuid.uuid4())
            ent = entities[index % len(entities)]
            self.conn.execute(
                "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    eid,
                    f"Episode {index} with Person {index % 20}",
                    "2026-06-01",
                    "[]",
                    "2026-06-01T12:00:00Z",
                ),
            )
            self.conn.execute(
                "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
                (eid, ent),
            )
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, "
            "batch_kind, claim_ids) VALUES ('b-large', 'test', ?, NULL, NULL, 'write', '[]')",
            (now,),
        )
        claim_rows = []
        for i in range(1000):
            ent = entities[i % len(entities)]
            claim_rows.append(
                (
                    f"c-large-{i}",
                    ent,
                    f"value-{i % 50}",
                    now,
                    "active" if i % 10 else "superseded",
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
            "'attribute', 'principal', 'conversation', 'ref-large', 'unknown', ?, "
            "NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', ?, 'ordinary', "
            "'test', 'b-large', 0, NULL)",
            claim_rows,
        )
        self.conn.commit()
        target = entities[0]
        self._episode(f"Person 0 check-in with {target}.", target)
        with stages.use_harness(()):
            for _ in range(5):
                interface.read_context(
                    self.conn,
                    "hermes_turn",
                    "conversation",
                    "Person 0",
                    platform="tui",
                )
            samples = []
            for _ in range(15):
                t0 = time.perf_counter()
                interface.read_context(
                    self.conn,
                    "hermes_turn",
                    "conversation",
                    "Person 0",
                    platform="tui",
                )
                samples.append(time.perf_counter() - t0)
        samples.sort()
        p95 = samples[max(0, int(len(samples) * 0.95) - 1)]
        print(
            f"TIMING read_context large store p50={samples[len(samples)//2]:.6f}s "
            f"p95={p95:.6f}s"
        )
        self.assertLessEqual(p95, 0.1)


if __name__ == "__main__":
    unittest.main()