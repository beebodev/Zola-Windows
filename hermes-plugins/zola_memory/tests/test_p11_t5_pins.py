"""Forget reproduction pin. The JSON was captured on 116050d in the scratch worktree.

This test re-runs that measurement on the code under test. Before any T5
forget change the counts match. A later change must show the approved difference
beside this capture, not replace the capture.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

_CAPTURE = Path(__file__).resolve().parent / "p11_t5_base_capture.json"
_SCRIPT = Path(__file__).resolve().parent / "p11_t5_capture_base.py"
_PLUGINS = Path(__file__).resolve().parents[2]
_BASE = "116050d9d7ed332cbd58c32bef1fead4c3087a5e"


class ForgetReproductionPinTests(unittest.TestCase):
    def test_notebook_remove_matches_base_capture(self) -> None:
        stored = json.loads(_CAPTURE.read_text(encoding="utf-8"))
        self.assertEqual(stored["captured_from"], _BASE)
        completed = subprocess.run(
            [sys.executable, str(_SCRIPT), str(_PLUGINS)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        live = json.loads(completed.stdout)
        self.assertEqual(live["after_remove"], stored["after_remove"])
        self.assertEqual(stored["after_remove"]["episodes"], 1)
        self.assertEqual(stored["after_remove"]["entities"], 2)
        self.assertEqual(stored["after_remove"]["claims"], 0)


if __name__ == "__main__":
    unittest.main()
