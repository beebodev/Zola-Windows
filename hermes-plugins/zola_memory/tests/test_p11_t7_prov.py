"""P11-T7-PROV: every kept message line says who sent it."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import types
import unittest
import uuid
from datetime import datetime, timezone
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

import importlib.util

_wslog_spec = importlib.util.spec_from_file_location("zola_workspace_log", _WORKSPACE / "log.py")
_wslog = importlib.util.module_from_spec(_wslog_spec)
_wslog_spec.loader.exec_module(_wslog)
_prev_log = sys.modules.get("log")
sys.modules["log"] = _wslog

import contact_index
import origin
import phone_ids
import phone_tools
import taint
import turn_context

if _prev_log is not None:
    sys.modules["log"] = _prev_log
else:
    sys.modules.pop("log", None)

import identity
import log as memlog
import store
from world import assembler
from world import claim_engine
from world import claim_writer
from world import contracts
from world import fingerprints
from world import heard
from world import meaning
from world import memory_tools
from world import notebook
from world import outside
from world import save_gate
from world import stages

SESSION = "s-prov"
TURN = "t-prov"
BRE_NUM = "+15550100011"
TOBIN_NUM = "+15550100012"
UNKNOWN_NUM = "+15550100099"
_GUARD = "hermes_plugins.zola_workspace.guards"
_TAINT = "hermes_plugins.zola_workspace.taint"


def _now_ms() -> int:
    return int(time.time() * 1000)


def _person(handle, name, number):
    kind, canonical = phone_ids.normalize(number)
    digest = phone_ids.hash(canonical) if kind else ""
    return contact_index.Person(
        handle=handle,
        display_name=name,
        numbers=(canonical,),
        number_hashes=frozenset({digest}),
        emails=(),
        email_hashes=frozenset(),
    )


def _item(provider, received, body, sender, *, group=False, direction="in", count=1):
    return {
        "provider_id": provider,
        "kind": "sms",
        "direction": direction,
        "received_at_ms": received,
        "body": body,
        "is_group": 1 if group else 0,
        "participant_count": count,
        "mask_kind": None,
        "truncated": 0,
        "sender_raw": sender,
        "device_id": "dev-prov",
    }


class ProvCase(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7prov_", ignore_cleanup_errors=True)
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        (self.home / "memories").mkdir()
        memlog.reset_log_handler_for_tests()
        notebook.set_home_for_tests(self.home)
        self.conn = store.open_store(self.home)
        claim_writer.set_connection_for_tests(self.conn)
        fingerprints.set_capture_connection_for_tests(self.conn)
        fingerprints.set_capture_home(self.home)
        taint.set_store_path_for_tests(self.home / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _session: SESSION)
        self._saved = {}
        for name in list(sys.modules):
            if name == "guards" or name.endswith(".guards"):
                self._saved[name] = sys.modules.pop(name)
        fake = types.ModuleType(_GUARD)
        fake.evaluate_memory_taint = lambda *args, **kwargs: None
        sys.modules[_GUARD] = fake
        self._previous_taint = sys.modules.get(_TAINT)
        sys.modules[_TAINT] = taint
        turn_context.clear_all_for_tests()
        origin.clear_for_tests()
        contact_index.set_people_for_tests(
            [
                _person("bre", "Bre", BRE_NUM),
                _person("tobin", "Tobin", TOBIN_NUM),
            ]
        )
        heard.clear_for_tests()
        meaning.set_checker_for_tests(lambda *_args: "unsure")
        outside.clear_turn_text_for_tests()
        self.bre_id = self._link("Bre", BRE_NUM)
        self.tobin_id = self._link("Tobin", TOBIN_NUM)
        self.conn.commit()

    def tearDown(self) -> None:
        claim_writer.set_connection_for_tests(None)
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_home(None)
        outside.clear_turn_text_for_tests()
        heard.clear_for_tests()
        meaning.set_checker_for_tests(None)
        notebook.set_home_for_tests(None)
        contact_index.set_people_for_tests(None)
        turn_context.clear_all_for_tests()
        origin.clear_for_tests()
        taint.reset_store_path_for_tests()
        taint.set_lineage_root_fn_for_tests(None)
        sys.modules.pop(_GUARD, None)
        sys.modules.update(self._saved)
        if self._previous_taint is None:
            sys.modules.pop(_TAINT, None)
        else:
            sys.modules[_TAINT] = self._previous_taint
        memlog.reset_log_handler_for_tests()
        try:
            self.conn.close()
        except Exception:
            pass
        if self._old is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set("")
        self._dir.cleanup()

    def _link(self, name: str, number: str) -> str:
        entity_id = identity.propose_entity(self.conn, name, "person")
        identity._hold(self.conn, entity_id)
        kind, canonical = phone_ids.normalize(number)
        digest = phone_ids.hash(canonical) if kind else ""
        identity.add_identifier(self.conn, entity_id, "phone", digest, identity.SOURCE_CAME_FROM)
        return entity_id

    def _turn(self, message: str) -> None:
        turn_context.record_pre_llm_call(
            turn_id=TURN,
            session_id=SESSION,
            task_id="task-prov",
            platform="tui",
            parent_session_id="",
            user_message=message,
        )
        origin.grant_turn_for_tests(TURN, message)
        from tools.approval_context import _approval_turn_id

        _approval_turn_id.set(TURN)
        patcher = mock.patch.object(turn_context, "current_turn_id_from_context", return_value=TURN)
        patcher.start()
        self.addCleanup(patcher.stop)
        heard.clear_for_tests()
        heard.note(SESSION, message)
        outside.note_turn(SESSION, TURN)

    def _phone(self, items):
        def fake(request, **fields):
            return {"ok": True, "status": "ok", "items": items, "device_id": "dev-prov"}

        patcher = mock.patch.object(phone_tools, "phone_call", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _read(self, person: str, items) -> dict:
        self._phone(items)
        outside.before_tool(
            tool_name="phone_read_texts",
            session_id=SESSION,
            tool_call_id="call-prov",
            args={"person": person},
        )
        raw = phone_tools.phone_read_texts_handler({"person": person})
        outside.after_tool(
            tool_name="phone_read_texts",
            session_id=SESSION,
            tool_call_id="call-prov",
            args={"person": person},
            result=raw,
        )
        start = raw.index("{")
        return json.loads(raw[start : raw.rindex("}") + 1])

    def _save(self, payload: dict, message: str) -> dict:
        turn_context.record_pre_llm_call(
            turn_id=TURN,
            session_id=SESSION,
            task_id="task-prov",
            platform="tui",
            parent_session_id="",
            user_message=message,
        )
        heard.note(SESSION, message)
        body = dict(payload)
        if "said" not in body and body.get("text"):
            body["said"] = body.pop("text")
        return json.loads(memory_tools.handle("zola_save", body))

    def _note(self, text: str):
        return self.conn.execute(
            "SELECT text, source_channel, source_label, source_party_id, in_file "
            "FROM notebook_entries WHERE record_state = 'active' AND text = ?",
            (text,),
        ).fetchone()

    def _log(self) -> str:
        path = self.home / "logs" / "zola_memory.log"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def _entity_names(self):
        return [str(row[0]) for row in self.conn.execute("SELECT name FROM entities")]


class KeepSenderTests(ProvCase):
    def test_one_to_one_line_is_kept_with_that_contact_as_sender(self) -> None:
        body = "I'll bring the cooler."
        self._turn("Keep what Bre texted.")
        self._read("Bre", [_item("a", _now_ms(), body, BRE_NUM)])
        kept = self._save({"said": body}, "Keep what Bre texted.")
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_channel"] or ""), "text")
        self.assertEqual(str(row["source_label"] or ""), "Bre")
        self.assertEqual(str(row["source_party_id"] or ""), self.bre_id)

    def test_unknown_number_is_kept_as_a_note_credited_to_that_number(self) -> None:
        body = "The lot is open until six."
        self._turn("Keep what that number texted.")
        self._read(UNKNOWN_NUM, [_item("u", _now_ms(), body, UNKNOWN_NUM)])
        kept = self._save({"said": body}, "Keep what that number texted.")
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_label"] or ""), UNKNOWN_NUM)
        self.assertFalse(str(row["source_party_id"] or ""))
        self.assertNotIn(UNKNOWN_NUM, self._entity_names())
        claims = self.conn.execute("SELECT id FROM claims WHERE record_state = 'active'").fetchall()
        self.assertEqual(claims, [])

    def test_unknown_number_does_not_become_a_fact(self) -> None:
        body = "The Outback won't start."
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._turn("Keep what that number texted.")
        self._read(UNKNOWN_NUM, [_item("u", _now_ms(), body, UNKNOWN_NUM)])
        with stages.use_harness(("running_state",)):
            kept = self._save(
                {"said": body, "predicate": "running_state", "what": "Outback"},
                "Keep what that number texted.",
            )
        self.assertEqual(kept.get("state"), "complete", kept)
        self.assertEqual(kept.get("stored_as"), "note", kept)
        row = self._note(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_label"] or ""), UNKNOWN_NUM)
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM claims WHERE record_state = 'active'").fetchone()[0],
            0,
        )
        self.assertNotIn(UNKNOWN_NUM, self._entity_names())

    def test_group_lines_keep_each_sender(self) -> None:
        bre_line = "I'm driving."
        tobin_line = "I'll bring the cooler."
        self._turn("Keep what the group said.")
        self._read(
            "Bre",
            [
                _item("g1", _now_ms(), bre_line, BRE_NUM, group=True, count=3),
                _item("g2", _now_ms() - 1000, tobin_line, TOBIN_NUM, group=True, count=3),
            ],
        )
        first = self._save({"said": bre_line}, "Keep what the group said.")
        second = self._save({"said": tobin_line}, "And keep the cooler line.")
        self.assertEqual(first.get("state"), "complete", first)
        self.assertEqual(second.get("state"), "complete", second)
        bre = self._note(bre_line)
        tobin = self._note(tobin_line)
        self.assertEqual(str(bre["source_label"] or ""), "Bre")
        self.assertEqual(str(bre["source_party_id"] or ""), self.bre_id)
        self.assertEqual(str(tobin["source_label"] or ""), "Tobin")
        self.assertEqual(str(tobin["source_party_id"] or ""), self.tobin_id)

    def test_group_message_with_no_sender_is_not_kept(self) -> None:
        body = "Someone in the group said the lot is closed."
        self._turn("Keep what the group said.")
        self._read(
            "Bre",
            [_item("g0", _now_ms(), body, "", group=True, count=3)],
        )
        kept = self._save({"said": body}, "Keep what the group said.")
        self.assertNotEqual(kept.get("state"), "complete", kept)
        self.assertIsNone(self._note(body))
        log = self._log()
        self.assertTrue(log)
        self.assertNotIn(body, log)
        self.assertNotIn("lot is closed", log)

    def test_model_sender_loses_to_the_capture(self) -> None:
        body = "I'll bring the cooler."
        self._turn("Keep what Tobin texted.")
        self._read("Tobin", [_item("t", _now_ms(), body, TOBIN_NUM)])
        kept = self._save(
            {"said": body, "source_label": "Bre"},
            "Keep what Tobin texted.",
        )
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(body)
        self.assertEqual(str(row["source_label"] or ""), "Tobin")
        self.assertEqual(str(row["source_party_id"] or ""), self.tobin_id)
        self.assertNotEqual(str(row["source_label"] or ""), "Bre")

    def test_email_line_keeps_the_sender_as_shown(self) -> None:
        body = "The buyer is nervous about the roof."
        self._turn("Keep the line about the roof.")
        outside.before_tool(
            tool_name="gmail_read",
            session_id=SESSION,
            tool_call_id="mail-prov",
            args={},
        )
        outside.after_tool(
            tool_name="gmail_read",
            session_id=SESSION,
            tool_call_id="mail-prov",
            result={
                "ok": True,
                "text": body,
                "from_name": "Nia Cole",
                "from_address": "nia@example.com",
            },
        )
        kept = self._save({"said": body}, "Keep the line about the roof.")
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_channel"] or ""), "email")
        label = str(row["source_label"] or "")
        if label.startswith("shown:"):
            label = label[len("shown:") :]
        self.assertEqual(label, "Nia Cole")
        self.assertNotIn("Nia Cole", self._entity_names())

    def test_his_own_line_in_the_same_turn_is_still_his(self) -> None:
        shown = "I'll bring the cooler."
        his = "The porch swing is already fixed."
        self._turn(his)
        self._read("Bre", [_item("a", _now_ms(), shown, BRE_NUM)])
        kept = self._save({"said": his}, his)
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(his)
        self.assertIsNotNone(row)
        self.assertEqual(int(row["in_file"] or 0), 1)
        self.assertNotEqual(str(row["source_label"] or ""), "Bre")
        self.assertNotEqual(str(row["source_party_id"] or ""), self.bre_id)

    def test_his_sent_text_is_his_on_channel_text(self) -> None:
        body = "I'll be there at six."
        self._turn("Keep the line I sent Bre.")
        self._read(
            "Bre",
            [_item("out1", _now_ms(), body, BRE_NUM, direction="out")],
        )
        kept = self._save({"said": body}, "Keep the line I sent Bre.")
        self.assertEqual(kept.get("state"), "complete", kept)
        row = self._note(body)
        self.assertIsNotNone(row)
        self.assertEqual(str(row["source_channel"] or ""), "text")
        self.assertEqual(int(row["in_file"] or 0), 1)
        self.assertNotEqual(str(row["source_party_id"] or ""), self.bre_id)
        self.assertNotEqual(str(row["source_label"] or ""), "Bre")


class ClaimSenderTests(ProvCase):
    def test_group_claim_party_is_the_real_sender(self) -> None:
        body = "The Outback won't start."
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._turn("What did Bre's group say?")
        self._read(
            "Bre",
            [
                _item("g1", _now_ms(), "I'm driving.", BRE_NUM, group=True, count=3),
                _item("g2", _now_ms() - 500, body, TOBIN_NUM, group=True, count=3),
            ],
        )
        with stages.use_harness(("running_state",)):
            kept = self._save(
                {"said": body, "predicate": "running_state", "what": "Outback"},
                "Keep Tobin's line about the Outback.",
            )
        self.assertEqual(kept.get("stored_as"), "claim", kept)
        rows = self.conn.execute(
            "SELECT source_party_id, channel FROM claims WHERE record_state = 'active'"
        ).fetchall()
        self.assertTrue(rows, kept)
        for row in rows:
            self.assertEqual(str(row["source_party_id"]), self.tobin_id)
            self.assertNotEqual(str(row["source_party_id"]), self.bre_id)
            self.assertEqual(str(row["channel"]), "text")


class SameEntityTests(ProvCase):
    def test_they_drive_the_van_is_refused(self) -> None:
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._turn("They drive the van.")
        with stages.use_harness(("uses",)):
            saved = self._save(
                {"said": "They drive the van.", "who": "They", "what": "the van", "predicate": "uses"},
                "They drive the van.",
            )
        self.assertNotEqual(saved.get("stored_as"), "claim", saved)
        same = self.conn.execute(
            "SELECT c.id FROM claims c "
            "JOIN entities sub ON sub.id = c.subject_id "
            "LEFT JOIN entities obj ON obj.id = c.object_entity_id "
            "WHERE c.record_state = 'active' AND c.predicate = 'uses' "
            "AND (c.subject_id = c.object_entity_id OR (sub.name = 'the van' AND obj.name = 'the van'))"
        ).fetchall()
        self.assertEqual(same, [])

    def test_tobin_drives_the_van_still_works(self) -> None:
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._turn("Tobin drives the van.")
        with stages.use_harness(("uses",)):
            saved = self._save(
                {"said": "Tobin drives the van.", "who": "Tobin", "what": "the van", "predicate": "uses"},
                "Tobin drives the van.",
            )
        self.assertEqual(saved.get("stored_as"), "claim", saved)

    def test_claim_spec_refuses_the_same_entity_on_every_predicate_it_writes(self) -> None:
        ctx = {"session_id": SESSION, "turn_id": TURN}
        for predicate, who, what in (
            ("parent_of", "Tobin", "Tobin"),
            ("partner_of", "Tobin", "Tobin"),
            ("owns", "the van", "the van"),
            ("uses", "the van", "the van"),
        ):
            spec = save_gate._claim_spec(
                self.conn,
                {"predicate": predicate, "who": who, "what": what, "said": "%s %s" % (who, what)},
                ctx,
            )
            self.assertFalse(isinstance(spec, dict), (predicate, spec))

    def test_engine_refuses_the_same_entity_on_every_predicate(self) -> None:
        person = self.tobin_id
        other = self.bre_id
        vehicle = identity.propose_entity(self.conn, "the van", "vehicle")
        place = identity.propose_entity(self.conn, "the loft", "place")
        event = identity.propose_entity(self.conn, "the fair", "event")
        org = identity.propose_entity(self.conn, "the co-op", "organisation")
        device = identity.propose_entity(self.conn, "the radio", "device")
        pet = identity.propose_entity(self.conn, "the hound", "pet")
        project = identity.propose_entity(self.conn, "the shed", "project")
        topic = identity.propose_entity(self.conn, "the trip", "topic")
        self.conn.commit()
        kinds = {
            "person": person,
            "principal": "principal",
            "vehicle": vehicle,
            "place": place,
            "event": event,
            "organisation": org,
            "device": device,
            "pet": pet,
            "project": project,
            "topic": topic,
            "object": identity.propose_entity(self.conn, "the crate", "object"),
        }
        self.conn.commit()
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for predicate in contracts.predicates():
            rule = contracts.contract(predicate)
            subject_id = None
            object_id = None
            for kind in rule["subject_kinds"]:
                if kind in rule["object_kinds"] and kind in kinds:
                    subject_id = kinds[kind]
                    object_id = kinds[kind]
                    break
            spec = {
                "subject_id": subject_id or person,
                "predicate": predicate,
                "claim_kind": "relationship" if rule["value_type"] in {"entity", "place"} else "attribute",
                "source_party_id": other,
                "channel": "conversation",
                "source_ref": "ref-%s" % predicate,
                "lineage_root": "unknown",
                "sensitivity": rule["sensitivity"] or "ordinary",
                "observed_at": stamp,
                "object_kind": rule["value_type"],
            }
            if rule["value_type"] in {"entity", "place"}:
                spec["object_entity_id"] = object_id or subject_id or person
                spec["subject_id"] = subject_id or person
            elif rule["value_type"] == "date":
                spec["value_date"] = stamp
                spec["claim_kind"] = "event"
            else:
                spec["value_text"] = "kept"
            with stages.use_harness((predicate,)):
                result = claim_engine.write_batch(self.conn, "test-writer", [spec])
            if rule["value_type"] in {"entity", "place"}:
                self.assertFalse(result["ok"], (predicate, result))
                if subject_id and object_id and spec["subject_id"] == spec.get("object_entity_id"):
                    self.assertEqual(result["reason"], "same_entity", (predicate, result))


class ForgetSenderTests(ProvCase):
    def test_forget_by_sender_reaches_notes_and_claims_without_the_name_in_the_text(self) -> None:
        body = "I'll bring the cooler."
        meaning.set_checker_for_tests(lambda *_args: "yes")
        self._turn("Keep what Tobin texted.")
        self._read("Tobin", [_item("t", _now_ms(), body, TOBIN_NUM)])
        kept = self._save({"said": body}, "Keep what Tobin texted.")
        self.assertEqual(kept.get("state"), "complete", kept)
        vehicle = identity.propose_entity(self.conn, "Outback", "vehicle")
        self.conn.commit()
        claim_id = str(uuid.uuid4())
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
            "VALUES ('b-prov', 'test', ?, NULL, NULL, 'write', ?)",
            (stamp, json.dumps([claim_id])),
        )
        self.conn.execute(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "?, 'entity', ?, 'running_state', 'text', NULL, NULL, 'down', NULL, NULL, "
            "'condition', ?, 'text', 'tobin-item', 'tobin-item', ?, NULL, NULL, NULL, "
            "'unknown', 'unknown', 'unknown', 'active', 'ordinary', 'test', 'b-prov', 0, NULL)",
            (claim_id, vehicle, self.tobin_id, stamp),
        )
        self.conn.commit()
        before = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="cooler",
            budget_chars=4000,
        )
        self.assertIn(body, before.text)
        forgotten = json.loads(
            memory_tools.handle(
                "zola_forget_scope",
                {"scope": "person_or_thing", "about": "Tobin"},
            )
        )
        self.assertIn(forgotten.get("state"), {"complete", "ask"}, forgotten)
        if forgotten.get("state") == "ask":
            self._turn("Yes")
            forgotten = json.loads(
                memory_tools.handle(
                    "zola_forget_scope",
                    {"scope": "person_or_thing", "about": "Tobin", "confirm": True},
                )
            )
        after_note = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="cooler",
            budget_chars=4000,
        )
        self.assertNotIn(body, after_note.text)
        after_claim = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="Outback",
            budget_chars=4000,
        )
        self.assertNotIn("down", after_claim.text.casefold())
        note = self.conn.execute(
            "SELECT source_party_id, source_label FROM notebook_entries WHERE text = ?",
            (body,),
        ).fetchone()
        self.assertIsNotNone(note)
        self.assertEqual(str(note["source_party_id"] or ""), self.tobin_id)
        self.assertEqual(str(note["source_label"] or ""), "Tobin")

    def test_forget_by_sender_label_reaches_a_note_with_no_party(self) -> None:
        body = "The lot is open until six."
        self._turn("Keep what that number texted.")
        self._read(UNKNOWN_NUM, [_item("u", _now_ms(), body, UNKNOWN_NUM)])
        kept = self._save({"said": body}, "Keep what that number texted.")
        self.assertEqual(kept.get("state"), "complete", kept)
        forgotten = json.loads(
            memory_tools.handle(
                "zola_forget_scope",
                {"scope": "person_or_thing", "about": UNKNOWN_NUM},
            )
        )
        self.assertIn(forgotten.get("state"), {"complete", "ask"}, forgotten)
        after = assembler.assemble(
            self.conn,
            caller="hermes_turn",
            purpose="conversation",
            query="lot",
            budget_chars=4000,
        )
        self.assertNotIn(body, after.text)


if __name__ == "__main__":
    unittest.main()
