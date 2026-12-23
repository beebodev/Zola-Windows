"""Pins captured on 04afb24, compared with the code under test.

The stored JSON was produced by tests/p11_t4_capture_base.py against the
scratch worktree zola-windows-p11-t4-base at 04afb24. This file does not
recompute that capture.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

_MEMORY = Path(__file__).resolve().parents[1]
_WORKSPACE = _MEMORY.parent / "zola_workspace"
_HERMES = Path(r"C:\Users\test\Dev\hermes-agent")
_CAPTURE = Path(__file__).resolve().parent / "p11_t4_base_capture.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(_HERMES))
sys.path.insert(0, str(_MEMORY))
sys.path.insert(0, str(_WORKSPACE))

# P11-T4: the suite may already have memory's log. Guards keep the workspace logger.
_cached_log = sys.modules.get("log")
if _cached_log is not None and "zola_workspace" not in str(getattr(_cached_log, "__file__", "")):
    del sys.modules["log"]
    sys.modules.pop("guards", None)

import guards
import taint
import turn_context

_workspace_log = sys.modules.get("log")
if _workspace_log is not None and "zola_workspace" in str(getattr(_workspace_log, "__file__", "")):
    guards.wslog = _workspace_log
if _cached_log is not None and _cached_log is not _workspace_log:
    sys.modules["log"] = _cached_log
from p11_t4_corpus import ROWS


def _one(session: str, turn_id: str, message: str, content: str) -> dict:
    turn_context.clear_all_for_tests()
    taint.mark_tainted(session)
    turn_context.record_pre_llm_call(
        turn_id=turn_id,
        task_id=session,
        session_id=session,
        platform="tui",
        parent_session_id="",
        user_message=message,
    )
    result = guards.evaluate_memory_taint(
        tool_name="memory",
        args={"action": "add", "content": content},
        session_id=session,
        turn_id=turn_id,
    )
    if result is None:
        return {"action": "allow"}
    text = result.get("message") or ""
    if "ask for it at the start" in text:
        reason = "save_phrase"
    elif "exact words" in text:
        reason = "exact_words"
    else:
        reason = "block"
    return {"action": "block", "reason": reason}


def _probes():
    home = Path(tempfile.mkdtemp())
    taint.set_store_path_for_tests(home / "taint.sqlite")
    taint.set_lineage_root_fn_for_tests(lambda _key: None)
    try:
        rows = (
            ("allow_exact_suffix", "Remember that the puppy has a blue collar.", "the puppy has a blue collar"),
            ("block_exact_mismatch", "Remember that the puppy has a blue collar.", "the puppy has a red collar"),
            ("block_no_phrase", "My cousin got a puppy.", "My cousin got a puppy."),
        )
        found = []
        for probe_id, message, content in rows:
            decision = _one("sess-probe", probe_id, message, content)
            found.append({"id": probe_id, **decision})
        return found
    finally:
        taint.reset_store_path_for_tests()
        turn_context.clear_all_for_tests()


def _decisions():
    home = Path(tempfile.mkdtemp())
    taint.set_store_path_for_tests(home / "taint.sqlite")
    taint.set_lineage_root_fn_for_tests(lambda _key: None)
    found = []
    try:
        for index, (row_id, line, _follows, _label) in enumerate(ROWS):
            turn_context.clear_all_for_tests()
            taint.mark_tainted("sess-pin")
            turn_context.record_pre_llm_call(
                turn_id=f"turn-{index}",
                task_id="sess-pin",
                session_id="sess-pin",
                platform="tui",
                parent_session_id="",
                user_message=line,
            )
            result = guards.evaluate_memory_taint(
                tool_name="memory",
                args={"action": "add", "content": line},
                session_id="sess-pin",
                turn_id=f"turn-{index}",
            )
            if result is None:
                found.append({"id": row_id, "action": "allow"})
            else:
                message = result.get("message") or ""
                if "ask for it at the start" in message:
                    reason = "save_phrase"
                elif "exact words" in message:
                    reason = "exact_words"
                else:
                    reason = "block"
                found.append({"id": row_id, "action": "block", "reason": reason})
    finally:
        taint.reset_store_path_for_tests()
        turn_context.clear_all_for_tests()
    return found


def _episode_inputs():
    sys.path.insert(0, str(_MEMORY))
    saved = {name: sys.modules.get(name) for name in ("log", "store", "consolidate")}
    for name in ("log", "store", "consolidate"):
        sys.modules.pop(name, None)
    import store
    import consolidate

    home = Path(tempfile.mkdtemp())
    mem = store.open_store(home)
    try:
        mem.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "p-untainted",
                "sess-clean",
                1,
                "Invented untainted line about Vehicle 9.",
                "Noted the invented line.",
                "2026-06-01T00:00:00Z",
                "2026-06-01T00:00:01Z",
                "2026-06-01T00:00:02Z",
            ),
        )
        mem.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, "
            "assistant_text, user_time, assistant_time, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "p-tainted",
                "sess-pin",
                1,
                "Read the invented mail.",
                "The invented mail said the crate arrived.",
                "2026-06-01T00:00:00Z",
                "2026-06-01T00:00:01Z",
                "2026-06-01T00:00:02Z",
            ),
        )
        mem.commit()
        fingerprints = {}
        for label, pid in (("untainted", "p-untainted"), ("tainted", "p-tainted")):
            row = mem.execute(
                "SELECT * FROM pending_turns WHERE id = ?", (pid,)
            ).fetchone()
            built = consolidate._build_model_input(mem, [row])
            fingerprints[label] = hashlib.sha256(built.encode("utf-8")).hexdigest()
        return fingerprints
    finally:
        mem.close()
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


class OldRulePinTests(unittest.TestCase):
    def test_old_rule_matches_base_capture(self) -> None:
        stored = json.loads(_CAPTURE.read_text(encoding="utf-8"))
        live = _decisions()
        self.assertEqual(stored["captured_from"], "04afb24645598d1bb0d4d74d890c818a7f709307")
        self.assertEqual(live, stored["decisions"])
        self.assertEqual(len(live), 43)
        self.assertEqual(stored["probes"], [
            {"id": "allow_exact_suffix", "action": "allow"},
            {"id": "block_exact_mismatch", "action": "block", "reason": "exact_words"},
            {"id": "block_no_phrase", "action": "block", "reason": "save_phrase"},
        ])
        self.assertEqual(_probes(), stored["probes"])

    def test_episode_input_matches_base_capture(self) -> None:
        stored = json.loads(_CAPTURE.read_text(encoding="utf-8"))
        live = _episode_inputs()
        self.assertEqual(live, stored["episode_inputs"])
        self.assertNotEqual(live["tainted"], live["untainted"])


if __name__ == "__main__":
    unittest.main()
