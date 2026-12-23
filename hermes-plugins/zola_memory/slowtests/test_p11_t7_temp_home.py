"""A memory test that would write outside the temp folder fails."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from tests.temp_home import assert_temp_home, install_temp_home_guard


class TempHomeGuardTests(unittest.TestCase):
    def test_a_home_inside_temp_is_accepted(self) -> None:
        folder = Path(tempfile.mkdtemp(prefix="p11t7-home-"))
        try:
            self.assertEqual(assert_temp_home(folder), folder.resolve())
        finally:
            folder.rmdir()

    def test_a_home_outside_temp_is_refused(self) -> None:
        outside = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        with self.assertRaises(RuntimeError):
            assert_temp_home(outside)

    def test_open_store_outside_temp_writes_nothing(self) -> None:
        install_temp_home_guard()
        import store

        outside = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "p11t7-must-not-exist"
        with self.assertRaises(RuntimeError):
            store.open_store(outside)
        self.assertFalse(outside.exists())


if __name__ == "__main__":
    unittest.main()
