"""P11-T7 phase 3A: the live-order gaps, failing until the matching fix.

Recall goes through one owner with a real client ticket, in either order.
The next turn does not receive the previous recall. A loaded workspace
taint module is not a bare import.
A gmail capture is an email, with a sender and a date.
"""

from __future__ import annotations

import os
import sys
import tempfile
import types
import unittest
import uuid
from pathlib import Path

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
import log as memlog
import origin
import registry
import store
import turn_context
from provider import ZolaMemoryProvider
from world import claim_writer, fingerprints, hermes_adapter as adapter_mod

QUERY = "What is Person Hook doing?"
SUMMARY = "Person Hook toured Harbor 2."
PERSON = "Person Hook"
_SOURCE = "_hermes_user_memory.zola_memory__source_0123456789abcdef"


def _install_source_package() -> None:
    package = types.ModuleType(_SOURCE)
    package._BOOT_SPENT = False
    package.__path__ = []
    world = types.ModuleType(_SOURCE + ".world")
    world.__path__ = []
    adapter = types.ModuleType(_SOURCE + ".world.hermes_adapter")
    adapter.pre_llm_call_hook = adapter_mod.pre_llm_call_hook
    reg = types.ModuleType(_SOURCE + ".registry")
    reg.get = registry.get
    sys.modules[_SOURCE] = package
    sys.modules[_SOURCE + ".world"] = world
    sys.modules[_SOURCE + ".world.hermes_adapter"] = adapter
    sys.modules[_SOURCE + ".registry"] = reg


def _remove_source_package() -> None:
    for name in (
        _SOURCE,
        _SOURCE + ".world",
        _SOURCE + ".world.hermes_adapter",
        _SOURCE + ".registry",
    ):
        sys.modules.pop(name, None)


class RecallGapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7gap_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        memlog.reset_log_handler_for_tests()
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        self.conn = store.open_store(self.home)
        entity = consolidate._upsert_entity(self.conn, None, PERSON, "person", None)
        episode_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO episodes (id, summary, event_time, open_items_json, source_user_time) "
            "VALUES (?, ?, ?, ?, ?)",
            (episode_id, SUMMARY, "2026-06-01", "[]", "2026-06-01T12:00:00Z"),
        )
        self.conn.execute(
            "INSERT OR IGNORE INTO episode_entities (episode_id, entity_id) VALUES (?, ?)",
            (episode_id, entity),
        )
        self.conn.commit()
        self.session = {"session_key": "s-gap"}
        marker = origin.MARKER
        submit = lambda *args, **kwargs: None  # noqa: E731
        setattr(submit, marker, True)
        import contextvars

        record_var: contextvars.ContextVar = contextvars.ContextVar("runtime_session")
        record_var.set(self.session)
        sys.modules["tui_gateway.server"] = types.SimpleNamespace(
            _methods={"prompt.submit": submit},
            _sessions={"s-gap": self.session},
            _current_runtime_session_record=record_var,
        )
        origin.mint(self.session, QUERY)
        provider = ZolaMemoryProvider()
        provider._conn = self.conn
        provider._platform = "tui"
        provider._parent_session_id = ""
        registry.put("s-gap", provider)
        self._other_sources = {}
        for name in list(sys.modules):
            if (
                name.startswith("_hermes_user_memory.zola_memory__source_")
                and "." not in name[len("_hermes_user_memory."):]
                and name != _SOURCE
            ):
                self._other_sources[name] = sys.modules.pop(name)
        _install_source_package()
        self.kwargs = {
            "session_id": "s-gap",
            "turn_id": "turn-gap",
            "task_id": "task-gap",
            "platform": "tui",
            "parent_session_id": "",
            "user_message": QUERY,
        }

    def tearDown(self) -> None:
        _remove_source_package()
        sys.modules.update(getattr(self, "_other_sources", {}))
        sys.modules.pop("tui_gateway.server", None)
        origin.clear_for_tests()
        turn_context.clear_all_for_tests()
        registry.clear_for_tests()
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

    def test_owner_sends_the_episode_and_the_reversed_call_does_not(self) -> None:
        import command_forward

        command_forward.clear_recall_for_tests()
        early = command_forward.forward_adapter(**self.kwargs)
        early_text = ""
        if isinstance(early, dict):
            early_text = str(early.get("context") or "")
        elif isinstance(early, str):
            early_text = early
        self.assertIn(SUMMARY, early_text)
        origin.mint(self.session, "unrelated weather")
        command_forward.clear_recall_for_tests()
        later = command_forward.forward_adapter(
            **dict(self.kwargs, turn_id="turn-later", user_message="unrelated weather")
        )
        later_text = ""
        if isinstance(later, dict):
            later_text = str(later.get("context") or "")
        elif isinstance(later, str):
            later_text = later
        self.assertNotIn(SUMMARY, later_text)
        origin.mint(self.session, QUERY)
        command_forward.clear_recall_for_tests()
        block = turn_context.pre_llm_call_hook(**dict(self.kwargs, turn_id="turn-ws"))
        if isinstance(block, dict):
            text = str(block.get("context") or "")
        else:
            text = str(block or "")
        self.assertIn(SUMMARY, text)
        import time

        samples = []
        for _ in range(20):
            started = time.perf_counter()
            adapter_mod.pre_llm_call_hook(**self.kwargs)
            samples.append(time.perf_counter() - started)
        samples.sort()
        p95 = samples[int(len(samples) * 0.95) - 1]
        print(f"adapter_p95_s={p95:.6f}")


class SafetyGapTests(unittest.TestCase):
    def test_missing_ranker_refuses_a_plain_sentence(self) -> None:
        previous = os.environ.get("ZOLA_MEMORY_TEST_RANK")
        os.environ["ZOLA_MEMORY_TEST_RANK"] = "refuse"
        saved = {}
        for name in list(sys.modules):
            if name == "ranker" or name.endswith(".ranker"):
                saved[name] = sys.modules.pop(name)
        try:
            self.assertTrue(claim_writer._sensitive("a plain sentence about the truck"))
        finally:
            sys.modules.update(saved)
            if previous is None:
                os.environ.pop("ZOLA_MEMORY_TEST_RANK", None)
            else:
                os.environ["ZOLA_MEMORY_TEST_RANK"] = previous


class CaptureGapTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7cap_")
        self.home = Path(self._dir.name)
        self._old = os.environ.get("HERMES_HOME")
        os.environ["HERMES_HOME"] = str(self.home)
        self.conn = store.open_store(self.home)
        fingerprints.set_capture_connection_for_tests(self.conn)

    def tearDown(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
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

    def test_gmail_capture_is_an_email_with_sender_and_date(self) -> None:
        import address_hash

        fingerprints.capture_payload(
            "s-mail",
            "gmail_read",
            {
                "id": "mail-1",
                "text": "The alternator is bad.",
                "from_name": "Kessa",
                "from_address": "Kessa@Example.com",
                "date": "Mon, 1 Jun 2026 00:00:00 +0000",
            },
        )
        row = self.conn.execute(
            "SELECT channel, sender_hash, message_date FROM fingerprint_seen"
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["channel"], "email")
        self.assertEqual(row["sender_hash"], address_hash.address_hash("Kessa@Example.com"))
        self.assertNotEqual(row["sender_hash"], address_hash.address_hash("Kessa"))
        self.assertEqual(row["message_date"], "Mon, 1 Jun 2026 00:00:00 +0000")

    def test_text_capture_uses_the_number_hash_and_when_ms(self) -> None:
        import address_hash
        import phone_ids

        number = "+15551239999"
        fingerprints.capture_payload(
            "s-text",
            "phone_read_texts",
            {
                "id": "text-1",
                "body": "The alternator is bad.",
                "from": "Kessa",
                "when_ms": 1780272000000,
                "sender_hash": phone_ids.hash(number),
            },
        )
        row = self.conn.execute(
            "SELECT channel, sender_hash, message_date FROM fingerprint_seen"
        ).fetchone()
        self.assertEqual(row["channel"], "text")
        self.assertEqual(row["sender_hash"], phone_ids.hash(number))
        self.assertNotEqual(row["sender_hash"], address_hash.address_hash("Kessa"))
        self.assertEqual(row["message_date"], "1780272000000")


if __name__ == "__main__":
    unittest.main()
