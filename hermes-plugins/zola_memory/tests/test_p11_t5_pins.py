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
        base = stored["after_remove"]
        # Base on 116050d deleted by shared words. Approved tip keeps the
        # unrelated episodes, both entities, and the claim. The pending turn
        # matches the fact's words, so it is removed (decision 1 said pending 1).
        approved = {
            "facts": 0,
            "episodes": 3,
            "episode_entities": 2,
            "pending_turns": 0,
            "entities": 4,
            "claims": 1,
            "claim_batches": 1,
            "tombstones": 1,
            "generation": 1,
            "episode_ids": ["ep-fence", "ep-job", "ep-kettle"],
            "entity_ids": ["ent-claim", "ent-only", "principal", "self"],
        }
        self.assertEqual(base["episodes"], 1)
        self.assertEqual(base["entities"], 2)
        self.assertEqual(base["claims"], 0)
        self.assertEqual(base["pending_turns"], 0)
        self.assertEqual(live["after_remove"], approved)
        self.assertNotEqual(live["after_remove"]["episodes"], base["episodes"])


if __name__ == "__main__":
    unittest.main()
