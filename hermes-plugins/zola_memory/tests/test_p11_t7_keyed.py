"""Keyed signature blobs. A missing or changed key stays unknown."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timezone
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
for _entry in (str(_HERMES), str(_MEMORY)):
    while _entry in sys.path:
        sys.path.remove(_entry)
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))

import log as memlog
import store
from tests.p11_t4_corpus import ROWS, SOURCES
from world import fingerprints

_MODULE = Path(r"C:\Users\test\Dev\zola-windows-p11-t7\tools\stable\StableCommon.psm1")
NOW = datetime(2026, 6, 2, tzinfo=timezone.utc)
PAGE = "The ferry schedule says the early boat leaves at seven."


class KeyedBlobTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory(prefix="p11t7key_")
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

    def _cover(self, conn, session="s-web", lineage="root-1") -> str:
        return fingerprints.coverage(conn, session, tainted=True, now=NOW, lineage_key=lineage)

    def test_a_queued_capture_does_not_follow_the_next_home(self) -> None:
        fingerprints.set_capture_connection_for_tests(None)
        fingerprints.set_capture_hold_for_tests(True)
        other = Path(tempfile.mkdtemp(prefix="p11t7keyb_"))
        try:
            fingerprints.set_capture_home(self.home)
            fingerprints.capture_shown("s-held", "web", "page", PAGE)
            os.environ["HERMES_HOME"] = str(other)
            fingerprints.set_capture_home(other)
            store.open_store(other).close()
            fingerprints._drain("s-held")
            other_conn = store.open_store(other)
            try:
                count = other_conn.execute("SELECT COUNT(*) FROM fingerprint_seen").fetchone()[0]
            finally:
                other_conn.close()
            self.assertEqual(count, 0)
            own = self.conn.execute(
                "SELECT COUNT(*) FROM fingerprint_seen WHERE session_id = ?",
                ("s-held",),
            ).fetchone()[0]
            self.assertEqual(own, 1)
        finally:
            fingerprints.set_capture_hold_for_tests(False)
            fingerprints.set_capture_home(None)
            fingerprints.set_capture_connection_for_tests(self.conn)
            os.environ["HERMES_HOME"] = str(self.home)
            shutil.rmtree(other, ignore_errors=True)

    def test_a_missing_key_starts_a_new_lineage(self) -> None:
        fingerprints.capture(self.conn, "s-web", "web", "page", "-", PAGE, NOW, lineage_key="root-1")
        rows = list(self.conn.execute(
            "SELECT state, key_id, length(COALESCE(signature_blob, X'')) FROM fingerprint_seen"
        ))
        self.assertEqual(self._cover(self.conn), "present", rows)
        key = fingerprints.profile_key_path(self.home)
        key.unlink()
        self.assertEqual(self._cover(self.conn), "unknown")
        fingerprints.capture(
            self.conn, "s-new", "web", "later", "-", "The late boat leaves at nine from the south dock.", NOW,
            lineage_key="root-2",
        )
        self.assertTrue(key.is_file())
        self.assertEqual(len(key.read_bytes()), 32)
        self.assertEqual(self._cover(self.conn), "unknown")
        self.assertEqual(self._cover(self.conn, "s-new", "root-2"), "present")
        log_path = self.home / "logs" / "zola_memory.log"
        self.assertIn("fingerprint_key", log_path.read_text(encoding="utf-8"))
        with self.assertRaises(fingerprints.LookupFailed):
            fingerprints.matching_item(self.conn, "s-web", PAGE, NOW, "root-1")

    def test_a_short_key_file_is_set_aside(self) -> None:
        fingerprints.capture(self.conn, "s-web", "web", "page", "-", PAGE, NOW, lineage_key="root-1")
        key = fingerprints.profile_key_path(self.home)
        key.write_bytes(b"short")
        fingerprints.capture(
            self.conn, "s-new", "web", "later", "-", "The late boat leaves at nine from the south dock.", NOW,
            lineage_key="root-2",
        )
        aside = list(key.parent.glob("fingerprint.key.aside.*"))
        self.assertEqual([item.read_bytes() for item in aside], [b"short"])
        self.assertEqual(len(key.read_bytes()), 32)
        self.assertEqual(self._cover(self.conn), "unknown")
        self.assertEqual(self._cover(self.conn, "s-new", "root-2"), "present")

    def test_a_failed_read_does_not_replace_the_key(self) -> None:
        fingerprints.capture(self.conn, "s-web", "web", "page", "-", PAGE, NOW, lineage_key="root-1")
        key = fingerprints.profile_key_path(self.home)
        original = key.read_bytes()
        real = Path.read_bytes

        def boom(self):
            if self == key:
                raise OSError("busy")
            return real(self)

        with mock.patch.object(Path, "read_bytes", boom):
            with self.assertRaises(fingerprints.KeyUnreadable):
                fingerprints.read_profile_key(self.home, create=True, conn=self.conn)
        self.assertEqual(key.read_bytes(), original)
        self.assertEqual(list(key.parent.glob("fingerprint.key.aside.*")), [])
        self.assertEqual(self._cover(self.conn), "present")

    def test_two_threads_create_one_key(self) -> None:
        barrier = threading.Barrier(2)
        found = []

        def create() -> None:
            barrier.wait()
            found.append(fingerprints.read_profile_key(self.home, create=True, conn=self.conn))

        threads = [threading.Thread(target=create) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0], found[1])
        self.assertEqual(len(found[0]), 32)

    def test_over_the_token_cap_is_unknown(self) -> None:
        text = " ".join("word%s" % index for index in range(fingerprints.TOKEN_CAP + 1))
        fingerprints.capture(self.conn, "s-web", "web", "huge", "-", text, NOW, lineage_key="root-1")
        self.assertEqual(self._cover(self.conn), "unknown")

    def test_old_shingle_rows_stay_unknown(self) -> None:
        fingerprints.capture(self.conn, "s-web", "web", "page", "-", PAGE, NOW, lineage_key="root-1")
        expires = "2099-01-01T00:00:00Z"
        self.conn.execute(
            "INSERT INTO fingerprint_shingles (session_id, item_id, shingle_hash, expires_at) "
            "VALUES ('s-web', 'old', 'abc', ?)",
            (expires,),
        )
        self.conn.execute(
            "INSERT INTO fingerprint_seen ("
            "session_id, item_id, channel, sender_hash, turn_id, state, seen_at, expires_at, lineage_key"
            ") VALUES ('s-web', 'old', 'web', '-', '', 'present', ?, ?, 'root-1')",
            (expires, expires),
        )
        self.conn.commit()
        self.assertEqual(self._cover(self.conn), "unknown")

    def test_quote_rule_matches_the_whole_corpus(self) -> None:
        for key, source in SOURCES.items():
            self.conn.execute("DELETE FROM fingerprint_seen")
            self.conn.execute("DELETE FROM fingerprint_shingles")
            self.conn.commit()
            fingerprints.capture(
                self.conn, "s-web", "email", "src-" + key, "-", source, NOW, lineage_key="root-1"
            )
            for row_id, line, follows, _label in ROWS:
                if follows != key:
                    continue
                old = fingerprints.quotes_text(line, source)
                hit = fingerprints.matching_item(self.conn, "s-web", line, NOW, "root-1")
                self.assertEqual(hit is not None, old, row_id)

    def test_backup_restores_with_the_key_and_not_without_it(self) -> None:
        fingerprints.capture(self.conn, "s-web", "web", "page", "-", PAGE, NOW, lineage_key="root-1")
        self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.conn.close()
        listed = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "$WarningPreference = 'SilentlyContinue'; "
                "Import-Module -Name $env:P11_STABLE -Force; "
                "(Get-ProfileFilesForBackup -ProfileRoot $env:P11_PROFILE).RelPath",
            ],
            capture_output=True,
            text=True,
            env={**os.environ, "P11_STABLE": str(_MODULE), "P11_PROFILE": str(self.home)},
            check=False,
        )
        self.assertEqual(listed.returncode, 0, listed.stderr)
        names = [line.strip() for line in listed.stdout.splitlines() if line.strip()]
        self.assertTrue(any(name.endswith("fingerprint.key") for name in names), names)
        self.assertFalse(any(name.endswith(("-wal", "-shm", "-journal")) for name in names), names)

        def restore(drop_key: bool) -> str:
            folder = tempfile.TemporaryDirectory(prefix="p11t7rest_")
            self.addCleanup(folder.cleanup)
            dest = Path(folder.name)
            for name in names:
                if drop_key and name.replace("\\", "/").endswith("fingerprint.key"):
                    continue
                source = self.home / name
                if not source.is_file():
                    continue
                target = dest / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            os.environ["HERMES_HOME"] = str(dest)
            conn = store.open_store(dest)
            try:
                return self._cover(conn)
            finally:
                conn.close()

        self.assertEqual(restore(False), "present")
        self.assertEqual(restore(True), "unknown")


if __name__ == "__main__":
    unittest.main()
