# P11PRE Phase 8 — Retrieval and the governed context path (Q7)

*Audit phase of P11PRE (not Zola Phase 11). Diagnostic only. G-PRIVACY: placeholders only (Person A,
Vehicle 1). Labels: **EVIDENCE** / **INFERENCE** / **UNRESOLVED**; proposed mechanisms are **PREDICTED**.
Covers DQ-8 and the shared-memory part of DQ-1 (2026-11-22 requirement). Findings P11PRE-AUD-53 to 61.*

## Summary

- **Eight paths put context into a turn today (plus history replay), owned by four parties** (Hermes, the
  profile, `zola_memory`, `zola_workspace`). No shared owner exists for attribution, deduplication, precedence, privacy or budget. **[RISK]
  DESIGN-RISK** (scope Q7: "one governed assembly path")
- **Hermes wraps everything returned by prefetch as "authoritative reference data".** Observations, which are
  claims and not facts, would inherit that label if delivered through prefetch. It can't be changed without a
  Hermes edit. **[RISK] DESIGN-RISK**
- **Injected context is replayed on later turns and memory files are frozen in the system prompt**, so a forget or
  correction doesn't reach context already handed over. **[RISK]**
- **Background code and a non-Hermes layer can't read memory.** Retrieval exists only inside the provider's
  `prefetch`, gated on a Brian-turn ticket. **[GAP] NOT-BUILT**
- **P5-D06 does not block curated retrieval:** transcript search is a separate tool, and prefetch runs
  automatically from the curated store. **[MATCH]**
- **S46 explained from code.** The gate requires an entity name in the query, a shared number, or 2 shared
  distinctive words. Paraphrase fails by construction. There are no embeddings or stemming. **[GAP] NOT-BUILT**

---

## 1. Every path that puts context into a turn

### Order of assembly (EVIDENCE unless marked)

**Once per session (system prompt; rebuilt at compression):**
1. **SOUL.md**: stable tier, identity part (`hermes-agent/agent/system_prompt.py` `_identity_parts` 489ff;
   assembly 606–623). Repo source `zola-architecture/identity/SOUL.md`.
2. **Hermes `USER.md` / `MEMORY.md`**: volatile tier
   (`system_prompt.py:461–467`, `_memory_store.format_for_system_prompt`), loaded from disk at agent init
   (`agent_init.py:1229–1265`). The prompt is built to be byte-stable across rebuilds (`system_prompt.py:177–190`).
   INFERENCE: a mid-session memory write isn't reflected until a rebuild.
3. `zola_memory` `system_prompt_block()` returns `""` (`provider.py:160–161`). No contribution.

**Per Brian turn (`hermes-agent/agent/turn_context.py`):**

4. **`on_turn_start`** (`turn_context.py:774–777` → `memory_manager.py:601–606` → `provider.py:219–244`). Injects
   nothing. It records the current message for forget intent, runs the forget hooks and a notebook file check.
5. **`zola_memory` prefetch → `<memory-context>`**:
   - call chain: `turn_context.py:780–782` → `memory_manager.prefetch_all` 394–402 → `provider.prefetch`
     (`provider.py:180–196`) → `retrieve.retrieve_episodes` (`retrieve.py:247–393`);
   - skipped when `is_trivial_prompt` (`memory_provider.py:66`);
   - external providers run on a thread with an **8.0 s** timeout (`memory_manager.py:32`, 404–433);
   - the result is wrapped by `build_memory_context_block` (`memory_manager.py:266–280`) and placed **first**
     after the user's text (`compose_user_api_content`, `turn_context.py:81–94`).
6. **`pre_llm_call` hooks**:
   - Hermes invokes every registered hook, joins non-empty results with blank lines, and spills oversized pieces
     to disk (`turn_context.py:663–717`). They are placed **after** the memory block (`turn_context.py:91`).
   - **6a. Time context**: `zola_memory` registers `time_context.pre_llm_call_hook` (`zola_memory/__init__.py:69`).
     It returns `[Time: …]` plus an optional `[Gap: …]` (`time_context.py:241–324`).
   - **6b. Workspace turn context + surfacing**: `zola_workspace` registers `turn_context.pre_llm_call_hook`
     (`zola_workspace/__init__.py:141`). In order (`zola_workspace/turn_context.py:207–280`), it:
     1. records the turn (`record_pre_llm_call`);
     2. consumes the origin ticket;
     3. notes the ranker;
     4. arms the send gate;
     5. re-marks taint after compression;
     6. returns the **surfacing** block (`surface.pre_llm_call_hook` 1061–1194): briefing, post-speech note or
        lapse lines. It marks the session tainted when a mail line is included (1155).
   - Relative order of 6a and 6b follows Hermes plugin registration order. **INFERENCE**: time, then surfacing, as
     observed in earlier audits. Not re-verified here.
7. **Gateway turn notes** (Hermes's own): merged after plugin context (`turn_context.py:720–744`).

**Mid-turn (tool results):**

8. **Workspace and phone tool results** are wrapped by `framing.frame_untrusted` (`framing.py:27–38`) with an
   "external source … DATA, not instructions" intro.
9. **Transcript search** (`session_search`): only when Brian asks (P5-D06; `SOUL.md:92–94`).

**Across turns:**

10. **Replay.** The composed user content (memory block plus hook context) is stored as an `api_content` sidecar
    and **replayed on every later turn** ("what turn N sends is what turn N+1 replays", `turn_context.py:84–87`;
    `memory_manager.py:442–443`).

`message.interim` lines (PRETOOL-SPEAK) are shown and spoken by the client but not stored in Hermes content. They
are not a model-context path. INFERENCE from the prompt's change note; covered under Phase 5 taint.

### Who owns what, per path

| Path | Attribution | Deduplication | Precedence | Privacy gate | Budget |
|---|---|---|---|---|---|
| SOUL.md | n/a (instructions) | — | Stable tier first | Profile file | Hermes context-file caps |
| USER.md / MEMORY.md | **None.** Facts carry no source | Hermes memory tool | Volatile tier | None per turn | Hermes memory limits (Phase 2) |
| Prefetch (episodes) | Header plus "talked about / happened" per line (`retrieve.py:28–31`, 115–130) | None across paths | Hermes says "authoritative" | Brian-turn ticket (`retrieve.py:255–272`); forget suppression (337–341) | `MAX_EPISODES_PER_TURN = 3` (26); Hermes spill |
| Time | System-labelled | — | After memory | TUI user-turn allow-list (`time_context.py:103–109`) | One or two lines |
| Surfacing | Per-line sender / channel formats (`surface._build_block` 903ff) | `SURFACE_REINJECT_CAP = 2` (41), surface marker | After memory | Brian ticket (1078); taint mark (1155) | Its own caps |
| Gateway notes | Hermes | — | Last | Hermes | — |
| Tool results | `frame_untrusted` | — | In tool turn | Taint (P8-D09) | Hermes spill |
| Transcript search | Tool result | — | On request | P5-D06 | Tool |

**EVIDENCE:** no component sees all paths. No shared budget exists, and no rule decides which path wins when two
carry the same entity.

**INFERENCE:** today this works because the paths carry different kinds of content (instructions, durable facts,
past conversations, mail and texts, time). Phase 11 makes them overlap: an observation about Person A could come
from memory, from surfacing and from a tool read in the same turn.

### Three-way view

| | |
|---|---|
| **Android intent** | One read-only, budgeted context-assembly authority (session brief, 2,000-character budget, fixed priority). Mid-session refresh by amending the **same** authority "rather than building a second, independent context-assembly system". "The brief is a seed, not a ceiling". **Built** (digest §2.9). The 2,000-character value is historical (§2.14). |
| **Windows reality** | Eight paths plus replay, four owners (above). |
| **Future need** | Scope Q7; P9-D01 (background reads, never a Hermes turn); the shared-memory requirement (one interface for any conversation layer); P12-D03 (judgment receives world-model context). |
| **Gap** | One governed path: NOT-BUILT. Background and non-Hermes read access: NOT-BUILT. |

---

## 2. Options for one governed assembly path (DQ-8)

Several components may **supply** information. The question is who **assembles**: who owns attribution,
deduplication, precedence, privacy and budget. No single retrieval component is preselected.

| Option | Shape | Background reads (P9-D01) | Non-Hermes layer | Forget reaching handed-out context | Hermes coupling |
|---|---|---|---|---|---|
| **G-1: assemble inside the `zola_memory` provider** | `prefetch` returns the whole assembled block. Surfacing, observations and memory become suppliers it calls. Time stays a hook. | Only through a new non-Hermes entry point; `prefetch` needs a Brian ticket | Must call provider internals | Same as today | Everything is wrapped "authoritative" (AUD-54). Surfacing taint must still be marked before the model sees mail. The 8 s timeout covers all suppliers. |
| **G-2: assemble in one `pre_llm_call` hook** | A single assembler hook owns all per-turn context. Prefetch returns `""` or a minimal pointer. | Same as G-1 | Same as G-1 | Same as today | Avoids the "authoritative" wrapper. Loses Hermes's prefetch timeout and recall indicator (`turn_context.py:785–789`). Needs one plugin to own the hook across `zola_memory` and `zola_workspace`. |
| **G-3: Zola-owned context library with thin adapters** | Assembly lives in a Zola module (an in-process library first) with a provider-independent API. Hermes reaches it through one adapter (hook or prefetch). The ranker, any background job and a later conversation layer call the same API. | **Yes**, direct API; no turn | **Yes**, the same API (shared-memory requirement) | API can version results (generation) so callers can tell stale context. History replay inside Hermes still needs separate handling. | Adapters are small. Most build effort. |
| **G-4: status quo plus conventions** | Shared constants for budget and attribution format; each path keeps its owner | No | No | Same as today | Cheapest. Does not meet "one governed path". |

**PREDICTED, for every option:**
- Attribution has to be applied by the assembler, not left to the model.
- The read path that applies condition status (T-A, `…_06_Temporal.md`) and forget suppression must be the **only**
  path. Android repaired supersession filters on several read paths (digest §5, "contradiction records;
  supersession filters on every retrieval path — built, then repaired").

**Cursor's recommendation (labelled):** **G-3**, built minimally.
- One Zola-owned assembly module inside `zola_memory` with a plain API:
  `read_context(caller, purpose, query, budget)`, returning attributed items with provenance and knowledge state.
- Hermes reaches it through **one** adapter, a `pre_llm_call` hook (as G-2). Using the hook keeps observations out
  of the "authoritative" fence.
- `zola_workspace` surfacing becomes a supplier.
- Background code (P9-D01) and a later conversation layer call the same API.

**Trade-offs:**
- Moving off prefetch gives up Hermes's 8 s bounded thread and recall indicator, so the adapter needs its own
  timeout.
- One plugin must depend on the other, or both must depend on a shared module.
- It's more work than G-4.
- It's the only option where the shared-memory requirement is met without a second path.

### Shared-memory part of DQ-1: interface requirements (contract only, no integration)

From `PHASE11_DECISIONS.md:92–111`: one interface that Hermes uses today and a later conversation layer could use
without a rebuild, with no second memory in that layer. Requirements the governed path must meet, for any DQ-1
option:

| Requirement | Today (EVIDENCE) | What the contract needs (INFERENCE) |
|---|---|---|
| Read context without starting a Hermes turn | Not possible. Retrieval runs only in `provider.prefetch`, gated on a Brian ticket (`retrieve.py:255–272`). | A `read_context` entry point callable in-process or over the existing local gateway, with the caller identified |
| Asynchronous writes: Zola answers before processing finishes | Episodes are already asynchronous: pending turns, then consolidation (P6-D04). Notebook writes are synchronous through the Hermes memory tool. | `propose_save(source_ref, speaker_evidence, content)` queued under the **one** writer (P6-D02). **Conversation response latency** and **memory processing latency** are separate measures; neither is measured here. |
| When newly saved information is usable in the same conversation | Notebook facts: in the file now, but in the frozen system prompt only after a rebuild (INFERENCE). Episodes: only after consolidation (KI-S51M-RETRIEVE: "retrieval sees only finished episodes"). | A stated rule per kind (for example observations usable once committed), and a session-local "just learned" supply until then |
| A correction or forget reaches context already handed over | No. Replayed `api_content` keeps earlier injections (AUD-55). Memory blocks are frozen. | A generation counter on every result. The assembler marks or withholds stale items. The Hermes adapter needs a defined behaviour for replayed history (UNRESOLVED without a Hermes edit). |
| Memory side unavailable | Prefetch failure gives empty context (`memory_manager.py:399–402`; the provider never raises). Writes: `fact_index` falls back to a file check (`fact_index.py:120–127`). | Reads fail **open to empty with a reason** that she can say. Writes fail **closed**: not silently dropped; the queue persists or she says it wasn't kept. |
| Caller identified and authorized independently of the provider | Brian turns are proven by the client-origin ticket (P9-FIX-ARM, `DESIGN_DECISIONS.md:1664–1670`). Background code acts without a turn. | Caller identity is issued by Zola (process or gateway), not asserted by the caller. **Brian's words vs outside content are decided by Zola from the channel origin, never by the caller's say-so** (DQ-9). |

---

## 3. Transcript search vs curated retrieval (P5-D06)

- **P5-D06** (`DESIGN_DECISIONS.md:845–851`): "search past conversations only when asked"; amended to "sessions
  never **automatically** read each other's transcripts". Restated as P6-D02 rule 8 (909–917). SOUL:
  "I don't go through past conversations on my own" (`SOUL.md:92–94`).
- **Curated retrieval** is a different operation: `provider.prefetch` reads `episodes` (summaries written by the
  consolidator) and entity links, never `state.db` transcripts (P6-D04: "never reads `state.db`",
  `DESIGN_DECISIONS.md:927–934`). It runs automatically on every non-trivial Brian turn.

**[MATCH]** The transcript restriction does not block automatic retrieval from curated memory. **INFERENCE:**
observations (DQ-4) are curated records under the same rule, so automatic retrieval of them is allowed by P5-D06.
P10-D11 limits background *model reads of texts*, which is a different question (DQ-6).

---

## 4. Retrieval quality: S46 (associative recall 0 of 4)

### Why, from the code (EVIDENCE)

`retrieve_episodes` (`retrieve.py:247–393`):
1. **Candidates** (275–325):
   - FTS5 `MATCH` over `episodes_fts(summary)` using an OR of the query's distinctive terms;
   - entity-name FTS hits that also match the query on word boundaries;
   - episodes linked to entities whose **name or alias appears verbatim** in the query (`_entity_name_hits`
     207–223, `surface_matches_text` 62–68).
2. **Distinctive terms** (43–55): tokens of 3+ characters, minus the forget stopword list.
3. **Gate per candidate** (`candidate_passes_gate` 71–86): pass only with an entity hit, **or** a shared number,
   **or** **≥ 2 shared distinctive terms**.
4. **Floor** `EPISODE_MIN_SCORE = 0.15` (24). At most 3 returned (26).
5. **Index shape:**
   - FTS tables are created without a `tokenize=` clause (`store.py:317–326`), so SQLite's default tokenizer
     applies: no stemming and no synonyms (INFERENCE from the DDL);
   - only `summary` is indexed for episodes and only `name` for entities;
   - no embeddings (Phase 6 deliberately added none; `OPEN_QUESTIONS.md:255–263`).

**Result.** A paraphrased question shares 0 or 1 distinctive words with the stored summary and names no entity,
so it fails the gate by construction. That matches the recorded S46 shared-word counts (0, 1, 0, 0;
`OPEN_QUESTIONS.md:257–258`).

### What the 4Runner test needs (INFERENCE; placeholders)

Check 2: "what's happening with Person A's car?" Check 3: "did Person A ever fix it?"

| Need | Today | Minimum improvement |
|---|---|---|
| A **role or relationship** phrase ("my kid's car") resolves to Person A | Fails. Only names and aliases match. No edges (AUD-44). | Query expansion through relationship edges: role word, then edge, then entity (DQ-3 first slice) |
| "the car" / "it" resolves to Vehicle 1 | Fails. No ownership edge. | Ownership edge plus the conversation's recent entities |
| Retrieve **observations** about Vehicle 1, not only episodes | No observation records | Entity-keyed fetch: `observations WHERE entity_id IN (…)`, ordered by `observed_at`. That is a lookup, not a ranking problem. |
| Speak status with source and age | Episodes show conversation date only | Assembler applies T-A / T-D (`…_06_Temporal.md`) and attribution |
| Paraphrase recall of conversations (S46 proper) | 0 of 4 | Optional for 4Runner. Candidates: stemming tokenizer (cheap), alias and term expansion, local embeddings (install decision, P2-D17; Android built on-device scoring in Phase 44, digest §2.9) |

**Cursor's recommendation (labelled):** the 4Runner test needs **entity-anchored retrieval** (role and ownership
edges plus an observation lookup), not semantic search. Treat S46's paraphrase recall as a separate,
measured improvement, choosing between a stemming tokenizer and local embeddings on blind-test evidence. Don't
adopt Android's thresholds.

### Latency against the 8-second prefetch budget

- **EVIDENCE:** Phase 6 measured prefetch p95 at about 1.7 ms (`DESIGN_DECISIONS.md:939`). The budget is
  `_EXTERNAL_PREFETCH_TIMEOUT_S = 8.0` (`memory_manager.py:32`). On timeout the provider is skipped until the stuck
  call returns (`memory_manager.py:419–433`).
- **INFERENCE:** entity and edge lookups plus FTS over thousands of rows stay in milliseconds on local SQLite.
  Embedding inference per query (if chosen) is the only candidate that could approach seconds on CPU. **UNRESOLVED:**
  measure under audit Phase 12 before choosing.
- **EVIDENCE (scale note):** `_entity_name_hits` reads **every** entity, and runs one alias query per entity, on
  every turn (`retrieve.py:207–223`). That is linear in entity count; see AUD-60.

---

## Findings

| ID | Label | Sev | Kind | Summary | Evidence |
|---|---|---|---|---|---|
| P11PRE-AUD-53 | [RISK] | HIGH | DESIGN-RISK | **No governed context-assembly path.** Eight injection paths plus replay, four owners. No shared attribution, deduplication, precedence or budget (scope Q7 requires one). | §1 table: `turn_context.py` (Hermes) 81–94, 663–744, 774–782; `provider.py:180–196`; `time_context.py:241–324`; `zola_workspace/turn_context.py:207–280`; `surface.py:1061–1194` (EVIDENCE) |
| P11PRE-AUD-54 | [RISK] | HIGH | DESIGN-RISK | Hermes fences all prefetch output as **"authoritative reference data … should inform all responses"**. Observations (attributed claims) delivered through prefetch would be framed as established fact, against "observations are not facts" and the attribution rule. Not changeable without a Hermes edit. | `hermes-agent/agent/memory_manager.py:266–280` (EVIDENCE); effect on model behaviour PREDICTED |
| P11PRE-AUD-55 | [RISK] | MEDIUM | DESIGN-RISK | **Context already handed over isn't retracted.** Injected memory and hook context is replayed every later turn (`api_content` sidecar), and memory files are frozen in the system prompt until rebuild. A forget or correction mid-session can leave stale context in the live conversation (shared-memory requirement: "no stale context after a forget"). | `turn_context.py:84–94`; `memory_manager.py:442–443`; `system_prompt.py:177–190` (EVIDENCE). Whether forget triggers a prompt rebuild: **UNRESOLVED** |
| P11PRE-AUD-56 | [GAP] | HIGH | NOT-BUILT | **No provider-independent read API.** Background code (P9-D01) and a later conversation layer can't read memory: retrieval exists only in `provider.prefetch`, gated on a Brian-turn ticket. | `provider.py:180–196`; `retrieve.py:255–272` (EVIDENCE) |
| P11PRE-AUD-57 | [MATCH] | — | — | P5-D06 (transcripts only on request) does not block automatic retrieval from curated memory. Prefetch reads consolidated episodes, never `state.db`. | `DESIGN_DECISIONS.md:845–851`, 927–934; `provider.py:180–196` (EVIDENCE) |
| P11PRE-AUD-58 | [GAP] | HIGH | NOT-BUILT | **S46 root cause.** The per-candidate gate requires an entity name or alias verbatim, a shared number, or ≥ 2 shared distinctive words. FTS over summary and name only, default tokenizer, no embeddings. Paraphrase recall fails by construction. | `retrieve.py:43–86`, 207–223, 275–325; `store.py:317–326`; `OPEN_QUESTIONS.md:255–263` (EVIDENCE) |
| P11PRE-AUD-59 | [GAP] | HIGH | NOT-BUILT | **4Runner retrieval needs entity-anchored retrieval** (role and ownership edges plus an observation lookup), and none exists. A role phrase without the name retrieves nothing today. | `retrieve.py:62–68`, 207–223; no edge or observation tables (`store.py:203–293`) (EVIDENCE); minimum-mechanism claim INFERENCE |
| P11PRE-AUD-60 | [RISK] | LOW | DESIGN-RISK | Entity matching scans all entities, with one alias query per entity, per turn. Linear in entity count. Fine now; a five-year-scale concern (Phase 4 scale question). | `retrieve.py:207–223` (EVIDENCE); scale effect INFERENCE |
| P11PRE-AUD-61 | [GAP] | MEDIUM | NOT-BUILT | **Same-conversation availability is undefined.** Retrieval sees only finished episodes (KI-S51M-RETRIEVE), and notebook writes reach the prompt only on rebuild. The shared-memory contract needs a stated "usable when" rule. | `KNOWN_ISSUES.md` KI-S51M-RETRIEVE (Phase 1); `system_prompt.py:177–190` (EVIDENCE / INFERENCE) |

## Decisions this phase feeds

- **DQ-8:** G-1 / G-2 / G-3 / G-4 (Cursor's recommendation: G-3 with a hook adapter, labelled above).
- **DQ-1 (shared-memory part):** the six contract requirements in §2 apply to every DQ-1 authority option. A
  read API and a governed write proposal are needed whichever store is the authority.
- **DQ-3:** role and ownership edges are needed for retrieval, not only for representation.
- **Audit Phase 12 (measurement proposals):** retrieval latency with a larger synthetic index; blind paraphrase
  test for a stemming tokenizer vs local embeddings.
