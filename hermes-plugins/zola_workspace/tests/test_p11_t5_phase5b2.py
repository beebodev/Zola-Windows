"""P11-T5 Phase 5b2. A suppressed Gmail insert is terminal. Serve module name."""

from __future__ import annotations

import importlib
import json
import logging
import sys
import tempfile
import types
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

PLUGIN = Path(__file__).resolve().parents[1]
PKG = "hermes_plugins.zola_workspace"
T0 = datetime(2026, 6, 1, tzinfo=timezone.utc)
MESSAGE_ID = "m-tomb"
NEWER_ID = "m-newer"
HELD_ID = "m-held"


def _package():
    parent = "hermes_plugins"
    if parent not in sys.modules:
        ns = types.ModuleType(parent)
        ns.__path__ = []
        ns.__package__ = parent
        sys.modules[parent] = ns
    if PKG not in sys.modules:
        pkg = types.ModuleType(PKG)
        pkg.__path__ = [str(PLUGIN)]
        pkg.__package__ = PKG
        sys.modules[PKG] = pkg
    return importlib.import_module(PKG + ".watcher")


watcher = _package()
proactive_store = importlib.import_module(PKG + ".proactive_store")
google_http = importlib.import_module(PKG + ".google_http")
auth = importlib.import_module(PKG + ".auth")


def _message(message_id: str) -> dict:
    raw = __import__("base64").urlsafe_b64encode(b"hello").decode().rstrip("=")
    return {
        "id": message_id,
        "threadId": "thread-1",
        "labelIds": ["INBOX"],
        "snippet": "synthetic snippet",
        "payload": {
            "mimeType": "text/plain",
            "headers": [
                {"name": "From", "value": "Synthetic <synthetic@example.com>"},
                {"name": "Subject", "value": "SYNTHETIC_SUBJECT"},
            ],
            "body": {"data": raw},
        },
        "internalDate": "1780272000000",
    }


class _Fake:
    def __init__(self) -> None:
        self.history_added = []
        self.history_id = "h-2"
        self.messages = {}
        self.get_calls = []
        self.fail = set()

    def __call__(self, method, url, **kwargs):
        path = urlparse(url).path
        if path.endswith("/profile"):
            return google_http.GoogleHttpResponse(
                200, json.dumps({"historyId": "h-1", "emailAddress": "profile@example.com"})
            )
        if path.endswith("/history"):
            history = [
                {"messagesAdded": [{"message": {"id": item["id"], "threadId": item["thread"]}}]}
                for item in self.history_added
            ]
            return google_http.GoogleHttpResponse(
                200,
                json.dumps({"history": history, "historyId": self.history_id, "nextPageToken": ""}),
            )
        if "/messages/" in path:
            message_id = path.rsplit("/", 1)[-1]
            self.get_calls.append(message_id)
            if message_id in self.fail:
                raise google_http.GoogleHttpTransportError("transport_error")
            return google_http.GoogleHttpResponse(200, json.dumps(self.messages[message_id]))
        return google_http.GoogleHttpResponse(404, "")


class SuppressedGmailIngestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.assertEqual(watcher.__name__, PKG + ".watcher")
        self._dir = tempfile.TemporaryDirectory(prefix="p11t5b2_")
        self.path = Path(self._dir.name) / "proactive.db"
        self.fake = _Fake()
        google_http.set_transport_for_tests(self.fake)
        self._header = mock.patch.object(
            auth, "authorization_header", return_value={"Authorization": "Bearer synthetic"}
        )
        self._header.start()
        self._status = mock.patch.object(
            auth,
            "store_status",
            return_value={"connected": True, "needs_reconnect": None, "missing_scopes": []},
        )
        self._status.start()
        proactive_store.set_ticket_override_for_tests(True)
        proactive_store.set_db_path_for_tests(self.path)
        self.conn = proactive_store.connect(self.path, retry=False)
        self.records = []
        self._logger = logging.getLogger("zola_watcher")
        self._logger.setLevel(logging.INFO)
        self._handler = logging.Handler()
        self._handler.emit = lambda record: self.records.append(record)
        self._logger.addHandler(self._handler)

    def tearDown(self) -> None:
        self._logger.removeHandler(self._handler)
        self.conn.close()
        google_http.reset_transport_for_tests()
        self._header.stop()
        self._status.stop()
        auth.reset_auth_runtime_for_tests()
        proactive_store.set_db_path_for_tests(None)
        proactive_store.set_ticket_override_for_tests(None)
        self._dir.cleanup()

    def _logs(self) -> str:
        return "\n".join(record.getMessage() for record in self.records)

    def _baseline(self) -> None:
        result = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(result["ok"], result)
        self.records.clear()

    def _tombstone(self, message_id: str) -> str:
        digest = proactive_store.address_hash("gmail:" + message_id)
        self.conn.execute(
            "INSERT INTO phone_tombstones (identity_key_hash, created_at) VALUES (?, ?)",
            (digest, "2026-06-01T00:00:00Z"),
        )
        self.conn.commit()
        return digest

    def test_tombstoned_message_is_suppressed_and_not_retried(self) -> None:
        self._baseline()
        digest = self._tombstone(MESSAGE_ID)
        self.fake.history_added = [{"id": MESSAGE_ID, "thread": "thread-1"}]
        self.fake.messages[MESSAGE_ID] = _message(MESSAGE_ID)
        self.fake.history_id = "h-3"
        first = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(first["ok"], first)
        self.assertEqual(first["new"], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT cursor_value FROM cursors").fetchone()[0], "h-3")
        self.assertEqual(self.fake.get_calls, [MESSAGE_ID])
        row = self.conn.execute(
            "SELECT error_class, disposition FROM watcher_rejects"
        ).fetchone()
        self.assertEqual(row["error_class"], "suppressed")
        self.assertEqual(row["disposition"], "passed")
        self.assertIn("zola_watcher.gmail_ingest_suppressed hash=" + digest, self._logs())
        self.assertNotIn(MESSAGE_ID, self._logs())
        self.records.clear()
        second = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(second["ok"], second)
        self.assertEqual(second["new"], 0)
        self.assertEqual(self.fake.get_calls, [MESSAGE_ID])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)
        self.assertNotIn("gmail_ingest_suppressed", self._logs())

    def test_newer_message_in_the_same_poll_is_stored(self) -> None:
        self._baseline()
        self._tombstone(MESSAGE_ID)
        self.fake.history_added = [
            {"id": MESSAGE_ID, "thread": "thread-1"},
            {"id": NEWER_ID, "thread": "thread-2"},
        ]
        self.fake.messages[MESSAGE_ID] = _message(MESSAGE_ID)
        self.fake.messages[NEWER_ID] = _message(NEWER_ID)
        self.fake.history_id = "h-4"
        result = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["new"], 1)
        self.assertIsNone(
            self.conn.execute(
                "SELECT id FROM items WHERE message_id = ?", (MESSAGE_ID,)
            ).fetchone()
        )
        stored = self.conn.execute(
            "SELECT watch_evaluated FROM items WHERE message_id = ?", (NEWER_ID,)
        ).fetchone()
        self.assertIsNotNone(stored)
        self.assertEqual(stored["watch_evaluated"], 1)
        self.assertEqual(self.conn.execute("SELECT cursor_value FROM cursors").fetchone()[0], "h-4")

    def test_transport_hold_still_blocks_the_cursor(self) -> None:
        self._baseline()
        self.fake.history_added = [{"id": HELD_ID, "thread": "thread-held"}]
        self.fake.messages[HELD_ID] = _message(HELD_ID)
        self.fake.fail.add(HELD_ID)
        self.fake.history_id = "h-5"
        held = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(held.get("held"), held)
        self.assertEqual(self.conn.execute("SELECT cursor_value FROM cursors").fetchone()[0], "h-1")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM watcher_rejects").fetchone()[0], 0)
        self.assertNotIn("gmail_ingest_suppressed", self._logs())
        again = watcher.run_gmail(self.conn, now=T0)
        self.assertTrue(again.get("held"), again)
        self.assertGreaterEqual(self.fake.get_calls.count(HELD_ID), 2)
