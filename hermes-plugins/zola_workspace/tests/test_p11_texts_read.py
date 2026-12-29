"""Direct and group texts from one person, and local readable message times."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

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

SESSION = "sess-texts-read"
TURN = "turn-texts-read"
BRE_NUM = "+15550100011"
PACIFIC = ZoneInfo("America/Los_Angeles")
# 2026-12-29 04:00:00 PST
FOUR_AM_MS = int(datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
FORMATS = (
    "+15550100011",
    "15550100011",
    "5550100011",
    "+1 555-010-0011",
    "(555) 010-0011",
    "555-010-0011",
)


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


def _item(provider, received, body, sender, *, group=False, direction="in", count=1, kind="sms"):
    return {
        "provider_id": provider,
        "kind": kind,
        "direction": direction,
        "received_at_ms": received,
        "body": body,
        "is_group": 1 if group else 0,
        "participant_count": count,
        "mask_kind": None,
        "truncated": 0,
        "sender_raw": sender,
        "device_id": "dev-texts-read",
    }


class TextsReadFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11textsread_")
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
        contact_index.set_people_for_tests([_person("bre", "Bre", BRE_NUM)])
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
            task_id="task-texts-read",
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
            return {"ok": True, "status": "ok", "items": items, "device_id": "dev-texts-read"}

        patcher = mock.patch.object(phone_tools, "phone_call", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _decode(self, framed: str) -> dict:
        start = framed.index("{")
        return json.loads(framed[start : framed.rindex("}") + 1])

    def test_direct_and_group_rows_from_the_same_person_are_both_credited(self) -> None:
        self._turn()
        items = []
        stamp = 5000
        for index, sender in enumerate(FORMATS):
            items.append(_item("d%d" % index, stamp, "direct-%d" % index, sender, group=False, kind="sms"))
            stamp -= 1
            items.append(
                _item(
                    "g%d" % index,
                    stamp,
                    "group-%d" % index,
                    sender,
                    group=True,
                    count=3,
                    kind="mms",
                )
            )
            stamp -= 1
        self._phone(items)
        data = self._decode(phone_tools.phone_read_texts_handler({"person": "Bre", "count": 50}))
        bodies = [row["body"] for row in data["messages"]]
        self.assertEqual(len(bodies), len(FORMATS) * 2)
        for index in range(len(FORMATS)):
            self.assertIn("direct-%d" % index, bodies)
            self.assertIn("group-%d" % index, bodies)
        for row in data["messages"]:
            self.assertEqual(row.get("from"), "Bre")
            self.assertNotIn("sender_raw", row)

    def test_message_times_are_local_readable_times(self) -> None:
        self._turn()
        phone_tools.set_timezone_for_tests(PACIFIC)
        self.addCleanup(lambda: phone_tools.set_timezone_for_tests(None))
        self._phone([_item("am", FOUR_AM_MS, "direct-am", BRE_NUM)])
        data = self._decode(phone_tools.phone_read_texts_handler({"person": "Bre"}))
        row = data["messages"][0]
        when = str(row.get("when") or "")
        self.assertTrue(when, "message time must be a local readable string")
        self.assertNotEqual(when, str(FOUR_AM_MS))
        self.assertFalse(when.isdigit())
        self.assertIn("2026", when)
        self.assertTrue("4:00" in when or "04:00" in when)
        self.assertTrue("AM" in when or "am" in when)
        self.assertTrue("PST" in when or "PDT" in when or "UTC" in when)

    def test_whole_numbers_match_after_dropping_only_the_country_code(self) -> None:
        # Rule: compare normalised whole numbers. Digits only. Ignore only the US country
        # code (last 10 digits of a US number). Never a substring or a partial suffix.
        forms = ("+1 (555) 010-1091", "5550101091", "15550101091")
        canonical = {phone_ids.normalize(form)[1] for form in forms}
        self.assertEqual(canonical, {"+15550101091"})
        self.assertNotEqual(phone_ids.normalize("5550101091")[1], phone_ids.normalize("5550101092")[1])
        self.assertNotEqual(phone_ids.normalize("5550101091")[1], phone_ids.normalize("5559991091")[1])
        self.assertNotEqual(phone_ids.normalize("5550101091")[1], phone_ids.normalize("1091")[1])
        self.assertNotEqual(phone_ids.normalize("5550101091")[1], phone_ids.normalize("0101091")[1])
        self.assertEqual(phone_ids.normalize("32665")[0], phone_ids.KIND_SHORTCODE)
        self.assertNotEqual(phone_ids.normalize("32665")[1], phone_ids.normalize("5550101091")[1])
