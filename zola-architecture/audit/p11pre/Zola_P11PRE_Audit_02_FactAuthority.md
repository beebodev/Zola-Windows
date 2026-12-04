# P11PRE Phase 2 — Fact authority and Hermes integration (Q1)

*Audit phase 2 of P11PRE (not Zola Phase 11). Diagnostic only. G-PRIVACY: no memory content quoted; examples use
invented placeholders. Labels: **EVIDENCE** (source line / doc section), **INFERENCE**, **UNRESOLVED**,
**PREDICTED** (behaviour of a proposed mechanism, from static reading only; nothing here is VERIFIED).*

*Paths: `hermes-agent` at pin `345cd2b` is cited as `hermes:<path>:<line>`. Windows repo paths are relative to
`C:\Users\test\Dev\zola-windows`. `zm/` = `hermes-plugins/zola_memory/`, `zw/` = `hermes-plugins/zola_workspace/`.*

Findings in this document: **P11PRE-AUD-01 to P11PRE-AUD-10.**

---

## 1. Hermes built-in memory at the pin

### 1.1 The memory tool

| Item | Evidence |
|---|---|
| Entry point | `hermes:tools/memory_tool.py:172` `memory_tool(action, target, content, old_text, …)`; actions `add` / `replace` / `remove`; targets `memory` (MEMORY.md, agent notes) and `user` (USER.md, user profile) (`hermes:tools/memory_tool.py:2-3`, `:245`). |
| Store | `hermes:tools/memory_tool_store.py:67` `class MemoryStore`, one per agent. Entries joined by `ENTRY_DELIMITER = "\n§\n"` (`:23`). |
| Write safety | File lock (`fcntl` / `msvcrt`) `:145-176`; whole-file atomic replace via `atomic_write_text` `:418-422`; add/replace/remove batches applied "atomically against the FINAL budget" `:323`. |
| Load-time sanitising | `load_from_disk` `:112-141` scans each entry with `scan_for_threats`; hits are replaced by a `[BLOCKED: …]` placeholder **in the prompt snapshot only** (live list keeps raw text). |
| Defaults | `memory_char_limit` 2200, `user_char_limit` 1375 (`:78`; `hermes:agent/agent_init.py:1260-1261`; `hermes:tools/memory_tool.py:56`). |
| Zola values | **EVIDENCE (lore):** `memory_char_limit` 4400, `user_char_limit` 4000 (`zola-architecture/lore/DESIGN_DECISIONS.md:840-841` P5-D05; `zola-architecture/identity/MEMORY_CONVENTIONS.md:22-32`). The live profile `config.yaml` is outside the repo and was not opened (G-NOCHANGE / no live reads) → live values **UNRESOLVED**; lore says they were reapplied. |
| Reserved name | `"memory"` is in `_HERMES_CORE_TOOLS` (`hermes:toolsets.py:11,24`). A provider tool with a core name is rejected at registration (`hermes:agent/memory_manager.py:349-366`). |

### 1.2 How USER.md / MEMORY.md reach every turn

- **EVIDENCE.** `load_from_disk` captures `_system_prompt_snapshot` "frozen at load time (prefix-cache stable)"
  (`hermes:tools/memory_tool_store.py:68-70, 84, 141`).
- **EVIDENCE.** The system prompt is built in three cache tiers; memory sits in the **volatile** tier after the
  skills index and before plugin sections, timestamp and environment hints (`hermes:agent/system_prompt.py:649-656`;
  `_memory_parts` `:460-487`). The builder says "Never re-rendered mid-session" (`:612`).
- **EVIDENCE.** The snapshot is refreshed only by `invalidate_system_prompt` → `load_from_disk`, called after context
  compression (`hermes:agent/system_prompt.py:678-696`).
- **INFERENCE.** A fact added mid-session is on disk and in the live list, but is not in the system prompt until the
  next compression or a new session; the model only "knows" it through the tool result in the transcript. The same
  holds for a **remove**: the removed text stays in the frozen prompt for the rest of the session (see AUD-10).
- **Size.** Bounded by the two char limits above (Zola: up to ~8.4 k characters of notebook in every request,
  INFERENCE from the limits).

### 1.3 External memory provider: `MemoryProvider` contract

`hermes:agent/memory_provider.py:75-192`. The manager holds the built-in provider plus **at most one** external
provider (`hermes:agent/memory_manager.py:283-288, 326-336`).

| Method | Kind | When called / what it may return (EVIDENCE) |
|---|---|---|
| `name` | abstract | identifier (`:83-85`) |
| `is_available` | abstract | gates activation; config/deps only (`:89-91`) |
| `initialize(session_id, **kw)` | abstract | once at agent start; kwargs include `hermes_home`, `platform`, may include `agent_context`, `parent_session_id`, `user_id` (`:93-101`) |
| `get_tool_schemas` | abstract | tool schemas, read **before** `initialize` (`:132-134`; Zola notes this at `zm/provider.py:164`) |
| `system_prompt_block` | optional | STATIC text; "recalled context goes through prefetch(), not here" (`:107-109`) |
| `prefetch(query)` | optional | recall text for this turn; "must be fast" (`:111-114`) |
| `queue_prefetch` | optional | background recall for next turn (`:116-117`) |
| `recall_status` | optional | indicator for last prefetch (`:119-122`) |
| `sync_turn(user, assistant, messages, turn_author)` | optional | persist completed turn, non-blocking; `turn_author = {id, name, is_bot}` (`:124-130`) |
| `handle_tool_call` | optional | provider tools; JSON string (`:136-138`) |
| `shutdown` | optional | flush/close (`:140-141`) |
| `on_turn_start(turn_number, message, **kw)` | hook | per turn; may carry `author_id/name/is_bot` (`:145-148`) |
| `identity_signature` | hook | gateway cache-bust values (`:150-154`) |
| `on_session_end(messages)` | hook | real session boundary only (`:156-157`) |
| `on_session_switch(new_id, parent_session_id, reset, rewound)` | hook | resume/branch/reset/compression (`:159-165`) |
| `on_pre_compress(messages)` | hook | text fed into compression summary (`:167-169`) |
| `on_delegation` | hook | parent-side subagent result (`:171-172`) |
| `get_config_schema` / `save_config` | setup | `hermes memory setup` (`:174-183`) |
| `on_memory_write(action, target, content, metadata)` | hook | mirror of a built-in memory-tool write; metadata "provenance such as write_origin, session_id, tool_name" (`:185-187`) |
| `backup_paths` | setup | state outside `HERMES_HOME` (`:189-192`) |

- **EVIDENCE.** `sync_all` runs every provider's `sync_turn` on a single background worker, "Never inline", writes
  serialized turn N before N+1 (`hermes:agent/memory_manager.py:480-504, 506-532`). Shutdown drains within a bound and
  reports abandoned writes (`:306-312`).
- **EVIDENCE.** Prefetch output is wrapped in `<memory-context>` and attached to the user message for that turn
  (`hermes:agent/turn_context.py:90, 782`; `hermes:agent/memory_manager.py:266-279`); streamed output is scrubbed of
  those spans (`:163-226`).

### 1.4 Prefetch and the 8-second timeout

- **EVIDENCE.** `_EXTERNAL_PREFETCH_TIMEOUT_S = 8.0` (`hermes:agent/memory_manager.py:32`). External prefetch runs on a
  thread joined with that timeout (`:418-427`); on timeout the provider is **skipped on later turns until the stuck
  call returns** (`:420-423, 428-432`). The built-in provider is not time-bounded (`:407-408`).
- **EVIDENCE.** `MemoryManager.__init__` accepts `external_prefetch_timeout` (`:290-299`), but the production
  construction passes nothing: `agent._memory_manager = _MemoryManager()` (`hermes:agent/agent_init.py:1275`). No
  config key feeds it (INFERENCE from the call site; only an eval script passes a value, `hermes:evals/memory/honcho_current_query.py:114`).
- **EVIDENCE.** Zola's `prefetch` takes `provider._lock` then `store.locked` and runs `retrieve_episodes` with no
  internal deadline (`zm/provider.py:180-196`). It returns nothing unless the turn is Brian's TUI conversation with a
  matching permit (`zm/retrieve.py:255-264`).

### 1.5 What supported configuration can change without editing Hermes

| Lever | Effect (EVIDENCE) |
|---|---|
| `memory.provider` | Selects the one external provider (`hermes:agent/agent_init.py:1267-1287`). Live profile uses `zola_memory` (`zola-architecture/lore/prompts/progress/PROC1-DEV_Progress.md:158`). |
| `memory.memory_enabled` / `memory.user_profile_enabled` | Flags for the built-in store; if both false no `MemoryStore` is built (`hermes:agent/agent_init.py:1254-1265`). |
| `memory.memory_char_limit` / `user_char_limit` / `nudge_interval` | Budgets and nudge cadence (`:1257-1261`). |
| `disabled_toolsets: [memory]` | Removes the memory toolset; a denylisted toolset is not loaded by an enabled-only check (`:1236-1246`). |
| `HERMES_HOME` / profiles | Relocates the files and the store per profile. |
| Plugin enable/disable | Does **not** toggle memory providers; exclusive plugins activate through `<category>.provider` (`PROC1-DEV_Progress.md:158`). |

**Cannot be done by config (EVIDENCE):** replace the tool named `memory` with a provider tool
(`hermes:agent/memory_manager.py:349-366`); change the frozen-snapshot behaviour or its tier position
(`hermes:agent/system_prompt.py:612, 649-656`); change the 8 s prefetch timeout (`agent_init.py:1275`); run more than
one external provider (`memory_manager.py:326-336`). **UNRESOLVED:** exact behaviour of the `memory` tool when the
store is disabled but the toolset is not (comment at `agent_init.py:1236-1239` implies it guards against
`store=None`); a build would need a test.

**Separation.** The built-in `MemoryStore` (files) and the `MemoryManager` external provider are separate objects;
both run together (`agent_init.py:1228-1287`). The provider learns of file writes only through `on_memory_write`.

---

## 2. `zola_memory` today

### 2.1 Authority (P6-D01) and derivation

| Knowledge | Authority | Derived copies | Evidence |
|---|---|---|---|
| Current durable facts | `USER.md` / `MEMORY.md` (memory tool only) | `facts`, `facts_fts` | `DESIGN_DECISIONS.md:900-907`; `MEMORY_CONVENTIONS.md:34-45` |
| Fact correction history | **`fact_history` in the store** (not in files) | — | `zm/fact_index.py:170-176` |
| Episodes | store `episodes` (sole authority) | `episodes_fts`, `episode_entities`, `episode_fact_refs` | `zm/store.py:255-279, 317-321` |
| Entities / aliases | derived from episodes by the consolidator | `entities_fts` | `zm/consolidate.py:1166-1174, 1201-1246` |
| Raw turns awaiting consolidation | `pending_turns` (transient) | — | `zm/store.py:281-292`; `zm/pending.py:153-177` |
| Erasure record | `tombstones` (content-free) | — | `zm/store.py:248-253`; `zm/forget.py:920` |

### 2.2 Schema (from source, schema v2)

`SCHEMA_VERSION = 2` (`zm/store.py:25`); migrations inside `BEGIN IMMEDIATE`, fail closed on a newer version
(`:147-195`).

- `facts(id, target, text, tag, state, learned_at, indexed_at, updated_at, superseded_at, source)`; unique active
  text per target (`:203-218`). `source` records the mechanism (notify / file check), not who said it.
- `facts_fts(fact_id, text)` (`:220-223`); `fact_history(id, fact_id, text, superseded_at)` (`:225-231`).
- `entities(id, name, kind, created_at)` (`:233-239`); `entity_aliases(entity_id, alias)` PK both (`:241-246`).
- `tombstones(id, record_kind, erased_at, counts_json)` (`:248-253`).
- `episodes(id, summary, significance, event_time, event_time_basis, event_time_evidence, open_items_json,
  source_session_id, source_turn_start, source_turn_end, recorded_at, source_user_time)` (`:255-267`, `:310-311`).
- `episode_entities`, `episode_fact_refs` link tables (`:269-279`).
- `pending_turns(…, consolidation_generation, forget_hold, turn_fingerprint)` with unique dedupe index
  `(session_id, user_time, turn_fingerprint)` (`:281-292, 303-314`).
- `episodes_fts`, `entities_fts` (`:316-327`); `meta` (lease, generation, schema version).

### 2.3 Writers (P6-D02) and readers

| Writer | Writes | Evidence |
|---|---|---|
| Hermes memory tool | `USER.md` / `MEMORY.md` | `hermes:tools/memory_tool.py:172` |
| `fact_index.handle_memory_write` (via `on_memory_write`) | `facts`, `facts_fts`, `fact_history` | `zm/provider.py:198-217`; `zm/fact_index.py:48-85, 88-196` |
| `fact_index.run_file_check` (turn start) | reconciles `facts` with files | `zm/provider.py:244`; `zm/fact_index.py:266, 428-447` |
| `pending.write_pending` (via `sync_turn`, Brian turns only) | `pending_turns` | `zm/provider.py:246-299`; `zm/pending.py:153-177` |
| `consolidate._commit` (background) | `episodes`, FTS, entities, aliases, links; deletes consumed pending rows | `zm/consolidate.py:1117-1198` |
| `forget.forget_cascade` / `erase_fact` / entity deletes | deletes + tombstones; generation bump | `zm/forget.py:753-965, 984, 1816-1846` |
| `forget._sweep_notebook` | **files**, but only by calling Hermes `memory_tool(action="remove")` | `zm/forget.py:1886-1906` |

No plugin code writes the notebook files directly (EVIDENCE: the only file path is `_sweep_notebook` through
`tools.memory_tool`). Readers: `retrieve.retrieve_episodes` (prefetch, `zm/retrieve.py:247-300`), forget search
(`zm/forget.py:1161-1292`), consolidator model input (`zm/consolidate.py:729-750`), and `zw/` forget/loop paths that
read `proactive.db` by entity id, address hashes or names (`zw/proactive_store.py:3502-3565`).

### 2.4 How facts, episodes, entities and aliases relate

Episodes reference facts through `episode_fact_refs` and never change them (P6-D02). Entities exist only because an
episode named them; the link is `episode_entities` (co-occurrence, no role). Aliases hang off one entity with no
source or confidence. Facts have **no** entity link: a fact about Person A and an episode naming Person A are joined
only by text search (EVIDENCE: no `fact_entities` table in `zm/store.py:203-327`).

### 2.5 Private Hermes API

`ctx._plugin_context().llm`: the docstring at `zm/__init__.py:33-40` calls it the "Sole call site", but the same call is
repeated in fallbacks at `zm/provider.py:59-73` and `zm/consolidate.py:315-331` (EVIDENCE). Consolidation depends on it
(no model → no episodes).

---

## 3. Options for fact authority

All four are options, not choices (G-NO-DESIGN). Costs are PREDICTED.

| | (a) Files stay authority, richer derived index | (b) Structured local store is authority; files rendered or retired | (c) Authority split by kind of knowledge | (d) Store authority, Hermes built-in memory switched off |
|---|---|---|---|---|
| Shape | Notebook stays; index gains entities/edges/observations derived from it | One Zola store; `USER.md`/`MEMORY.md` become a rendered view (read-only) | Files keep Brian's curated profile facts; store owns entities, relationships, observations, episodes | `memory_enabled`/`user_profile_enabled` false + `disabled_toolsets: [memory]`; Zola provider exposes its own differently named tools and injects via `prefetch` |
| Two authorities avoided by | Only one: files. But observations/edges aren't in files, so they need a second authority anyway (INFERENCE) | Single store; files never written except by renderer | One authority **per kind**, one writer per kind (P6-D02 pattern) | Single store; Hermes notebook absent |
| Forget completeness | Today's cascade + notebook sweep; history in a "derived" index is a gap (AUD-05) | One cascade over one store + re-render; rendered file must be regenerated in the same transaction boundary | Two cascades (files, store) that must both run; today's sweep pattern extends | One cascade; no frozen snapshot to stale (AUD-10 avoided) |
| Prompt cost | Unchanged (~8.4 k chars max) + prefetch | Rendered view can be budgeted/selected per turn | Profile files unchanged + prefetch for the rest | Only what prefetch returns; no fixed notebook block |
| Latency in 8 s budget | Index reads are local FTS; low (PREDICTED) | Same | Same | Same, but all profile context now depends on prefetch succeeding inside 8 s |
| Migration | None for facts | Import every file entry with provenance "migrated, unknown source"; history from `fact_history`; aliases kept | None for facts; entities/aliases migrated in-store | As (b), plus prompt/behaviour change (no notebook in prompt) |
| Failure behaviour | Index drift healed by `run_file_check` | Store down → no facts at all unless last render is kept | Store down → profile facts still in prompt; observations unavailable | Store down or prefetch timeout → Zola has no durable memory that turn |
| Hermes coupling | Highest (depends on memory tool, frozen snapshot) | Medium (render must avoid the `memory` tool or own it) | Medium (files path unchanged) | Lowest for authority; still needs provider hooks |
| Fits five-knowledge-kinds model (Q4) | Poorly: files have no fields for source, validity, state | Well | Well for observations; facts still flat | Well |

### 3.1 Non-Hermes conversation layer through the same governed path

| Option | Reading context | Proposing saves | Provenance rules (DQ-9) |
|---|---|---|---|
| (a) | Must read files + index; no API exists | Only via Hermes memory tool → requires a Hermes turn | Taint/save-phrase guard lives in a Hermes `pre_tool_call` hook (`zw/guards.py:706-733`), so a non-Hermes caller bypasses it unless re-implemented |
| (b) | One Zola read API over the store | One Zola write API (propose claim/fact with source) | Enforced inside the API, independent of the caller |
| (c) | Read API over store + file reader | Facts still via memory tool (Hermes); observations via Zola API | Split: Hermes guard for facts, Zola API for observations |
| (d) | One Zola API | One Zola API | Inside the API |

**INFERENCE.** Only options with a Zola-owned API ((b), (c) for non-fact kinds, (d)) meet the 2026-11-22
requirement that a later layer uses "one interface … without a rebuild" (`PHASE11_DECISIONS.md` §Requirement
2026-11-22). Option (a) would grow a second write path or force every save through a Hermes turn.

---

## 4. Hermes coupling risks per option

| Can't be redirected without an edit | (a) | (b) | (c) | (d) |
|---|---|---|---|---|
| Core tool name `memory` reserved | Uses it | Must not expose it (or keep it as a write-through that is immediately re-rendered) | Uses it for facts | Disabled by config |
| Frozen snapshot, volatile tier, refresh only on compression | Stale-after-forget persists | Rendered file still frozen per session | Same as (a) for facts | Avoided |
| 8 s external prefetch, not configurable | Low risk | Low risk | Low risk | High dependence |
| Single external provider slot | Zola holds it | Same | Same | Same |
| `_plugin_context()` private API | Needed for consolidation in all options | | | |
| `tools.memory_tool` internals imported by forget sweep (`zm/forget.py:1897`; S98) | Yes | Removed if files retired | Yes | Removed |

---

## 5. Transaction integrity

### 5.1 Today's boundaries, locks, recovery and duplicate protection (EVIDENCE)

- **Lock order:** `provider._lock` (RLock, `zm/provider.py:52`) → `store.locked(conn)` (one RLock per connection,
  `zm/store.py:94-96, 129-135`), documented at `zm/provider.py:351-359`.
- **SQLite transactions:** `BEGIN IMMEDIATE` for fact replace (`zm/fact_index.py:160-183`), consolidation commit
  (`zm/consolidate.py:1127-1183`), forget cascade (`zm/forget.py:782-929`), lease (`zm/consolidate.py:1252-1290`).
- **Consolidation lease:** `CONSOLIDATE_LEASE_TTL_S = 60` (`zm/consolidate.py:31`), owner/expiry in `meta`, renewed and
  released (`:1252-1389`).
- **Forget vs consolidation:** forget bumps `consolidation_generation` (`zm/forget.py:586-606, 929`); the consolidator
  re-checks with `can_commit` inside its commit transaction and discards on mismatch (`zm/consolidate.py:1128-1134`;
  `zm/forget.py:615-631`).
- **Pending erasures / sanitize retry:** `_mark_pending_erasure` (`zm/forget.py:550-570`); WAL sanitize retried at turn
  start (`zm/provider.py:236-243`).
- **Duplicates:** `pending_turns` unique dedupe index + `INSERT OR IGNORE` (`zm/store.py:313-314`; `zm/pending.py:177`);
  unique active fact text (`zm/store.py:217-218`); `items.idempotency_key` in `proactive.db` (`zw/proactive_store.py:625`).
- **Ordered shutdown:** `zm/provider.py:351-382` waits for current work then releases the lease.
- **Open known issue:** KI-S51M-LOCK, forget/tool reads not serialized with consolidator transactions
  (`zola-architecture/lore/KNOWN_ISSUES.md:26`).

### 5.2 Failure cases, today

| Case | What happens today | Evidence / label |
|---|---|---|
| Serve killed (job-object kill at window close) during a memory update | Notebook file: atomic replace → old or new, never partial. Store: open transaction rolls back. If kill lands between file write and `on_memory_write`, index lags until next `run_file_check`. | `hermes:tools/memory_tool_store.py:418-422`; `zm/provider.py:244`. EVIDENCE + INFERENCE |
| Kill after reply, before background `sync_turn` ran | Turn never reaches `pending_turns` → never consolidated. Kill skips the drain (KI-S51M-CLOSE). | `hermes:agent/memory_manager.py:480-504`; `KNOWN_ISSUES.md:28`. INFERENCE |
| Kill during consolidation | Commit rolled back; pending rows still present (deleted only inside commit, `zm/consolidate.py:1181`); lease expires after 60 s; retried. | EVIDENCE |
| Two sources write at once | Memory tool: file lock. Index/pending/consolidation: RLock + `BEGIN IMMEDIATE`. Watcher and phone intake write `proactive.db`, a separate database: no cross-database transaction with `memory.db`. | EVIDENCE |
| Forget while consolidation runs | Generation guard discards the consolidation commit; tool reads not serialized (KI-S51M-LOCK). | EVIDENCE |
| Write succeeds, derived update fails | Replace failure → `_unmatched_fallback` → file check (`zm/fact_index.py:190-195, 239-254`). Cascade failure → generation bumped best-effort, pending erasure retried. Files are not rolled back if the index fails. | EVIDENCE |
| Retry of interrupted operation | Pending dedupe; unique active fact; consolidation commit atomic with pending deletion (no double episodes). | EVIDENCE |

### 5.3 What each option needs so store, files and index can't disagree (PREDICTED)

- **(a):** keep `run_file_check` as the reconciler; move `fact_history` into an authority (or accept its loss on
  rebuild); every new derived table needs a rebuild path from files, which observations cannot have.
- **(b)/(d):** one store transaction per logical write (claim + entity link + index); renderer is idempotent and
  re-run from store state after any failure; no file is ever authoritative. WATCH-403 lesson: record the outcome of
  each attempt in the same row that holds its state, so a retry sees what already happened.
- **(c):** per-kind boundaries; any operation that spans files and store (forget a person) needs a durable
  "pending cross-authority operation" row so a crash between the two halves is retried (today's
  `_record_pending_forget` pattern, `zm/forget.py:1535`).
- All options: a single serialization rule covering forget, tool reads and consolidation (closes KI-S51M-LOCK).

---

## 6. Memory interface for any conversation layer (contract only)

Requirements an interface must meet, per option. Response latency and memory-processing latency are separate; this
audit measures neither.

| Requirement | Today | (a) | (b) / (d) | (c) |
|---|---|---|---|---|
| Read context without a Hermes turn | **No.** Prefetch only inside a Brian TUI turn with permit (`zm/retrieve.py:255-264`) | Needs a new reader | Zola read API | Zola read API + file read |
| Asynchronous writes | Hermes `sync_turn` is already background (`memory_manager.py:480-504`); consolidation is quiet-timer based (`zm/consolidate.py:401-461`) | Same | API queues a proposal; processing later | Same |
| New info usable in same conversation | Via transcript only; frozen snapshot not refreshed (`system_prompt.py:612`) | Same | API read reflects committed state on next read | Mixed |
| Correction/forget reaches context already handed out | **No** for the frozen snapshot until compression (AUD-10); prefetch is per-turn so next turn is clean | Same gap | Context handles carry a version; caller must re-read after a forget event | Same gap for files |
| Memory side unavailable | Prefetch skipped silently after timeout (`memory_manager.py:428-432`); writes via tool still go to files | Same | Writes fail closed; Zola says she can't save right now (behaviour to define) | Mixed |
| Caller identity/authorization independent of provider | Brian-ness is `platform == "tui"` + empty parent + permit (`zm/forget.py:296`; `zw/turn_context.py:133-199`) — Hermes-specific | Same | API takes a caller credential + a source tag set by code, never by the caller's claim | Same as (b) for observations |

Brian's words vs outside content must still be distinguished **by Zola**, not by the caller saying so (DQ-9; see
`…_05_Observations.md` §8).

---

## 7. Findings

**P11PRE-AUD-01 [MATCH] — Fact authority and single file writer hold as locked.**
Severity —. Files are the fact authority; the index is derived; the plugin never writes files except through Hermes's
own `memory_tool` (`zm/forget.py:1886-1906`); one writer per store table (`zm/fact_index.py:48-85`,
`zm/consolidate.py:1117-1198`). Matches P6-D01/D02 (`DESIGN_DECISIONS.md:900-917`). EVIDENCE.

**P11PRE-AUD-02 [RISK] DESIGN-RISK HIGH — Hermes built-in memory is only partly redirectable without an edit.**
The `memory` tool name is reserved (`hermes:toolsets.py:24`; `hermes:agent/memory_manager.py:349-366`), the notebook
is a frozen volatile-tier block (`hermes:agent/system_prompt.py:612, 649-656`), and the built-in store loads
independently of the provider (`hermes:agent/agent_init.py:1247-1265`). Config can turn the built-in store off but not
replace it. Any option that makes a Zola store the authority must either switch the notebook off (option d) or keep
it as a rendered view that the `memory` tool must not write. EVIDENCE; option effects PREDICTED.

**P11PRE-AUD-03 [RISK] DESIGN-RISK MEDIUM — 8 s prefetch timeout is fixed, and Zola's prefetch has no deadline of its own.**
`hermes:agent/memory_manager.py:32, 427` and production `MemoryManager()` (`agent_init.py:1275`) with no config.
Zola's prefetch waits on `provider._lock` and `store.locked` (`zm/provider.py:183-190`), which consolidation and
forget also hold. A timeout skips the provider on later turns until the stuck call returns (`:420-423`). A larger
world-model query raises this risk. EVIDENCE + INFERENCE.

**P11PRE-AUD-04 [RISK] DESIGN-RISK MEDIUM — Private `_plugin_context()` used in three places.**
`zm/__init__.py:40`, `zm/provider.py:73`, `zm/consolidate.py:329`; the "sole call site" docstring (`zm/__init__.py:34`)
is inaccurate. Any observation extractor that needs a model inherits this coupling (S98). EVIDENCE.

**P11PRE-AUD-05 [GAP] DESIGN-RISK MEDIUM — Correction history lives in a store described as "rebuildable from the files".**
`fact_history` is written on replace (`zm/fact_index.py:170-176`), but the files hold only the current text and
`MEMORY_CONVENTIONS.md:37-43` says the index is always rebuildable from them. A rebuild loses all history; under
option (a) correction history has no authority. EVIDENCE.

**P11PRE-AUD-06 [GAP] NOT-BUILT MEDIUM — Facts carry no provenance.**
Hermes passes provenance metadata to `on_memory_write` (`hermes:agent/memory_provider.py:185-187`), but
`handle_memory_write` keeps only `old_text` (`zm/fact_index.py:62-84`); `facts.source` records the mechanism
(`zm/store.py:213`). Who said a fact, and from what source, is not stored. EVIDENCE.

**P11PRE-AUD-07 [RISK] DEFECT MEDIUM — Forget and tool reads are not serialized with consolidation (KI-S51M-LOCK).**
Generation guard protects episode commits (`zm/consolidate.py:1128`; `zm/forget.py:626-631`) but the known issue
remains open (`KNOWN_ISSUES.md:26`). Any new writer (observation extractor) multiplies the windows. EVIDENCE.

**P11PRE-AUD-08 [RISK] DESIGN-RISK LOW — File/index drift is healed only at the next turn start.**
Kill between the atomic file write and `on_memory_write` leaves the index stale until `run_file_check`
(`zm/provider.py:244`; `zm/fact_index.py:266`). Acceptable today; under option (a) every richer derived structure
needs its own rebuild path. Kill after reply but before background `sync_turn` drops the turn from episodes
(`hermes:agent/memory_manager.py:480-504`; KI-S51M-CLOSE). EVIDENCE + INFERENCE.

**P11PRE-AUD-09 [GAP] NOT-BUILT HIGH — No provider-independent memory interface.**
Reads happen only through Hermes prefetch inside a Brian TUI turn with a permit (`zm/retrieve.py:255-264`); writes
only through the Hermes memory tool + `on_memory_write` and `sync_turn`. Background code (P9-D01) and a later
conversation layer cannot read or propose saves without a Hermes turn. Required by the 2026-11-22 shared-memory
requirement and by direction §3 ("context … without a synthetic Hermes turn"). EVIDENCE.

**P11PRE-AUD-10 [RISK] DESIGN-RISK MEDIUM — A forgotten or corrected notebook fact stays in the frozen system prompt for the rest of the session.**
The snapshot is frozen at load (`hermes:tools/memory_tool_store.py:68-70`) and refreshed only on compression
(`hermes:agent/system_prompt.py:678-696`); `remove` updates disk and the live list only. INFERENCE from source; a test
would verify. Conflicts with "no stale context after a forget" (prompt Phase 2 item 6).

---

## 8. Android reference (labelled)

- Layered memory with an authority order — **built** in large part (digest §2.1, Master State Audit). Not proven by
  measurement. The digest's caution applies: instruction authority and evidence weighting must be separate.
- Durable Write Authority (one write door) — **built but bypassed** (21 bypasses, competing writers; digest §2.2,
  MEM01). Lesson for every option: one writer enforced by structure and tests, not convention.
- Context-assembly authority — **built** (digest takeaway 10). Relevant to DQ-8, not decided here.
- No Android precedent for a shared interface across conversation layers (INFERENCE: not in the digest).

## 9. Three-way view

| Capability | Android intent | Windows reality | Future need | Gap |
|---|---|---|---|---|
| One authority per kind | DWA, built/bypassed | Files for facts, store for episodes (AUD-01) | Observations, entities, edges need an authority | Kind-to-authority map (DQ-1) |
| Provenance on facts | Six provenance types, built | None (AUD-06) | Attribution at speech time | NOT-BUILT |
| Shared memory interface | — | None (AUD-09) | Hermes + later layer + background code | NOT-BUILT |
| Stale context after forget | Supersession filters, built-then-repaired | Frozen snapshot (AUD-10) | No stale context | DESIGN-RISK |

---

## 10. Cursor's recommendation (labelled; not a decision)

**Cursor recommends option (c) as the Phase 11 shape, with a Zola-owned memory interface from day one, and (b) as the
direction for facts once evidence supports it (S14).**

- Keep `USER.md` / `MEMORY.md` as the authority for Brian's curated profile facts in Phase 11 (no fact migration;
  avoids moving ~8 k characters of authority during a build that is mostly new kinds).
- Make the Zola store the single authority for entities, relationships, observations/claims and episodes, each with
  one writer.
- Put every new read and write behind one in-process Zola memory API that the Hermes provider calls today and that
  background code (and later a conversation layer) can call without a Hermes turn. Provenance and Brian-vs-outside
  tagging are enforced inside it.
- Move `fact_history` under an explicit authority decision (AUD-05) and persist write provenance from
  `on_memory_write` metadata (AUD-06).
- Add a cross-authority pending-operation record for forget, and one serialization rule closing KI-S51M-LOCK.

**Trade-offs.** (c) keeps Hermes coupling for facts (AUD-02, AUD-10) and leaves facts without contested states, so a
Brian statement about a *condition* (Vehicle 1's status) must be routed to observations, not the notebook; that
routing is a classification rule the build must define and test. (b)/(d) remove the stale-snapshot and coupling
risks but cost a migration, a prompt-behaviour change and full dependence on prefetch inside 8 s. (a) is cheapest now
but cannot hold observations with provenance and fails the shared-interface requirement.

## DQ-1 — Fact authority and Hermes integration (for Brian)

**Question.** Which store is the authority for each kind of knowledge, and how does Hermes's built-in memory fit?
Including: is there one Zola memory interface that Hermes uses today and a later conversation layer can use?

**Options.** (a) files stay the authority, richer derived index; (b) structured store authority, files rendered or
retired; (c) authority split by kind (files: Brian's profile facts; store: entities, relationships, observations,
episodes); (d) store authority with Hermes built-in memory switched off by config.

**Evidence.** AUD-01 to AUD-10 above; scope §5 Q1; `PHASE11_DECISIONS.md` 2026-11-22 requirement.

**Cursor's recommendation.** (c) plus a Zola-owned interface; revisit (b) for facts with evidence. Cost: moderate
(new store tables, one API module, renderer not needed); Hermes stays unedited.
