"""Every sqlite object in the three stores, and how forget treats it.

Plain data. ``registry.py`` is the session-to-provider map and is a different
module. zola_phone opens proactive.db and has no database of its own.
zola_tools has none. Hermes state.db is not one of these stores.
"""

from __future__ import annotations

FTS_SHADOW_SUFFIXES = ("data", "idx", "content", "docsize", "config")

STORES = (
    {
        "id": "memory",
        "relative_path": "zola_memory/zola_memory.db",
        "owner": "zola_memory",
    },
    {
        "id": "proactive",
        "relative_path": "proactive/proactive.db",
        "owner": "zola_workspace",
    },
    {
        "id": "taint",
        "relative_path": "zola_workspace/taint.sqlite",
        "owner": "zola_workspace",
    },
)

# Rollback snapshot in test_forget_phase4. Names live here; the test still
# requires the rows to be byte-identical after a rolled-back cascade.
CASCADE_SNAPSHOT_TABLES = (
    "facts",
    "fact_history",
    "episodes",
    "episode_fact_refs",
    "pending_turns",
    "tombstones",
)

# Counted by test_p9_store_forget. The deletion assertions stay in that test.
P9_MEMORY_COUNT_TABLES = (
    "entities",
    "entity_aliases",
    "entities_fts",
    "episodes",
    "episode_entities",
    "tombstones",
    "facts",
)

P9_PROACTIVE_COUNT_TABLES = (
    "items",
    "loops",
    "item_attempts",
    "deliveries",
)

# Non-literal SQL (f-string, name, or concatenation) passed to execute,
# executemany, or executescript. The table names in these functions are a
# fixed tuple or a migration column list, not a second writer.
DYNAMIC_SQL = (
    {"module": "store", "function": "execute_statements", "detail": "migration script split so it stays in the open transaction"},
    {"module": "store", "function": "enable_fts_secure_delete", "detail": "FTS_TABLES only"},
    {"module": "store", "function": "sanitize_after_erase", "detail": "FTS_TABLES only"},
    {"module": "fact_index", "function": "_store_has_history", "detail": "SELECT literals in a fixed tuple"},
    {"module": "taint", "function": "_connect", "detail": "TABLE_NAME is session_taint"},
    {"module": "taint", "function": "mark_tainted", "detail": "TABLE_NAME is session_taint"},
    {"module": "taint", "function": "_row_marked", "detail": "TABLE_NAME is session_taint"},
    {"module": "proactive_store", "function": "connect", "detail": "PRAGMA busy_timeout milliseconds"},
    {"module": "proactive_store", "function": "_migrate_v3", "detail": "ALTER TABLE literals"},
    {"module": "proactive_store", "function": "_migrate_v4", "detail": "ALTER TABLE literals"},
    {"module": "proactive_store", "function": "_migrate_v6", "detail": "items_v6 scratch copy, then renamed to items"},
    {"module": "proactive_store", "function": "_rebuild_loops_v8", "detail": "column list copied into loops"},
    {"module": "proactive_store", "function": "_expire_cleared_phone_content_locked", "detail": "items row change; the filter is a fixed helper"},
    {"module": "proactive_store", "function": "_clear_phone_content_locked", "detail": "items row change; the filter is a fixed helper"},
    {"module": "proactive_store", "function": "_set_eligibility", "detail": "items row change; placeholders for a fixed status list"},
    {"module": "proactive_store", "function": "_set_conversation", "detail": "items row change; one optional clause"},
    {"module": "proactive_store", "function": "_claim_speech", "detail": "items row change; one optional clause"},
    {"module": "proactive_store", "function": "_claim_next_speech", "detail": "items row change and a matching read"},
    {"module": "proactive_store", "function": "_purge_retention", "detail": "items row change; the filter is a fixed helper"},
    {"module": "proactive_store", "function": "_provisional_select", "detail": "items row change; one optional clause"},
    {"module": "proactive_store", "function": "list_unevaluated_phone_items", "detail": "SELECT; the filter is a fixed helper"},
    {"module": "proactive_store", "function": "list_surface_rows", "detail": "SELECT; the filter is a fixed helper"},
    {"module": "world.notebook", "function": "_shared_name_vehicle_line", "detail": "SELECT; placeholders for the shared names already found"},
)

# Renamed away before the migration commits. Not a finished-schema table.
MIGRATION_SCRATCH = (
    {"module": "proactive_store", "function": "_migrate_v6", "table": "items_v6"},
    {"module": "proactive_store", "function": "_rebuild_loops_v8", "table": "loops_v7"},
)

# Guard functions pre_tool_call_hook calls. An empty production caller fails
# the zero-caller check.
# Off the turn path. An empty production caller fails the zero-caller check.
FINGERPRINT_MAINTAIN = (
    ("world.fingerprints", "sweep_expired"),
    ("world.fingerprints", "release_unresumable"),
)

GUARD_RULES = (
    ("guards", "evaluate_memory_taint"),
    ("guards", "evaluate_notebook"),
    ("guards", "evaluate_terminal_google"),
    ("guards", "evaluate_self_mod"),
    ("guards", "evaluate_state_db"),
    ("guards", "evaluate_schedule"),
    ("guards", "evaluate_deepgram_key"),
    ("guards", "evaluate_config_self_edit"),
)

# No stage table. Switches are an empty tuple on purpose.
STAGE_SWITCHES = ()

# Present, and not called from production. The list may only shrink.
# P11-T4: the writer is the production caller. Forget stays deferred until T5.
# P11-T6: render_before_done is registered. The list only shrinks.
DEFERRED_CALLS = ()

# Deletes that are not the forget module and not the table's writer.
# Consolidation consumes a pending turn once the episode is committed.
APPROVED_PURGES = (
    {"module": "consolidate", "function": "_commit", "table": "pending_turns"},
)

# Second writers that are not the table's owner. Do not add one without a
# track that owns it.
KNOWN_EXCEPTIONS = (
    {
        "id": "T5-pending-forget",
        "store": "memory",
        "table": "meta",
        "key": "pending_proactive_forget",
        "module": "proactive_store",
        "op": "delete",
        "track": "T5",
        "detail": (
            "proactive_store deletes this memory.db key after a retry. "
            "forget.py is the writer. Not permanent."
        ),
    },
)

# meta is registered per key. Values are ids, counts, times, or flags.
META_KEYS = (
    {"store": "memory", "key": "schema_version", "writers": ("store",)},
    {"store": "memory", "key": "fingerprint_key_tag", "writers": ("world.fingerprints",)},
    {"store": "memory", "key": "consolidation_generation", "writers": ("forget",)},
    {"store": "memory", "key": "notebook_notice_pending", "writers": ("fact_index",)},
    {"store": "memory", "key": "notebook_rebuild_held", "writers": ("fact_index",)},
    {"store": "memory", "key": "last_interaction_at", "writers": ("store", "time_context")},
    {"store": "memory", "key": "pending_erasures", "writers": ("store", "forget")},
    {"store": "memory", "key": "consolidate_lease_owner", "writers": ("consolidate",)},
    {"store": "memory", "key": "consolidate_lease_expires_at", "writers": ("consolidate",)},
    {"store": "memory", "key": "sanitize_pending", "writers": ("store",)},
    {"store": "memory", "key": "fts_secure_delete", "writers": ("store",)},
    {"store": "memory", "key": "files_sha256", "writers": ("store", "fact_index", "world.notebook")},
    {"store": "memory", "key": "notebook_import_done", "writers": ("world.notebook_import",)},
    {"store": "memory", "key": "forget_hold", "writers": ("forget",)},
    {"store": "memory", "key": "search_hides", "writers": ("forget",)},
    {"store": "memory", "key": "pending_ask", "writers": ("world.save_gate",)},
    {"store": "memory", "key": "pending_ask_session", "writers": ("world.save_gate",)},
    {
        "store": "memory",
        "key": "session_context_generations",
        "writers": ("world.generation",),
    },
    {
        "store": "memory",
        "key": "pending_proactive_forget",
        "writers": ("forget",),
        "exception": "T5-pending-forget",
    },
    {"store": "proactive", "key": "schema_version", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "speech_post_noted_attempt", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "surface_last_ticket_turn_at", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "surface_last_attempt_id", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "surface_last_confirmed", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "phone_surface_cutoff_at", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "watch403_fresh_chance_v1", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "ranker_state", "writers": ("proactive_store",)},
    {"store": "proactive", "key": "ranker_progress_at", "writers": ("proactive_store",)},
)


def _obj(
    store,
    name,
    kind,
    *,
    personal=False,
    forget_key="",
    writers=(),
    content=(),
    note="",
):
    return {
        "store": store,
        "name": name,
        "kind": kind,
        "personal": personal,
        "forget_key": forget_key,
        "writers": writers,
        "content_columns": content,
        "note": note,
    }


def _index(store, name, writers):
    return _obj(
        store,
        name,
        "index",
        writers=writers,
        note="follows its table",
    )


# forget_key is copied from the delete statements, not from a guess about
# what a later track might clear.
OBJECTS = (
    _obj("memory", "meta", "table", writers=("store", "forget", "consolidate", "fact_index", "time_context"), note="per key; no subject's words"),
    _obj("memory", "facts", "table", personal=True, forget_key="fact id when the fact is a target; save_session_id and save_turn_index name the saving turn", writers=("fact_index",), content=("text",)),
    _obj("memory", "facts_fts", "virtual", personal=True, forget_key="fact id when the fact is a target", writers=("fact_index",), content=("text",)),
    _obj("memory", "fact_history", "table", personal=True, forget_key="fact id when the fact is a target", writers=("fact_index",), content=("text",)),
    _obj("memory", "entities", "table", personal=True, forget_key="entity id", writers=("identity",), content=("name",), note="the identity writer is the only inserter"),
    _obj("memory", "entities_fts", "virtual", personal=True, forget_key="entity id", writers=("identity",), content=("name",), note="the identity writer maintains display names and name links"),
    _obj("memory", "entity_aliases", "table", personal=True, forget_key="entity id", writers=(), content=("alias",), note="migrated rows only; no production inserter"),
    _obj("memory", "entity_kind", "table", writers=("store",), note="kind vocabulary; no subject's words"),
    _obj("memory", "tombstones", "table", writers=("forget",), note="id, kind, time, and counts"),
    _obj("memory", "suppression", "table", forget_key="entity id, or name_key when the subject is not an entity", writers=("forget",), note="archive or a predicate group or a sensitivity class; name_key is a hash"),
    _obj("memory", "notebook_entries", "table", personal=True, forget_key="entry id", writers=("world.notebook_import", "world.notebook", "forget"), content=("text", "source_label"), note="source, topic tag, and in_file; in_file 0 is not written into the notebook file"),
    _obj("memory", "render_records", "table", forget_key="", writers=("world.notebook",), note="pair hashes and a clock; no notebook text"),
    _obj("memory", "pending_confirms", "table", forget_key="confirm id", writers=("forget",), note="bound ask; cleared at plugin load; never journaled"),
    _obj("memory", "forget_recovery", "table", forget_key="recovery id", writers=("forget",), note="in-flight step, generation, and a source-key hash"),
    _obj("memory", "audit_tombstones", "table", forget_key="audit id", writers=("forget",), note="counts only, kept one year"),
    _obj("memory", "forgotten_claim_ids", "table", forget_key="claim id", writers=("forget",), note="ids only, so a later undo can see the forget"),
    _obj("memory", "episodes", "table", personal=True, forget_key="episode id, episode_fact_refs, or the saving turn's recorded session and turn range", writers=("consolidate",), content=("summary", "significance", "event_time_evidence", "open_items_json")),
    _obj("memory", "episodes_fts", "virtual", personal=True, forget_key="episode id, episode_fact_refs, or the saving turn's recorded session and turn range", writers=("consolidate",), content=("summary",)),
    _obj("memory", "episode_entities", "table", forget_key="deleted with the episode or the entity", writers=("consolidate",), note="ids only"),
    _obj("memory", "episode_fact_refs", "table", forget_key="deleted with the episode or the fact", writers=("consolidate",), note="ids only"),
    _obj("memory", "pending_turns", "table", personal=True, forget_key="pending id, the saving turn, or term match of a not-yet-consolidated turn", writers=("pending",), content=("user_text", "assistant_text")),
    _obj("memory", "after_saves", "table", forget_key="pending id", writers=("world.after_save",), note="job state, coverage, and lineage; the words stay on the pending turn"),
    _obj("memory", "identity_links", "table", personal=True, forget_key="entity id", writers=("identity",), content=("value",), note="name or identifier; reversal is a new row"),
    _obj("memory", "identity_mentions", "table", personal=True, forget_key="subject entity id", writers=("identity",), content=("text_form",), note="subject_entity_id is the entity the mention was recorded for"),
    _obj("memory", "identity_mention_candidates", "table", personal=True, forget_key="entity id or mention id", writers=("identity",), content=("reason",), note="a candidate is not a link"),
    _obj("memory", "identity_resolutions", "table", personal=True, forget_key="deleted with the mention or the entity", writers=("identity",), content=("reason",), note="mention to entity; no claim move in T1"),
    _obj("memory", "entities_kind_insert", "trigger", writers=("store",), note="rejects an unknown entity kind"),
    _obj("memory", "entities_kind_update", "trigger", writers=("store",), note="rejects an unknown entity kind"),
    _obj("memory", "entities_legacy_kind_insert", "trigger", writers=("identity",), note="rejects a new org or other row"),
    _obj("memory", "entities_legacy_kind_update", "trigger", writers=("identity",), note="other may stay other; org may not be written"),
    _obj("memory", "entities_anchor_delete", "trigger", writers=("identity",), note="self and principal cannot be deleted"),
    _obj("memory", "entities_anchor_update", "trigger", writers=("identity",), note="self and principal cannot change id or kind"),
    _index("memory", "idx_facts_target_state", ("store",)),
    _index("memory", "idx_facts_state", ("store",)),
    _index("memory", "idx_facts_active_text", ("store",)),
    _index("memory", "idx_fact_history_fact_id", ("store",)),
    _index("memory", "idx_entities_name", ("store",)),
    _index("memory", "idx_entity_aliases_alias", ("store",)),
    _index("memory", "idx_identity_links_entity", ("identity",)),
    _index("memory", "idx_identity_links_value", ("identity",)),
    _index("memory", "idx_identity_mentions_subject", ("identity",)),
    _index("memory", "idx_identity_mention_candidates_mention", ("identity",)),
    _index("memory", "idx_identity_mention_candidates_entity", ("identity",)),
    _index("memory", "idx_identity_resolutions_mention", ("identity",)),
    _index("memory", "idx_identity_resolutions_entity", ("identity",)),
    # P11-T2: claim tables. The batch row is removed only when its claims are gone.
    _obj(
        "memory",
        "claims",
        "table",
        personal=True,
        forget_key="subject entity, object entity, or mention subject",
        writers=("world.claim_engine",),
        content=("value_text",),
    ),
    _obj(
        "memory",
        "claim_links",
        "table",
        personal=True,
        forget_key="either claim id",
        writers=("world.claim_engine",),
        note="ids and link kind",
    ),
    _obj(
        "memory",
        "claim_batches",
        "table",
        personal=True,
        forget_key="removed when no claim from the batch remains",
        writers=("world.claim_engine",),
        content=("claim_ids",),
        note="writer, time, and undo code",
    ),
    _obj("memory", "claim_predicate", "table", writers=("world.claim_schema",), note="predicate vocabulary"),
    _obj("memory", "claim_kind", "table", writers=("world.claim_schema",), note="claim kind vocabulary"),
    _obj("memory", "claim_channel", "table", writers=("world.claim_schema",), note="channel vocabulary"),
    _obj("memory", "claim_evidence", "table", writers=("world.claim_schema",), note="independence evidence vocabulary"),
    _obj("memory", "claims_predicate_insert", "trigger", writers=("world.claim_schema",), note="rejects an unknown or derived predicate"),
    _obj("memory", "claims_predicate_update", "trigger", writers=("world.claim_schema",), note="rejects an unknown or derived predicate"),
    _obj("memory", "claims_kind_insert", "trigger", writers=("world.claim_schema",), note="rejects an unknown claim kind"),
    _obj("memory", "claims_kind_update", "trigger", writers=("world.claim_schema",), note="rejects an unknown claim kind"),
    _obj("memory", "claims_channel_insert", "trigger", writers=("world.claim_schema",), note="rejects an unknown channel"),
    _obj("memory", "claims_channel_update", "trigger", writers=("world.claim_schema",), note="rejects an unknown channel"),
    _obj("memory", "claims_evidence_insert", "trigger", writers=("world.claim_schema",), note="rejects an unknown independence code"),
    _obj("memory", "claims_evidence_update", "trigger", writers=("world.claim_schema",), note="rejects an unknown independence code"),
    _obj("memory", "claims_direct_insert", "trigger", writers=("world.claim_schema",), note="direct knowledge requires principal"),
    _obj("memory", "claims_direct_update", "trigger", writers=("world.claim_schema",), note="direct knowledge requires principal"),
    _index("memory", "idx_claims_subject", ("world.claim_schema",)),
    _index("memory", "idx_claims_object", ("world.claim_schema",)),
    _index("memory", "idx_claims_batch", ("world.claim_schema",)),
    _index("memory", "idx_claims_source", ("world.claim_schema",)),
    _index("memory", "idx_claim_links_from", ("world.claim_schema",)),
    _index("memory", "idx_claim_links_to", ("world.claim_schema",)),
    _index("memory", "idx_pending_dedupe", ("store",)),
    _obj("proactive", "meta", "table", writers=("proactive_store",), note="per key; no subject's words"),
    _obj(
        "proactive",
        "items",
        "table",
        personal=True,
        forget_key="entity id, address hash, source id, or display name",
        writers=("proactive_store",),
        content=("subject", "snippet", "body", "gist", "sender_address", "sender_display_name", "sender_hint"),
    ),
    _obj("proactive", "item_attempts", "table", forget_key="deleted with the item", writers=("proactive_store",), note="attempt status; no subject's words"),
    _obj("proactive", "deliveries", "table", forget_key="deleted with the item", writers=("proactive_store",), note="outcome and time; no subject's words"),
    _obj(
        "proactive",
        "loops",
        "table",
        personal=True,
        forget_key="entity id, address hash, or source id; display name and subject are cleared",
        writers=("proactive_store",),
        content=("sender_display_name", "subject"),
    ),
    _obj("proactive", "cursors", "table", writers=("proactive_store",), note="sync cursor; no subject's words"),
    _obj("proactive", "watcher_health", "table", writers=("proactive_store",), note="operational status"),
    _obj("proactive", "watcher_rejects", "table", writers=("proactive_store",), note="error class and hash"),
    _obj("proactive", "calendar_events", "table", writers=("proactive_store",), note="calendar id, event id, and times; no title or attendee"),
    _obj("proactive", "phone_tombstones", "table", writers=("proactive_store",), note="identity hash and time"),
    _index("proactive", "idx_items_idempotency", ("proactive_store",)),
    _index("proactive", "idx_items_phone_sender", ("proactive_store",)),
    _obj("taint", "session_taint", "table", writers=("taint",), note="session id and a timestamp; forget does not clear it"),
    _obj(
        "memory",
        "fingerprint_membership",
        "table",
        forget_key="session id",
        writers=("world.fingerprints", "forget"),
        note="session and the lineage root at capture; no message text",
    ),
    _obj(
        "memory",
        "fingerprint_seen",
        "table",
        forget_key="session id or item id",
        writers=("world.fingerprints", "forget"),
        note="channel, sender hash, lineage key, and times; no message text",
    ),
    _obj(
        "memory",
        "fingerprint_shingles",
        "table",
        forget_key="session id or item id",
        writers=("world.fingerprints", "forget"),
        note="shingle hashes only",
    ),
    _index("memory", "idx_fingerprint_seen_expires", ("world.fingerprints",)),
    _index("memory", "idx_fingerprint_shingles_hash", ("world.fingerprints",)),
    _obj(
        "memory",
        "episode_attribution",
        "table",
        forget_key="episode id; a forgotten source clears source_ref",
        writers=("consolidate", "world.fingerprints", "forget"),
        note="taint bit, channel, and item id; no summary text",
    ),
    _index("memory", "idx_episode_attribution_episode", ("consolidate",)),
    _index("memory", "idx_episode_attribution_source", ("world.fingerprints",)),
)


def objects(store_id=None):
    if store_id is None:
        return OBJECTS
    return tuple(obj for obj in OBJECTS if obj["store"] == store_id)


def names(store_id):
    return tuple(obj["name"] for obj in objects(store_id))


def table_names(store_id):
    return tuple(
        obj["name"] for obj in objects(store_id) if obj["kind"] in ("table", "virtual")
    )


def index_names(store_id):
    return tuple(obj["name"] for obj in objects(store_id) if obj["kind"] == "index")
