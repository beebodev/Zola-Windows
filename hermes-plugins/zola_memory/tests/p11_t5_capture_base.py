"""Capture forget counts on a code root. Run: python p11_t5_capture_base.py <plugins-root>."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

FACT = "Rowena Pellbright plays the cello."
EP1 = "Rowena Pellbright repaired the garden fence."
EP2 = "The harbour office hired Rowena Pellbright."
EP3 = "The kettle boiled at breakfast."
STAMP = "2026-10-04T12:00:00Z"


def main() -> None:
    root = Path(sys.argv[1])
    hermes = Path(r"C:\Users\test\Dev\hermes-agent")
    sys.path.insert(0, str(hermes))
    sys.path.insert(0, str(root / "zola_memory"))
    import fact_index
    import forget
    import log as memlog
    import registry
    import store
    import consolidate
    from provider import ZolaMemoryProvider

    home = Path(tempfile.mkdtemp(prefix="p11t5_pin_"))
    os.environ["HERMES_HOME"] = str(home)
    memlog.reset_log_handler_for_tests()
    registry.clear_for_tests()
    forget.set_erase_failure_hook(None)
    consolidate.reset_for_tests()
    consolidate.set_background_enabled_for_tests(False)
    forget.set_client_origin_override_for_tests(True)
    try:
        memories = home / "memories"
        memories.mkdir()
        (memories / "USER.md").write_text("", encoding="utf-8")
        (memories / "MEMORY.md").write_text(FACT, encoding="utf-8")
        provider = ZolaMemoryProvider()
        provider.initialize("s-repro", hermes_home=str(home), platform="tui", parent_session_id="")
        fact_index.run_file_check(provider._conn, home, force=True)
        conn = provider._conn
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('ent-only', 'Rowena Pellbright', 'person', ?)",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO entities (id, name, kind, created_at) VALUES ('ent-claim', 'Harlow Quill', 'person', ?)",
            (STAMP,),
        )
        for eid, summary in (("ep-fence", EP1), ("ep-job", EP2), ("ep-kettle", EP3)):
            conn.execute(
                "INSERT INTO episodes (id, summary, significance, event_time, event_time_basis, "
                "event_time_evidence, open_items_json, source_session_id, source_turn_start, "
                "source_turn_end, recorded_at) VALUES (?, ?, 'synthetic', ?, 'stated', '', '[]', 's-repro', 1, 1, ?)",
                (eid, summary, STAMP, STAMP),
            )
        conn.execute("INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep-fence', 'ent-only')")
        conn.execute("INSERT INTO episode_entities (episode_id, entity_id) VALUES ('ep-job', 'ent-only')")
        conn.execute(
            "INSERT INTO claim_batches (id, writer, created_at, undone_at, undo_reason, batch_kind, claim_ids) "
            "VALUES ('b1', 'test', ?, NULL, NULL, 'write', '[]')",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO claims (id, subject_kind, subject_id, predicate, object_kind, "
            "object_entity_id, object_mention_id, value_text, value_number, value_date, "
            "claim_kind, source_party_id, channel, source_ref, lineage_root, observed_at, "
            "event_time, valid_from, valid_to, event_time_basis, valid_from_basis, "
            "valid_to_basis, record_state, sensitivity, writer, batch_id, "
            "direct_knowledge, independence_evidence) VALUES ("
            "'c-claim', 'entity', 'ent-claim', 'why_it_matters', 'text', NULL, NULL, 'note', NULL, NULL, "
            "'attribute', 'principal', 'conversation', 'ref-1', 'unknown', ?, "
            "NULL, NULL, NULL, 'unknown', 'unknown', 'unknown', 'active', 'ordinary', "
            "'test', 'b1', 0, NULL)",
            (STAMP,),
        )
        conn.execute(
            "INSERT INTO pending_turns (id, session_id, turn_index, user_text, assistant_text, "
            "user_time, assistant_time, consolidation_generation, forget_hold, created_at) "
            "VALUES ('pend-1', 's-repro', 1, ?, 'ok', ?, ?, 0, 0, ?)",
            (EP1, STAMP, STAMP, STAMP),
        )
        conn.commit()
        (memories / "MEMORY.md").write_text("", encoding="utf-8")
        provider._current_user_message = "Forget that."
        provider.on_memory_write("remove", "memory", "", metadata={"old_text": FACT})
        names = (
            "facts", "episodes", "episode_entities", "pending_turns", "entities",
            "claims", "claim_batches", "tombstones",
        )
        counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in names}
        counts["generation"] = forget.get_consolidation_generation(conn)
        counts["episode_ids"] = [row[0] for row in conn.execute("SELECT id FROM episodes ORDER BY 1")]
        counts["entity_ids"] = [row[0] for row in conn.execute("SELECT id FROM entities ORDER BY 1")]
        print(json.dumps({"captured_from": "116050d9d7ed332cbd58c32bef1fead4c3087a5e", "after_remove": counts}))
        provider.shutdown()
    finally:
        forget.set_client_origin_override_for_tests(None)
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
