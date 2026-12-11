"""Capture old-rule decisions and the consolidation input hash on a code root.

Run with the base worktree's hermes-plugins path as argv[1]. Prints JSON.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path


def main() -> None:
    root = Path(sys.argv[1])
    corpus_path = Path(sys.argv[2])
    hermes = Path(r"C:\Users\test\Dev\hermes-agent")
    # Workspace before memory so `import log` is the workspace logger.
    sys.path.insert(0, str(hermes))
    sys.path.insert(0, str(root / "zola_memory"))
    sys.path.insert(0, str(root / "zola_workspace"))
    import guards
    import taint
    import turn_context

    spec = {}
    # Load corpus constants without importing tip plugins.
    text = corpus_path.read_text(encoding="utf-8")
    namespace: dict = {}
    exec(compile(text, str(corpus_path), "exec"), namespace)
    rows = namespace["ROWS"]
    home = Path(tempfile.mkdtemp())
    taint.set_store_path_for_tests(home / "taint.sqlite")
    taint.set_lineage_root_fn_for_tests(lambda _key: None)
    decisions = []
    for index, (row_id, line, _follows, _label) in enumerate(rows):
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
            decisions.append({"id": row_id, "action": "allow"})
        else:
            message = result.get("message") or ""
            if "ask for it at the start" in message:
                reason = "save_phrase"
            elif "exact words" in message:
                reason = "exact_words"
            else:
                reason = "block"
            decisions.append({"id": row_id, "action": "block", "reason": reason})

    probes = []
    for probe_id, message, content in (
        ("allow_exact_suffix", "Remember that the puppy has a blue collar.", "the puppy has a blue collar"),
        ("block_exact_mismatch", "Remember that the puppy has a blue collar.", "the puppy has a red collar"),
        ("block_no_phrase", "My cousin got a puppy.", "My cousin got a puppy."),
    ):
        turn_context.clear_all_for_tests()
        taint.mark_tainted("sess-probe")
        turn_context.record_pre_llm_call(
            turn_id=probe_id,
            task_id="sess-probe",
            session_id="sess-probe",
            platform="tui",
            parent_session_id="",
            user_message=message,
        )
        result = guards.evaluate_memory_taint(
            tool_name="memory",
            args={"action": "add", "content": content},
            session_id="sess-probe",
            turn_id=probe_id,
        )
        if result is None:
            probes.append({"id": probe_id, "action": "allow"})
        else:
            message_text = result.get("message") or ""
            if "ask for it at the start" in message_text:
                reason = "save_phrase"
            elif "exact words" in message_text:
                reason = "exact_words"
            else:
                reason = "block"
            probes.append({"id": probe_id, "action": "block", "reason": reason})

    # Memory's log and store, not the workspace logger already imported as `log`.
    sys.path.insert(0, str(root / "zola_memory"))
    for name in ("log", "store", "consolidate"):
        sys.modules.pop(name, None)
    import store
    import consolidate

    mem = store.open_store(home / "memory")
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
    finally:
        mem.close()
    print(json.dumps({
        "captured_from": "04afb24645598d1bb0d4d74d890c818a7f709307",
        "decisions": decisions,
        "probes": probes,
        "episode_inputs": fingerprints,
    }, indent=2))


if __name__ == "__main__":
    main()
