"""P11-T7-PROV: phone_read_texts returns each message's sender."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

import contact_index
import origin
import phone_ids
import phone_tools
import proactive_store
import surface
import taint
import turn_context
import log as wslog

SESSION = "sess-prov"
TURN = "turn-prov"
BRE_NUM = "+15550100011"
TOBIN_NUM = "+15550100012"
UNKNOWN_NUM = "+15550100099"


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


class TextsSenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7provws_")
        self.home = Path(self._dir.name) / "home"
        self.home.mkdir()
        self._old_home = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        wslog.reset_log_handler_for_tests()
        proactive_store.set_ticket_override_for_tests(True)
        proactive_store.set_db_path_for_tests(self.home / "proactive" / "proactive.db")
        taint.set_store_path_for_tests(self.home / "taint.sqlite")
        taint.set_lineage_root_fn_for_tests(lambda _session: None)
        surface.reset_for_tests()
        surface.set_enabled_for_tests(True)
        turn_context.clear_all_for_tests()
        origin.clear_for_tests()
        phone_tools.set_clock_for_tests(None)
        contact_index.set_people_for_tests(
            [
                _person("bre", "Bre", BRE_NUM),
                _person("tobin", "Tobin", TOBIN_NUM),
            ]
        )
        self.calls = []

    def tearDown(self) -> None:
        contact_index.set_people_for_tests(None)
        turn_context.clear_all_for_tests()
        origin.clear_for_tests()
        taint.reset_store_path_for_tests()
        taint.set_lineage_root_fn_for_tests(None)
        proactive_store.set_db_path_for_tests(None)
        proactive_store.set_ticket_override_for_tests(None)
        surface.reset_for_tests()
        wslog.reset_log_handler_for_tests()
        if self._old_home is None:
            os.environ.pop("HERMES_HOME", None)
        else:
            os.environ["HERMES_HOME"] = self._old_home
        self._dir.cleanup()

    def _turn(self, message="Read me the texts."):
        turn_context.record_pre_llm_call(
            turn_id=TURN,
            session_id=SESSION,
            task_id="task-prov",
            platform="tui",
            parent_session_id="",
            user_message=message,
        )
        origin.grant_turn_for_tests(TURN, message)
        patcher = mock.patch.object(turn_context, "current_turn_id_from_context", return_value=TURN)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _phone(self, items):
        def fake(request, **fields):
            self.calls.append((request, fields))
            return {"ok": True, "status": "ok", "items": items, "device_id": "dev-prov"}

        patcher = mock.patch.object(phone_tools, "phone_call", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _decode(self, framed: str) -> dict:
        start = framed.index("{")
        return json.loads(framed[start : framed.rindex("}") + 1])

    def test_one_to_one_result_names_the_contact_sender(self) -> None:
        self._turn()
        self._phone([_item("a", 3000, "I'll bring the cooler.", BRE_NUM)])
        data = self._decode(phone_tools.phone_read_texts_handler({"person": "Bre"}))
        self.assertEqual(data["messages"][0]["from"], "Bre")
        self.assertNotIn("sender_hash", data["messages"][0])
        self.assertNotIn(phone_ids.hash(BRE_NUM), json.dumps(data))

    def test_unknown_number_result_keeps_the_number_as_sender(self) -> None:
        self._turn()
        self._phone([_item("u", 3000, "The lot is open until six.", UNKNOWN_NUM)])
        data = self._decode(phone_tools.phone_read_texts_handler({"person": UNKNOWN_NUM}))
        self.assertEqual(data["messages"][0]["from"], UNKNOWN_NUM)

    def test_group_result_includes_each_message_sender(self) -> None:
        self._turn()
        self._phone(
            [
                _item("g1", 3000, "I'm driving.", BRE_NUM, group=True, count=3),
                _item("g2", 2000, "I'll bring the cooler.", TOBIN_NUM, group=True, count=3),
            ]
        )
        data = self._decode(phone_tools.phone_read_texts_handler({"person": "Bre"}))
        by_body = {row["body"]: row.get("from") for row in data["messages"]}
        self.assertEqual(by_body["I'm driving."], "Bre")
        self.assertEqual(by_body["I'll bring the cooler."], "Tobin")
        for row in data["messages"]:
            self.assertNotIn("sender_hash", row)
            self.assertNotIn("sender_raw", row)

    def test_group_row_hash_is_that_row_sender(self) -> None:
        self._turn()
        self._phone(
            [
                _item("g1", 3000, "I'm driving.", BRE_NUM, group=True, count=3),
                _item("g2", 2000, "I'll bring the cooler.", TOBIN_NUM, group=True, count=3),
            ]
        )
        data = self._decode(phone_tools.phone_read_texts_handler({"person": "Bre"}))
        hashes = {}
        for row in data["messages"]:
            hashes[row["body"]] = phone_tools.sender_hash_for(row["id"])
        self.assertEqual(hashes["I'm driving."], phone_ids.hash(BRE_NUM))
        self.assertEqual(hashes["I'll bring the cooler."], phone_ids.hash(TOBIN_NUM))
        self.assertNotEqual(hashes["I'm driving."], hashes["I'll bring the cooler."])
