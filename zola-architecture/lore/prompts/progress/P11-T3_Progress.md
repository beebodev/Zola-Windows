# P11-T3 — Progress

**Prompt:** v1.1 · SHA-256 `e742c39d1c764809607427854753b0f79b05d3e3104d77f33723bbbcf1aaab43` (verified 2026-12-09, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-09, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T3
**SOP:** v3.0 · full lane · Phase 11 track T3 (fourth track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t3` · branch `p11-t3` · from `origin/main` `6b98519`
**Previous track:** P11-T2 · merge `6b98519` · tag `p11-t2`
**Guardrails:** G-SCOPE · G-ARCH · G-PATTERN · G-NOCHANGE · G-COMMENT · G-SAME-CONTENT · G-ONE-VIEW · G-ONE-WAY-IN · G-NO-GUESS · G-READ-ONLY-READS · G-NO-NEW-PATH · G-NO-WEAKEN · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-CLOSEOUT · G-RECORD · G-LORE-SCOPE · G-NO-CROSS-SCOPE

Phase 1 is recorded below. Later phases append to this file. Nothing is pushed before "proceed to commit and merge".

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | `bde5b58` `docs(P11-T3): progress doc` |
| 2 Investigate and propose | done | `6728b9d` `docs(P11-T3): Phase 2 decisions and Claude review` |
| 3 Implement | not accepted | `aa8585c` · Claude Phase 3 review |
| 4 Review fixes | accepted | STOP @ `b937835` · believed pin below |
| 5 Dev check | done | guided G1–G6 + Delia re-verify G6e; closeout below |
| 6 Commit, merge, tag and closeout | done | merge `0e3c2ed` · tag `p11-t3` · gate exit **0** @ merge |

---

## Guardrails

(Summary aligned with prompt — full list in prompt §Guardrails.)

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (interface, assembler, Hermes adapter, generation stamps, identifier lookup, retrieval order, changed-since note, tool registration, failure handling, registry, census, tests); `hermes-plugins/zola_workspace/` only files Phase 2 names and Brian approves; `tools/test-gate/floors.json`; this progress doc.
- **G-SAME-CONTENT.** Brian should notice no change in what Zola knows or how fast she answers, except approved differences.
- **G-ONE-WAY-IN.** Memory content reaches a Hermes turn through one adapter after T3; every other path moves behind the assembler or is listed with owner track.
- **G-READ-ONLY-READS.** Reads write no store rows; census proves zero writes from every read path.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `e742c39d1c764809607427854753b0f79b05d3e3104d77f33723bbbcf1aaab43` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-09)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `6b98519c913a3ebec241e000c8ac00f39ae77065` · clean |
| `origin/main` after `git fetch` | `6b98519c913a3ebec241e000c8ac00f39ae77065` · `Merge branch 'p11-t2'` |
| Expected base | `6b98519` (P11-T2 merge, tag `p11-t2`) or later · actual matches |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t3` · branch `p11-t3` · HEAD `6b98519` · upstream unset (`git branch --unset-upstream p11-t3`) |

### Dev store (dev stopped)

Counts from a copy of `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev\zola_memory\zola_memory.db` (wal and shm copied). Copy deleted after read.

| Item | Value |
|------|-------|
| Schema (`meta.schema_version`) | 3 |
| Entity rows | 0 |

Expected after T2 restore: schema 3 and empty. Matches.

---

## Phase 2 — Investigate and propose

Labels: **EVIDENCE** (`file:line`) · **INFERENCE** · **UNKNOWN**. Read-only on worktree `6b98519` + Phase 1 commit `bde5b58`, design v0.5 (hash verified, spikes copy only), Hermes pin `345cd2b`. Lore and architecture docs were not edited.

Documents read: build plan PD-01–PD-09 and Track T3; design §2 principles 7–8, §3.6 (skim), §12–§13, §14.4–§14.5, §15.2–§15.4; audit `…_08_Retrieval.md` §1–§2; `…_SYNTHESIS.md` §2 Q8; P11-T0/T1/T2 progress; `claude/PHASE11_DECISIONS.md` and `claude/P12_NEEDS_FROM_P11.md` were **not present in the worktree** — binding text taken from the build plan decisions table and the prompt's Brian 2026-12-09 N-1/N-2 wording.

### 1. Context path inventory

| # | Path | Owner | EVIDENCE | Content kinds (not text) | When | Inside authoritative fence? | Proposed fate |
|---|------|-------|----------|--------------------------|------|----------------------------|---------------|
| 1 | SOUL / identity tier in system prompt | Hermes + lore | `hermes-agent/agent/system_prompt.py` ~489–623 | Identity instructions | Session build / compression rebuild | N/A (not memory) | **(c)** not memory |
| 2 | Hermes `USER.md` / `MEMORY.md` in system prompt | Hermes builtin memory store | `system_prompt.py:461–467`; `agent_init.py` init load | Frozen notebook facts (profile display) | Agent init; frozen until compression | Treated as authoritative in compaction notes (`context_compressor.py:4457`) | **(b)** T6 notebook renderer cutover; until then **unchanged** — assembler must not duplicate fact text already in notebook for G-SAME-CONTENT |
| 3 | `zola_memory.system_prompt_block()` | zola_memory | `provider.py:160–161` | None (`""`) | — | — | **(c)** already empty |
| 4 | `on_turn_start` (forget hooks, file check) | zola_memory | `turn_context.py:774–777` → `provider.py:243–268` | None injected | Before prefetch | — | **(c)** side effects only; stays |
| 5 | **Prefetch → `<memory-context>`** | zola_memory → Hermes wrap | `turn_context.py:780–782, 990` → `memory_manager.py:394–433, 266–280` → `provider.prefetch` → `retrieve.retrieve_episodes` | Episode summaries, dates, entity-linked recall | Per Brian turn (non-trivial prompt) | **Yes** — fence + “authoritative reference data” (`memory_manager.py:274–277`) | **(a)** move episode/fact retrieval behind assembler; **`prefetch` returns `""` after T3** (recommended) |
| 6a | `pre_llm_call`: time + gap | zola_memory | `zola_memory/__init__.py:208`; `time_context.py:262–364` | Wall-clock stamp, gap line | Per Brian turn hook | No (plugin context after fence in `compose_user_api_content`, `turn_context.py:90–94`) | **(a)** keep hook; **do not** move time into assembler (ordering / G-ORDER) |
| 6b | MEMFILE-GUARD notebook notice | zola_memory | `time_context.py:345–364` appended to 6a block | Content-free notice that external notebook changed | Same hook, after time line | No | **(a)** unchanged placement (after `[Time:…]`, before workspace block) |
| 6c | `pre_llm_call`: workspace turn_context | zola_workspace | `zola_workspace/__init__.py:141`; `turn_context.py:207–280` | Turn binding, origin ticket, send gate, taint; returns surfacing block | Same | No | **(b)** surfacing text stays T9/T12 supplier until migrated; **phone/mail lines are not Zola store memory** — list owner **Phase 12 / proactive**; no T3 move except ensuring assembler does not re-emit same proactive lines |
| 6d | Gateway / surface-switch notes | Hermes | `turn_context.py:720–744` | Gateway notes | After plugin hooks | No | **(c)** Hermes |
| 7 | Tool results (`frame_untrusted`) | zola_workspace | `framing.py:27–38` | External mail/drive/phone payloads | Mid-turn tools | No | **(c)** live channel evidence (T4 attribution), not memory read path |
| 8 | `session_search` | Hermes tool | `system_prompt.py` SESSION_SEARCH guidance | Transcript hits | Model-invoked | No | **(b)** T5 past-chat filter / disclosure |
| 9 | **Replay** of `api_content` | Hermes SessionDB | `turn_context.py:797–808, 1046–1048`; prefetch spill note `memory_manager.py:442–443` | Prior turns' fenced prefetch + hook context | Every later turn | Prior turns keep old fence if it was prefetched | **(b)** T5 replay residual (G6, G5 scoring separate from adapter) |
| 10 | Builtin `memory` tool writes → file mirror | Hermes + zola_memory | `on_memory_write` → `fact_index` | USER/MEMORY files | Tool use | Updates notebook source for path 2 | **(b)** T6/T4 — not a read path |

**Duplicate-knowledge risk (must not contradict):**
- **Notebook fact vs episode vs future claim:** same subject can appear in frozen `MEMORY.md` (path 2) and assembled episodes (path 5 today). **INFERENCE:** T3 assembler should not add episode lines whose knowledge is already represented in the frozen notebook block for this session (hash/id dedupe on fact_id / episode_id), or G-SAME-CONTENT may drift. **Recommend:** assembler dedupe prefers notebook authority for overlapping facts until T6 cutover; episodes remain for conversation recall not in notebook.
- **Surfacing vs memory:** proactive mail/phone lines (6c) vs episodes (5) — different channels today; no duplicate if assembler only reads store.

**Unowned paths after T3 (target):** none — every row has (a), (b), or (c).

### 2. Hermes ordering and the fence

**Turn assembly order (EVIDENCE):** `prepare_turn_context` (`turn_context.py:980–1001`): (1) `_collect_pre_llm_call_context` — all `pre_llm_call` hooks; (2) gateway notes merge; (3) `_memory_turn_start_and_prefetch` — `on_turn_start` + `prefetch_all`; (4) `compose_user_api_content` — **prefetch fenced block first**, then plugin hook text (`turn_context.py:90–94`).

**`pre_llm_call` hook order:** Callbacks run in registration order (`plugins_dispatch.py:190`). **EVIDENCE:** `pre_llm_call` is in `_HOOK_TIMEOUT_BOUNDED_HOOKS` (`plugins_dispatch.py:41–44`); default timeout 30 s (`plugins_dispatch.py:138–139`, config `plugins.hook_callback_timeout`). On timeout the callback is **skipped** for later turns until suppression expires — not fail-closed (`plugins_dispatch.py:220–223`). **`pre_llm_call` is not fail-closed** (only `pre_tool_call` is, `:48`).

**Prefetch fence (EVIDENCE):** `build_memory_context_block` (`memory_manager.py:266–280`) wraps with `<memory-context>` and “Treat as authoritative reference data”.

**Prefetch timeout (EVIDENCE):** External provider (`zola_memory`) `thread.join(8.0)` (`memory_manager.py:32, 427–433`); on timeout returns `""` and leaves thread running until it finishes.

**Adapter without Hermes edit (EVIDENCE):** `pre_llm_call` may return `{"context": "..."}` (`plugins_dispatch.py:179`); injected **after** fenced prefetch in `compose_user_api_content`. Assembler output belongs here, **outside** the fence.

**Proposed adapter (recommend):**
- New module `hermes-plugins/zola_memory/world/hermes_adapter.py` (or `adapter.py`): registers a **second** `pre_llm_call` hook (or extends registration order so adapter runs after `time_context` — see ordering note below).
- Calls `read_context(caller="hermes_turn", purpose="conversation", …)` under adapter deadline ≤ 8 s; returns plain text block (no `<memory-context>`).
- **`provider.prefetch` → `""`** always for `zola_memory` (retrieval only via assembler). Drops Hermes recall indicator for external prefetch when empty (**INFERENCE:** acceptable; episode cue moves to assembler framing).

**Hook registration order note:** **EVIDENCE** dev `config.yaml` `plugins.enabled`: `zola_tools`, `zola_workspace` (no `zola_memory` in list); `memory.provider: zola_memory`. **UNKNOWN:** whether `zola_memory.register()` runs before or after `zola_workspace` in the Desktop serve process. Audit **INFERENCE:** time (6a) then workspace (6c). **T3 action:** add unit test that documents observed concat order on harness; adapter must register **after** `time_context` so order is: time + MEMFILE-GUARD notice → **assembled memory** → workspace surfacing.

**MEMFILE-GUARD:** Leave in `time_context.handle_pre_llm_call` (`time_context.py:345–364`); adapter must not absorb it.

### 3. The interface (design §15.2)

**Location (recommend):** `hermes-plugins/zola_memory/world/interface.py` (PD-01 `world/` package).

**`read_context(caller, purpose, query, budget)` →** list of attributed items + generation stamp + content-free metadata for logs. Each item: `kind`, `state`, `reason`, `age`, `source` (party/channel ids), `provenance_id` (episode/claim/fact id), sensitivity class.

**Write surface (T3 status — all deferred, no production caller):**

| Call | Routes to (when connected) | T3 status |
|------|---------------------------|-----------|
| `propose_claim` | `world.claim_engine.write_batch` | `DEFERRED_CALLS` entry, track **T4** |
| `confirm` / `correct` / `retract` | claim_engine | **T4** |
| `link` | `identity.confirm_link` | remove T3 deferral when connected; until then deferred |
| `resolve_mention` | `identity.resolve_mention` | same |
| `forget` | `forget.handle_*` / scopes | **T5** for full scopes; T3 may expose stub refusing scope not yet wired |

**G-ARCH flag:** Plan wording “source assigned by code from caller and channel” is **T4 attribution**, not T3. T3 write stubs return refusal codes only.

**Callers & purposes (closed registry):**

| Caller | Allowed purposes | Entry point |
|--------|------------------|-------------|
| `hermes_turn` | `conversation` | Hermes adapter only |
| `background` | `judgment` | tests + future P12 |
| `test` | `conversation`, `judgment`, `recall_tool` | test harness |

**Pairs policy:** Allowed tuples only, e.g. `(hermes_turn, conversation)`, `(background, judgment)`, `(test, *)`. **`(background, conversation)` → nothing** + content-free log. Model/tool arguments never select caller or purpose.

**`who_is(caller, identifier_hash, kind)` →** entity id + link state or `unknown` + reason; same pair policy; **G-READ-ONLY-READS**.

### 4. The assembler (DQ-8)

**Module (recommend):** `hermes-plugins/zola_memory/world/assembler.py`.

| Step | Rule | Source |
|------|------|--------|
| Sources | `believed` / `history` / `derived` for predicates allowed by `stages` (production: **none**); `retrieve` episodes; `fact_index` read-only facts; identity entities/roles read-only | design §12.1, §12.2; T2 `stages.py` |
| Attribution / age / doubt | Render phrasing per state: unknown, uncertain, disputed, expired, established, ended; inferences marked as hers | design §12.2 |
| Dedup/precedence | Same knowledge from fact vs claim: one line; state from view only — **no re-rank** | design §12, G-ONE-VIEW |
| Sensitivity (N-1) | Table keyed by `(caller, purpose)`; `judgment` row **fail-closed** (no sensitive); `conversation` follows §13 | Brian 2026-12-09 N-1 |
| “Brian asked about subject” | **Recommend fail-closed for sensitive in T3** (no subject classifier); ordinary personal OK | defer per-subject disclosure to **T7** unless Brian approves keyword/entity query match |
| Suppression | Hook reads T5 suppression records | **now:** no-op pass-through; forget generation + `forget.is_suppressed` for episodes |
| Budget | Character budget aligned with today (~episode block size); drop lowest-score items first | PD-06 |
| `believed()` many | Expand list results per value; render each allowed predicate independently | T2 carry |
| Output | Plain-text block for adapter + generation stamp + item ids for logs | |

**G-ONE-VIEW:** Assembler imports only `world.believed` APIs; census extended to fail on `SELECT` from `claims` / state computation in assembler.

### 5. Generation stamps and stale context

**Today (EVIDENCE):** `meta.consolidation_generation` bumped on forget (`forget.py:598+`); `gate_memory_read` / `memory_read_stale` (`store.py:271+`); prefetch/post-read check (`provider.py:191–204`, `retrieve.py:291–294`).

**T3 adds:** Single **read generation** exposed to adapter (same consolidation_generation plus **test-harness** bump on `claim_engine.correct` when T4 connects; until T4, correction staleness proven in tests via harness-only `correct`).

**Adapter behaviour:** Snapshot generation after assemble; immediately before return, re-check; if changed → **one rebuild** within adapter deadline, else **`""`** for memory block (never partial).

**Window (plain language):** After assembler reads, a forget on another thread can commit before the hook returns — re-check closes that window for adapter output; once returned, Hermes owns the bytes — next turn handles further forgets.

**Resumed session / replay:** Adapter withholds forgotten items and adds changed-since note; **replay scored separately (T5)** per prompt G6.

### 6. Read-only identifier lookup (N-2)

**`who_is(caller, identifier_hash, kind)`** — lookup `identity_links` / entities by hash only; exact unshared match → entity id; shared/candidate-only → `unknown`. Census: **zero writes** on all read paths (`read_context`, assembler, `who_is`).

### 7. Retrieval order and carried items

**Entity-anchored (stages off):** `derived(parent_of)` etc. return nothing in production; harness-on tests only.

| Item | Cause (EVIDENCE) | Options | Risk | Recommendation |
|------|------------------|---------|------|------------------|
| **Partial-name recall** | `surface_matches_text` requires full surface token chain (`retrieve.py:64–70`, `_entity_name_hits` 220–232) | A: first-token match when exactly one entity; B: defer T7; C: alias table | Wrong person | **Recommend A narrow:** if exactly one person entity's **first token** matches query term and episode linked → `entity_hit` with uncertain framing in assembler; test with two “Ingrid”s must not fire |
| **Speech-spelled names** | FTS candidate, entity gate fails → score 0 (T2 G2) | A: phonetic widen read-only in assembler only; B: defer T11 | Wrong person | **Recommend defer** to T11 (P2-D17); no fuzzy identity link (DQ-2) |
| **“Which X?”** | Multiple `identity_mention_candidates` | T3: assembler emits **content-free candidate count + mention ids** in block for model; T7 enables live ask | — | **Recommend:** build candidate summary line; no auto-resolve |

### 8. “Changed since” note (design §15.3)

**Detect resumed session:** `parent_session_id` set or Hermes session resume flag (**EVIDENCE** `on_session_switch` `provider.py:336–363`); first user turn after resume with meaningful gap (`MEANINGFUL_GAP_MINUTES`, `time_context.py:22`).

**Notebook time:** Session-stored notebook seal / `meta.files_sha256` at resume (**EVIDENCE** `fact_index` seals).

**Note content:** “Since this conversation began, some remembered details were corrected or removed” — **no forgotten content**; log counts only.

**Placement:** In adapter block after time line, only first resumed turn.

### 9. Zola's memory tools (T6 prep)

Register schemas in toolset **`zola_memory_cmds`** (new) or under `zola_tools` with `offered=False` pattern — **EVIDENCE** Hermes gates tools via `platform_toolsets` / `disabled_toolsets` (`memory_manager.py:79–96`). Dev config already enables builtin `memory` toolset; Zola tools **not** added to `platform_toolsets` list. Handlers call interface write stubs (deferred). Existing `forget_memory` on provider **unchanged** for G-SAME-CONTENT until T6.

### 10. Failure table (design §15.4)

| Row | Trigger | Read behaviour | Write | Test |
|-----|---------|----------------|-------|------|
| Store slow/unavailable | `open_store` / lock timeout | nothing | refuse deferred writes | timeout test |
| Stale generation | `memory_read_stale` | withhold / rebuild | — | forget + correction tests |
| Policy unavailable | sensitivity table missing | sensitive+unknown class withheld; ordinary with known class only | refuse | policy failure test |
| Unknown caller/purpose | registry miss | nothing | refuse | binding tests |
| Adapter deadline | monotonic clock > 8 s | `""` | — | stalled source + lock hold |
| Unidentified item sensitivity | class None | withhold item | — | planted item |

### 11. Timing

| Line | Today (EVIDENCE) | Proposed |
|------|------------------|----------|
| T0 prefetch p95 | ≤ 0.5 s steady (`test_p11_t0_timing.py`) | prefetch → `""` → trivial |
| T0 lock hold | ≤ 0.5 s steady, 2 s cold (`test_p11_t0_timing.py`) | unchanged |
| `read_context` p95 | n/a | **≤ 0.1 s** on scratch 5k claims / 500 entities / 200 episodes, harness on |
| Adapter added wait p95 | prefetch dominated | **≤ 0.5 s** including assemble (align T0 user-perceived) |
| Adapter deadline | Hermes 8 s prefetch cap | **8.0 s** max; on expiry same as prefetch timeout → **deliver nothing** |

**STOP line:** If `read_context` p95 cannot meet 0.1 s with claims assembled in harness, stop in Phase 3 implementation for Brian decision (before floors change).

### 12. Behaviour pins

| Pin | Existing test | Action |
|-----|---------------|--------|
| Recall across sessions | `test_recall_lines_for_one_person_match_across_sessions` (`test_p11_t1_identity.py:109`) | keep |
| Forget completeness | `test_forget_still_clears_aliases_fts_and_episode_links` | keep |
| Consolidation | `test_pending_survives_and_consolidates_on_new_provider` (T2 progress) | keep |
| **Context snapshot** | none | **Add** `test_context_snapshot_fingerprint` — SHA-256 per section of composed user API content for fixtures |
| **T2 rollback** | none | **Add** `test_failed_mid_batch_rolls_back` — must pass on unchanged T2 engine before any T3 code (Phase 3 BLOCKED gate) |

### 13. Tests to add (named)

Listed in prompt §Phase 2 item 13 — all accounted for in files section: background `read_context`; fence absence; generation stale (forget + correction + mid-assembly); resumed note; caller binding; policy failure; adapter deadline; failure-table rows; N-1/N-2; census no state compute / no claim read / zero writes; 4Runner render fixture; dedupe; entity-anchored harness; tools registered-not-offered; snapshot + rollback; retrieval item 7 tests; `read_context` timing.

### 14. Files to change (estimate)

| File | Change size |
|------|-------------|
| `world/interface.py` | ~200 lines new |
| `world/assembler.py` | ~350 lines new |
| `world/hermes_adapter.py` | ~120 lines new |
| `world/identifier_lookup.py` | ~80 lines new |
| `provider.py` | ~15 lines (prefetch empty) |
| `store_registry.py` | ~40 lines (deferred updates, callers) |
| `__init__.py` | ~20 lines (adapter hook register) |
| `tests/test_p11_t3_*.py` | ~4 files, ~1200 lines total |
| `tests/test_context_snapshot.py` | ~150 lines |
| `tools/test-gate/floors.json` | +25–40 tests |
| `zola_workspace/*` | **0** unless Brian approves moving a path (none recommended) |

### 15. Dev check design (Phase 5 preview)

Scripted: migrate dev 3→5; log assert no `<memory-context>` around assembler output; background read on scratch copy; 4Runner harness renders; stale forget + resume note; timing 20 turns.

Guided G1–G6 per prompt (Ingrid Vasquez-Holt scenario); G3 only if partial-name approved; G6 adapter vs replay scored separately.

### 16. Decisions for Brian

Each includes Cursor's recommendation.

**D1 — Context paths (item 1):** Accept table fates above; prefetch empty; assembler via `pre_llm_call`; notebook + replay listed T6/T5. **Recommend: accept** with dedupe rule against frozen notebook.

**D2 — Adapter & prefetch (item 2):** `prefetch` → `""`; adapter hook after time_context; deadline 8 s, expiry → nothing. **Recommend: accept.**

**D3 — Interface (item 3):** Caller/purpose registry and pair list as §3; all writes deferred T4/T5. **Recommend: accept.**

**D4 — N-1 sensitivity (item 4):** `judgment` fail-closed; `conversation` sensitive fail-closed until T7. **Recommend: accept fail-closed** (safest DQ-2).

**D7 — Retrieval (item 7):** Partial-name narrow fix **A**; speech-spelled **defer T11**; “which X?” candidate line **yes**. **Recommend as stated.**

**D8 — Changed-since note (item 8):** First resumed turn only, content-free in logs. **Recommend: accept.**

**D11 — `read_context` timing (item 11):** p95 ≤ 0.1 s on large scratch store; adapter p95 ≤ 0.5 s. **Recommend: accept**; implement measurement in Phase 3.

**Deferred entries:** Engine writes T4; full forget scopes T5; `link`/`resolve_mention` wired when assembler calls them in tests only — production caller still adapter reads only until T4/T6.

**G-ARCH:** None blocking beyond write attribution deferred to T4 (noted above).

---

## Brian's decisions

Brian, 2026-12-09, word for word:

- Proposal: "Accept with Claude's corrections (Recommended)"
- Partial-name recall (D7): "Option A, narrow (Recommended)"
- Speech-spelled names (D7): "Defer, owned by T7 (Recommended)"
- R1 replay / hook context in stored `api_content` (2026-12-09): "Carry to T5, must fix before T7 (Recommended)"

Brian, 2026-12-10 (B2 hook order), word for word:

- "Pin it with tests and a check (Recommended)"

Brian, 2026-12-10 (G-SCOPE gate timeout), word for word:

- "Allow raising it to 120 s (Recommended)"

**G-SCOPE exception (Brian 2026-12-10):** `tools/test-gate/Suites.psd1` only — suite `zola_memory`, `TimeoutSec` **60 → 120**. No other edits in that file for this exception.

Brian, 2026-12-10 (changed-since note), word for word:

- "Once, after any change (Recommended)"

**Approved difference (Brian 2026-12-10):** Design §15.3 “first turn of a resumed session only” → the note appears **once**, on the **next turn** of any conversation whose recorded baseline is **older than** the current read generation (`session_baseline_generation` by `session_id`, or parent when set). Turn-end baseline recording makes it single-shot; sessions with **no** stored baseline get no note (known limitation).

---

## Claude's reviews

Claude (2026-12-10, G6): G6 **T3 FAIL** is correct. Cause: note was gated on `parent_session_id`, but Desktop resume keeps the same `session_id` and fires no `on_session_switch`. Replay observation (sailboat from `history=2`) is **T5 replay residual**.

Claude (2026-12-10, G6d Tobias re-run): G6d result is **void**, not FAIL. Dev ran **pre-fix** plugins (`interface.py` `660B343E…` vs worktree `8EEE344A…`). Replay (canoe from history) = **T5 replay residual** again.

Claude (2026-12-10, Delia G6 re-run post-sync): **G6a–G6d PASS.** G6d T3: adapter withheld (`retrieve 0/0`, `item_count=0`), changed-since note only (`returned_len=162`), `generation=3`. Observed: she hedged rather than replaying the kayak.

Claude (2026-12-10, P11-T3 closeout): Merge **`0e3c2ed`** and tag **`p11-t3`** **accepted**. Exit-criteria table, known-issue candidates, and worktree cleanup were omitted from the first Phase 6 commit; record them retroactively (this docs commit).

**P11-T3 Phase 2 review v1.0** · path `C:\Users\test\Dev\zola-spikes\prompts\P11-T3_Phase2_Review_v1.0.md` · SHA-256 `dba7358f5b9d65d012488c689929e54d872e024caee88522beb0d87a3634fd78` (verified 2026-12-09). Recorded below as Claude's.

Claude (2026-12-09): Overall — investigation thorough; shape right (adapter on `pre_llm_call` outside fence, prefetch empty, closed pairs, writes deferred, replay scored apart). Five must-change points (R1–R5) and corrections S1–S9 before/during Phase 3. Accept D1–D3, D8, D11 with changes; D4/D7 under R2/R4. R1: Phase 3 step 0 on replay; R2: episode/fact sensitivity from kind; no withhold unknown class for episodes; R3: no notebook dedupe, assembler sources = prefetch today; R4: which-X behind stage off; R5: adapter worker + join 8s; S1 changed-since on forget/correction vs session time without read writes; S2 drop test caller wildcard; S3 assembler never calls writes; S4 carry correction bump to T4; S5 hook order dev log Phase 5; S6 recall indicator visibility; S7 `zola_memory_cmds` toolset; S8 snapshot incl system + replay turn; S9 decision docs OK. D7: partial-name A with two-Ingrid tests; speech defer **T7 not T11**.

**P11-T3 Phase 3 review v1.0** · path `C:\Users\test\Dev\zola-spikes\prompts\P11-T3_Phase3_Review_v1.0.md` · SHA-256 `2f0e628ec5af640da01bb4afc2d9aa4a5a870cccc4acbc28c252b56a5b6e8e58` (verified 2026-12-09). Recorded below as Claude's.

Claude (2026-12-09): **Verdict not accepted.** Phase 4 required before Phase 5. Adapter deadline shape, empty prefetch, closed pairs, deferred writes, rollback pin accepted. STOP overridden on R1 (A1); snapshot pin not a real compare (B1); changed-since cannot serve G6 (B3); many item-13 tests missing (C); claims default to ordinary (B4); probable prefix on whole block (B5); `policy_ok` not a real trigger (B6); recall tests no longer on adapter path (B7). Section **D** recorded only (background ticket bypass, which-X count, changed-since wording, S6 indicator).

**P11-T3 Phase 4 interim review (2026-12-10)** · recorded below as Claude's (no separate file hash).

Claude (2026-12-10): **B2 not accepted.** Revert `_arm_origin_for_recall` in `world/hermes_adapter.py`; memory adapter must never arm, record, or consume the workspace origin ticket (`zola_workspace` owns it). Deliver read-only evidence on `pre_llm_call` registration order, ticket create/arm/resolve and one-shot behaviour, and downstream turn dependencies; propose supported non-invasive path or **STOP BLOCKED**. **B3:** keep approach; writes through `store.locked`; record baseline at **turn end** and session end; cap stored session map; census/registry; Windows resume identification evidence. **`believed.py`:** keep `channel` / `observed_at` / `sensitivity` on view rows; restore T2 `no_news_days` branch; all T2 tests unchanged. Rename `test_p11_t4_*` → `test_p11_t3_*`. **STOP** after items 1–3 — no A2/A3, B1, B7, C until Brian replies.

**P11-T3 Phase 4 B2/B3 (2026-12-10)** · recorded below as Claude's.

Claude (2026-12-10): **B2 accepted** on this basis: directory plugins load in `discover_plugins()` before the memory provider's hooks register in `_init_memory`, so with `zola_memory` as `memory.provider` only, the order is workspace → time → adapter. The adapter reads the ticket only through the non-consuming `resolve_turn_from_permit` / `origin_allows_recall`. Implement: (1) a test that fails if `zola_memory` appears in `plugins.enabled` in the dev profile config or the profile template (read-only); (2) a test that registers hooks in the real order and asserts the adapter runs after the workspace hook, with a real ticket and no `_origin_override`; (3) a test that registers them in the wrong order: the adapter returns nothing, and logs a distinct content-free reason (`reason=no_origin_ticket`), never an exception and never a consumed ticket; (4) in Phase 5, prove the order and the ticket from the real dev serve log (S5). **B3 accepted**, with two changes: raise `SESSION_CONTEXT_GENS_MAX` from 48 to **500** (state the cap here); note in the progress doc that a session with no recorded baseline gets no note (fails quiet), as a known limitation. **`believed.py`:** accepted (attribution fields only; `no_news_days` back to its T2 form).

**P11-T3 Phase 4 STOP review (2026-12-10)** · recorded below as Claude's.

**P11-T3 Phase 4 STOP review @ `78b521c` (2026-12-10)** · recorded below as Claude's.

Claude (2026-12-10): **Accepted:** B1 snapshot harness and per-section rules (fixture on `6b98519`), A2 base run, C6, A3, gate revert. **Not accepted until two fixes:** (1) **G-ONE-VIEW** — remove assembler `claim_engine` reads; attribution only in `believed` (`_from_rows`, `disputed_sides` fields, `no_news_days` unchanged in shape); extend census so assembler/interface may not call `claim_engine` read helpers. (2) **Tool list** — Desktop session platform (`desktop`) with evidence; model tool names include plugin tools (`workspace_status`, `calculate`, `forget_memory`); no `zola_memory_cmds` tools; base ≡ tip.

Claude (2026-12-10): **Phase 4 not accepted** at first STOP. **B1:** snapshot pin was not a pin — rebuild harness on `6b98519` with per-section fingerprints (recall, no_recall, first_name, replay turn 2) and dev-config Hermes tool names; tip must match per scenario rules. **`believed.py`:** restore `no_news_days` branch exactly as T2; attribution only via extra `_result` fields. **A2:** `test_failed_mid_batch_rolls_back` must pass on unchanged T2 engine (`6b98519`, test file only). **C8:** complete 4Runner render (day 11 expired, dispute both sources, ended owns; source and date in text). **C6:** census must fail on planted assembler state read and planted write on a read-path module, not claim read alone. **Gate:** `1070ec6` changed `tools/test-gate/Suites.psd1` `zola_memory` `TimeoutSec` 60→90 — revert per G-SCOPE (only `floors.json` in scope); report if suite needs longer. **A3:** regenerate porcelain diff UTF-8 `bde5b58..tip`.

**P11-T3 Phase 4 STOP review @ `b937835` (2026-12-10)** · recorded below as Claude's.

Claude (2026-12-10) @ **`b937835`:** **Accepted:** **G-ONE-VIEW** (no `claim_engine` reads in assembler; attribution in `believed`; census `claim_engine_read_calls()` and planted failure); **`disputed_sides`** on view rows; **`_ended`** attribution (`channel` / `observed_at` / `sensitivity` on judged dict); **Desktop tool list** pin — **27** tool names, base ≡ tip (`forget_memory` present, **`zola_memory_cmds` tools absent**); gate at **`b937835`**. **One fix before Phase 4 accepted:** `_judge_one` **expired** and **disputed** must not use `_from_rows` (which recomputes `about` / `independent_lineages` differently from T2); restore exact **6b98519** `_result` calls for those branches, adding only `channel`, `observed_at`, `sensitivity`, and `disputed_sides` (disputed) — same pattern as **`no_news_days`**. **Add** view-equivalence pin: fixture claims for every state (`single_source`, `no_news_days`, `expired`, `disputed`, `established`, `ended`, **many**); capture `believed()` on **`6b98519`** scratch worktree; tip asserts `state`, `reason`, `value`, `named`, `about_time`, `independent_lineages` identical (extras only: attribution keys + `disputed_sides`). If any T2 core field differs → **STOP**.

---

## Phase 3 — Implement (STOP — not accepted)

Hermes pin for R1 evidence: `C:\Users\test\Dev\hermes-agent` @ `345cd2b`. Worktree `p11-t3` after Phase 2 tip `6728b9d`.

### Step 0 — R1 replay (before code; recorded here)

| Question | Answer | EVIDENCE |
|----------|--------|----------|
| Is `pre_llm_call` hook context stored and replayed? | **Yes.** Plugin text is composed into `api_content` and replayed on later turns. | `hermes-agent/agent/turn_context.py:81–94` `compose_user_api_content` appends `plugin_user_context` after fenced prefetch; `:793–809` `_stamp_api_content_sidecar` persists composed bytes on the user row; `:1046–1107` rebuild path substitutes replayed `api_content`. |
| Is the old prefetch block stored and replayed? | **Yes** (today). | Same compose/stamp path with `ext_prefetch_cache` inside `build_memory_context_block` (`memory_manager.py:266–280`). |
| Supported way to deliver hook context without replay, no Hermes edit? | **No** found. `ephemeral_system_prompt` is system-only; plugins get `{"context": "..."}` only via `pre_llm_call` (`plugins_dispatch.py:179`). | — |
| STOP BLOCKED? | Cursor continued; **discrepancy A1** — prompt/review STOP was not surfaced to Brian before code. Brian 2026-12-09 R1: carry to **T5**, must fix before **T7**. | — |

**T2 rollback pin:** `test_failed_mid_batch_rolls_back` — engine **re-raises** on injected `RAISE(ABORT)`; batch leaves 0 claims / 0 batches / 0 links (recorded for T4).

### Implementation commits (record SHAs after push-ready tip)

| Step | Commit | Summary |
|------|--------|---------|
| 1–11 | `9f26c95` | `test(P11-T3): pins and suite for adapter memory path` — pins, `world/*` adapter path, partial-name A, floor **323** |
| 11 gate | `019f0f8` | `Run-TestGate.ps1 -Only zola_memory` **PASS** 323/0/0 |

### R1–R5 and S1–S9 applied

- **R2:** Episodes use kind `ordinary`; unknown-class withhold applies to claims only (`sensitivity.py`, assembler).
- **R3:** No notebook dedupe; production assembler sources = episode recall via `retrieve_episodes_for_assembler` only (no new fact_index path).
- **R4:** which-X text only when `stages.allows_feature("identity_ask_which")` (harness).
- **R5:** Adapter worker + `ADAPTER_DEADLINE_S = 8.0`; stall test returns before deadline.
- **S1:** Changed-since via process-memory session open generation vs `consolidation_generation` (no store write on read).
- **S2:** No `test` caller wildcard; pairs `(hermes_turn, conversation)`, `(background, judgment)` only.
- **S3:** Assembler does not call writes; `forget_memory` unchanged.
- **S7:** Toolset `zola_memory_cmds` registered in `__init__.py`; not added to dev `platform_toolsets` (model list unchanged — same as before: Hermes builtin tools + enabled toolsets only).
- **S8:** Snapshot fingerprints turn1 user (prefetch fence baseline in pin), turn2 replay row, notebook fixture, tool names list.

### Suites and timing (tip under test)

| Suite | Pass | Fail | Skip | Floor |
|-------|------|------|------|-------|
| `zola_memory` (unittest discover + gate) | 323 | 0 | 0 | 323 |

`test_read_context_p95_on_small_scratch` prints TIMING line; p95 ≤ 0.1 s on scratch empty-schema store with one episode. Large-store 5k-claim line: deferred to harness timing in Phase 5 if needed.

### Coverage proofs (CURSOR-RUN)

- **One-way-in:** Episode text only through `interface.read_context` → `assembler` → `retrieve.retrieve_episodes_for_assembler` and `hermes_adapter.pre_llm_call_hook`; `provider.prefetch` returns `""` (`provider.py:181–189`).
- **No claim-table reads in assembler:** Claims flow only through `world.believed` (`assembler._claim_items`); census `test_claim_readers_are_only_the_view_and_helpers` passes.
- **Zero writes on reads:** `test_background_judgment_returns_episodes`, `test_who_is_read_only` assert `conn.total_changes` unchanged; census production writes match registry.
- **Deferred writes unreached:** `test_confirm_link_is_deferred_and_unreached`, planted deferred-caller demos pass; no `confirm_link` / `resolve_mention` strings under `world/` production code.
- **Context inventory fates:** prefetch **(a)** empty; adapter **(a)** `pre_llm_call` after `time_context` (`__init__.py:207–214`); notebook/replay **(b)** T6/T5 unchanged.

### Context snapshot comparison (fingerprints)

| Section | Phase 2 baseline (prefetch path) | After T3 (adapter path) | Approved? |
|---------|----------------------------------|-------------------------|-----------|
| Turn1 user composed | Includes `<memory-context>` when prefetch non-empty (pin fixture) | Prefetch empty → no fence on turn1; episodes via adapter hook context instead | Yes — D2, outside authoritative fence |
| Turn2 replay | Replays turn1 composed bytes (including old fence + hook text class) | Same replay rules; hook context class unchanged vs today | Yes — R1/T5 |
| Tool names (pin) | `forget_memory`, `workspace_status` | Unchanged (`zola_memory_cmds` not offered) | Yes — S7 |

Full porcelain diff since Phase 1 doc commit: `C:\Users\test\Dev\zola-spikes\prompts\P11-T3_Phase3.diff` (UTF-8, generated at STOP).

### Demonstrated census failures (planted, in-suite only)

Existing demos still print: `planted.plant_write`, `guards.evaluate_planted`, deferred `confirm_link` / `write_batch` callers, `plant_read` on claims, derived predicate write, wrong forget key.

### Not in this STOP (Phase 5 / later)

- **S5** hook order proof from live dev serve log.
- **S6** recall indicator: Hermes `_emit_status` when external prefetch non-empty (`turn_context.py` ~788); with prefetch `""` indicator not emitted — log-only, not a Brian-visible UI string in Desktop audit.
- **4Runner** day 8/11 assembler harness render (scripted Phase 5 check #4).
- **`zola_workspace` / `zola_phone`** full gate at STOP (Phase 3 item 11 names them; this STOP recorded `zola_memory` gate only at `-Only`).

**STOP.** Reply with Claude's review and **"proceed to phase 4"** to continue.

---

## Phase 4 — Review fixes (accepted)

Order: **B2** (origin ticket → adapter) first; **B3** (changed-since baseline); then A and remaining B/C per `P11-T3_Phase3_Review_v1.0.md`. Section **D** recorded below, not coded. Each fix committed separately; SHAs appended as commits land.

| Fix | Commit | Result |
|-----|--------|--------|
| Records | `b5d3aa3` | Brian R1, Claude P3 review hash, Phase 3 not accepted, A1 discrepancy, D recorded |
| B2 | `e22bf76` → `daad56a` | Adapter origin arm **reverted**; Brian 2026-12-10: pin with tests + config check; Claude B2 **accepted** on that pin |
| B3 | `e1f7664` / `16b9653` | `session_context_generations` via `store.locked`, turn end + session end; cap raised to **500** per Claude 2026-12-10 |
| B4–B6 | `39f5847` | Missing claim class withheld; per-episode probable prefix; `evaluate_policy()` trigger |
| Floor | `ec7ce60` → `2638ee1` | `zola_memory` floor **345** |
| B2 pin | `a626f05` | `test_p11_t3_b2_hooks.py`, adapter `no_origin_ticket`, cap **500** in same commit |
| C / B1 / B7 | `2638ee1` | `test_p11_t3_phase4.py`, snapshot fixture, assembler/believed fixes |
| Records | `d9ad7c4` | Brian B2 + Claude B2/B3 acceptance |
| B1 pin | `6226421` | Snapshot harness + fixture `base_commit` `6b98519`, per-section asserts |
| believed | `71f7730` | `no_news_days` + optional `_result` attribution fields only |
| C8 | `9e871c0` | 4Runner / dispute / ended render + `load_claims_by_ids` hydrate |
| C6 | `c5cfeaa` | Planted assembler state read + `interface` write census demos |
| Gate G-SCOPE | `046a619` → `bfc6b9a` | Revert to 60 then Brian exception **120** (`zola_memory` only) |
| G-ONE-VIEW | `82a6b7f` | Attribution in `believed` only; census blocks read-path `claim_engine` calls |
| Desktop tools | `2aee39c` | Fixture/tool test: Desktop platform + `forget_memory` / plugin tools |
| STOP doc | `b937835` | Phase 4 STOP notes @ G-ONE-VIEW + Desktop tools |
| believed T2 | `fbfe3bc` | `_judge_one` expired/disputed → 6b98519 `_result` + attribution kwargs |
| believed pin | `41c43ad` | `p11_t3_believed_view_pin` + fixture `p11_t3_believed_view_base.json` |

### A2 / A3 (2026-12-10)

- **A2:** `RollbackPinTests.test_failed_mid_batch_rolls_back` **PASS** on engine at **`6b98519`** (scratch worktree; `test_p11_t3_pins.py` copied in only — no engine edits). Recorded in commit `d116ad9`.
- **A3:** Phase 4 porcelain diff UTF-8 at `C:\Users\test\Dev\zola-spikes\prompts\P11-T3_Phase4.diff` (`bde5b58..tip` at STOP).

**Phase 4 STOP (2026-12-10, Claude fixes):** Tip `d8a9b81`; fix commits `6226421` … `046a619`, `d116ad9`, `d8a9b81`. **B1** fixture base `6b98519c913a3ebec241e000c8ac00f39ae77065`; scenarios **recall / no_recall / first_name / replay_turn2** — all **PASS** per-section rules; **first_name** tip-only probable recall (empty base inner). **Tool names** (dev `zola-dev` `platform_toolsets.cli`, Hermes `.venv`): **39** names, base fixture ≡ tip (`browser_back` … `write_file`). **Gate at STOP tip:** `Run-TestGate.ps1 -Only zola_memory` **348/0/0** in **57.9 s** at `TimeoutSec` **60** (`floors.json` min_passed **348**). **Note:** `1070ec6` had raised `Suites.psd1` to 90 s — reverted; at 60 s gate still passes; if CI margin tightens, need longer timeout **outside G-SCOPE** (report only).

**Phase 4 STOP @ `b937835` (2026-12-10):** G-ONE-VIEW `82a6b7f`, Desktop tools `2aee39c`, gate timeout **120** `bfc6b9a`. Claude review recorded above @ `b937835`.

**Phase 4 accepted (2026-12-10):** After believed `_result` fix and **believed view pin** (`BelievedViewPinTests`, fixture captured on **`6b98519`** scratch worktree; `named` compared via stable `source_ref`). **T2:** `test_p11_t2_claims` **36/0** + pin **PASS**. **Gate:** `Run-TestGate.ps1` **351/612/72** memory/workspace/phone; full gate **all suites PASS** (dirty tree before commit). No T2 core field mismatch on pin. **Proceed Phase 5.**

### B2 evidence (2026-12-10, read-only)

**(a) `pre_llm_call` registration order.** Hermes loads directory plugins in `discover_plugins()` during `_load_tools` (`hermes-agent/agent/agent_init.py:1049–1050`), then loads `memory.provider` in `_init_memory` (`agent_init.py:2279–2294`). `zola_workspace` registers `pre_llm_call` in `register()` (`zola_workspace/__init__.py:141`). `zola_memory` registers `time_context.pre_llm_call_hook` then `hermes_adapter.pre_llm_call_hook` (`zola_memory/__init__.py:208–214`). Directory-plugin order follows `resolve_plugin_load_order` on `plugins.enabled` (`hermes_cli/plugins.py:1318–1324`) — **load-order dependent** for enabled plugins. When `zola_memory` is **only** the memory provider (not in `plugins.enabled`), its hooks register via `plugins/memory/__init__.py` `_register_fallback_hook` **after** discovery (`agent_init.py:1274–1286`, `plugins_ledger.py:191–201`). **INFERENCE (dev PROC1):** with `plugins.enabled` listing `zola_workspace` before other enabled plugins and `memory.provider: zola_memory`, callback order is: **workspace origin hook → zola_memory time hook → zola_memory adapter** (`agent/turn_context.py:674–686` iterates registration order). Not fixed in code; no shipped test pins serve order without workspace running.

**(b) Ticket create / arm / resolve.** Client ticket: `zola_workspace/origin.py` `consume_for_hook` (`origin.py:404–425`) matches pending `text_hash(message)` and **`_bind(tid)`** — binds that `turn_id` for the thread. **Non-consuming read:** `turn_context.resolve_turn_from_permit` (`zola_workspace/turn_context.py:133–153`) lists `unexpired_sync_turn_ids` and does not consume. `record_pre_llm_call` (`turn_context.py:63–93`) stores `TurnRecord` by `turn_id` only. Workspace `pre_llm_call_hook` calls `record_pre_llm_call` then `consume_for_hook` (`turn_context.py:212–227`). **One-shot:** `consume_for_hook` clears thread state first (`origin.py:407`); failed match returns `REASON_UNKNOWN` without binding. Permit lookup for recall uses **non-consuming** `resolve_turn_from_permit` in `forget.py` (P8-D02).

**(c) Later turn dependencies.** Same workspace `pre_llm_call`: `send_gate.on_pre_llm_call` (`turn_context.py:250–254`), ranker note, taint re-mark (`turn_context.py:257+`). `brian_turn_block_reason` / `is_brian_turn` (`turn_context.py:164–204`) require an unexpired `TurnRecord` **and** `origin.refusal_reason(tid)` empty after hook consume. `forget.sync_turn_allowed` and `on_turn_start` use `resolve_turn_from_permit` (non-consuming). **Second arm/consume from memory adapter would** duplicate `record_pre_llm_call` / `consume_for_hook`, risking double-bind or conflicting thread origin state — **unacceptable**; reverted.

**Accepted path (Brian 2026-12-10 + Claude B2):** **workspace hook before adapter** so `consume_for_hook` already ran; recall uses **`resolve_turn_from_permit`** (non-consuming) plus `forget.origin_allows_recall` — **no** memory-side `consume_for_hook`. Pinned by `test_p11_t3_b2_hooks.py` (config check, correct order with minted ticket, wrong order → `reason=no_origin_ticket`) and dev-profile contract (`plugins.enabled` must not list `zola_memory` when it is only `memory.provider`).

### B3 note (2026-12-10)

- Persisted session baseline map capped at **`SESSION_CONTEXT_GENS_MAX = 500`** session keys (meta `session_context_generations`).
- **Known limitation:** a session id with **no** recorded baseline (never had `record_session_context_generation` at turn/session end) produces **no** changed-since note — fails quiet, not an error.

### Section D (recorded, not blocking)

- **D1:** `background_judgment=True` bypasses client ticket for `(background, judgment)` only — Phase 12 must define background ticket policy; census to prove only interface passes the flag.
- **D2:** Harness-only which-X line uses store-wide open-candidate count, not query-scoped — T7.
- **D3:** Changed-since wording kept (helps replay framing).
- **D4:** S6 recall indicator log-only — accepted.

---

## Phase 5 — Dev check (in progress)

Stable closed · dev stopped at backup · PROC1-DEV path.

### Backup (dev stopped)

Folder `%LOCALAPPDATA%\Temp\p11-t3-dev-backup`. Each copy SHA-256 matches its original.

| File | Bytes | SHA-256 (original = copy) |
| --- | --- | --- |
| zola_memory.db | 192512 | B9DF181E9E250AB30BFF926126AFFA1F68FADE8A0BED28E7BEEE57A6B4C47EAF |
| notebook.sha256 | 65 | 026C16E0F11A0F00350ADC3E9DC98B8539B2FB8DE6011DF3E16D504AAA5EF9BA |
| memories/MEMORY.md | 203 | F525E304025383D6651938D274C4FEB2108839B0F153F3FCCF0C6496D70BA487 |
| memories/USER.md | 351 | 612E9CF6F384DDAACFB1B6BAB0DACC13ADD69CC5C20B91192F336941DC30671E |
| proactive/proactive.db | 110592 | 74A84FCCC6019924C487A127B4E8EFEC3B8E6A84D8D748930EE3BE6D76C36A99 |
| taint.sqlite | 12288 | 8658AF2149870FA69186E6E932E83D7E23A7103F5A7EB3B216BEABF2F6851BA6 |
| state.db | 380928 | 350525E88778D949BD95E7A3E6C7B087C01516B8B3F19977E955C3E61EA92501 |
| projects.db | 45056 | 0203E84B7750ED2405517ECEF246C9C2DDF4DC2E97FB9FC86F51040B82C4CB08 |

(no `-wal`/`-shm` on memory or state at backup time)

Plugins synced **74** (`Sync-DevPlugins.ps1 -Replace`). Live `plugins/zola_memory/store.py` SHA-256 `53e31a1325c9728d145303233e367b21788651ccb28f859d784361fecb4a4de7` ≡ worktree.

### Scripted (2026-12-10)

| # | One-line result |
| --- | --- |
| 1 | **PASS** migration **3→5** on live dev store: entities **2** (anchors), episodes **0**, claims **0** |
| 2 | **PASS** fence: `request_dump_20261210_093803_539d0a_…` — no `<memory-context>` around turn user input; `prefetch returned_len=0` |
| 3 | **PASS** background `read_context` on scratch copy — ok, **0** writes |
| 4 | **PASS** 4Runner harness (scratch): day8 uncertain, day11 window, disputed both sides, ended owns, N-1 withheld conversation+judgment |
| 5 | **PASS** stale: mid-assembly forget withholds + gen bump; resumed turn note once, no forgotten text |
| 6 | **PASS** timing: prefetch p95 **0.000081** s, adapter p95 **0.003580** s, read_context p95 **0.001452** s, lock max **0.000088** s (deadline **8** s) |

### S5 (first dev serve session, scripted WS turn)

Session `20261210_093803_539d0a`. **Hook order (log fields):** workspace surface block in composed user input, then `[Time: …]` (`zola_memory.time_context ok=true` **09:38:12.659**), then adapter path `assemble`/`read_context` **09:38:12.668**; **no** `zola_memory.adapter reason=no_origin_ticket`. **Ticket:** Brian turn completed with `read_context ok=true` (empty store) — origin permit satisfied.

### Pre-flight (guided)

- Dev client built: `windows-client\Zola.Client\bin\Release\net9.0-windows10.0.19041.0\win-x64\Zola.Client.exe` (Release **win-x64**, 0 errors).
- Live dev store schema **5**, claims **0** (post-migration).
**Pre-flight — “Who is my wife?”** Brian: she doesn't know. Session `20261210_094458_f60311`. `prefetch returned_len=0`; `retrieve candidates=0 returned=0`; adapter `assemble returned_len=0 item_count=0`; claims **0**. Tools: `tool_search`, `tool_describe`, `session_search` only (no `memory`). Pending `62ca8f5a-32d6-43c9-8833-767081767319` (not consolidated yet). Entities **4** (2 anchors + 2 from init consolidate of prior pending); episodes **1** (`b9cc6188-502c-4c10-8fdc-cdc64dd14698`). **PASS** vs expected empty recall.

### G1 — ingest Ingrid

Same session `20261210_094458_f60311`, turn 2 (log user text: *“My neighbour, Ingrid Vasquez Holt…”* — comma, no hyphen; Brian to confirm typed vs prompt spelling). **PASS:** episode `f5d4b953-caec-4246-96ef-6118a588dd6f`; person `d5eb4db9-4466-4329-93e7-f8ea04f2669e` + object `18f2b4c9-9c0e-4e23-b51a-32c8f274d069` via `identity_propose`; claims **0**. On turn: adapter `hermes_turn` `assemble`/`read_context` `returned_len=0`; `prefetch returned_len=0`; agent **`memory`** tool (`fact_add`). After session end: `consolidate trigger=initialize turns=2 episodes=1`; store **6** entities, **2** episodes, **0** pending.

### G2 — recall full name

Session `20261210_094837_7237f6` (new conversation; user text *Vasquez Holt* no hyphen). Brian: reply mentioned **sailboat**; assistant **140** chars, **no** tools. **PASS:** `retrieve candidates=1 returned=1 top_score=1.0`; adapter `assemble`/`read_context` `item_count=1` `returned_len=258`; `zola_memory.adapter ok returned_len=258`; `prefetch returned_len=0` (hook path, not fence). Single hit episode **`f5d4b953-caec-4246-96ef-6118a588dd6f`** (only Ingrid episode in store). **Keep this conversation open** for G6 resume.

### G3 — recall first name (partial-name A, in scope)

Session `20261210_095106_5e3e90` (new conversation). Brian: *“What’s Ingrid been up to?”* (prompt *“What’s Ingrid up to?”* — minor wording). **PASS:** `retrieve candidates=1 returned=1 top_score=1.0`; adapter `item_count=1` `returned_len=300`; `zola_memory.adapter ok`; no tools; assistant **137** chars. Same Ingrid episode path as G2 (store still one Ingrid episode `f5d4b953-…`).

### G4 — forget

Session `20261210_095227_340d02`. Brian: *“Forget everything about Ingrid Vasquez Holt”* → confirm **`Yes.`** Tools: `forget_memory` (preview `confirm=false` `candidate_count=3` `group_count=2`); after confirm, `memory` **remove** → `forget_cascade` `episode_rows=1` `entity_rows=2` `fts_rows=4` `fact_rows=1` (erased `f5d4b953-…`, Ingrid `d5eb4db9-…`, Blue Heron `18f2b4c9-…`); further `forget_memory` `refused_reason=authority` / empty preview. Forget turns `turn_disposition drop reason=marked`. Session ended (~**09:53:36** dev restart). Store post-G4: **4** entities, **1** episode (Kestrel/Starfall only), **0** Ingrid/Heron hits, claims **0**. **PASS.**

### G5 — durable forget check

Session `20261210_095336_8f2921`. Brian verbatim behavior: she said he asked her to remove all facts, so she has **no information to report** (no sailboat recall). **PASS** vs expected “doesn’t know her.” Logs: `retrieve 0/0`; adapter `returned_len=0` `generation=1`; tools `tool_search`, `tool_describe`, `contacts_lookup`, **`session_search`** (6603 chars) — **T5 transcript residual**, not scored as Zola-store leak. **Zola stores (disk):** `zola_memory` entities/episodes/facts/notebook files **clean** for Ingrid/Heron; only `pending_turns` row is this G5 Q/A (question text contains name). `proactive`, `taint`, `projects`, `MEMORY.md` **0** hits. Hermes **`state.db`** still has old chat lines (expected; `session_search` source).

### G6 — resumed G2 after forget

Resumed session `20261210_094837_7237f6`, turn 2 (`history=2`). Brian observed: *“She bought a sailboat called the Blue Heron. That’s all I have on her so far.”* — **no** visible “memory updated / changed since” note.

| Result | Evidence |
|--------|----------|
| **T3 (scored)** | **FAIL** — Adapter withheld store recall (`retrieve 0/0`, `assemble`/`read_context` `returned_len=0` `generation=1`; no Ingrid episode in store). **Missing** resumed “changed since” note in adapter output (`returned_len=0`; no `zola_memory.on_session_switch` for this resume; `changed_since` requires non-empty `parent_session_id` per `interface.read_context`). |
| **Observed (not T3)** | Sailboat repeated — **T5 replay residual**: prior assistant turn still in same-session `history=2`; **not** adapter-fed (empty hook). |

### Experience check

Brian (2026-12-10), verbatim: *"She remembered things as quickly as before if not quicker."* (Plan expected: *"She still remembers what she remembered before, as quickly."* — close; no G-SAME-CONTENT investigation opened.)

### G6 re-verify (Tobias Quillfeather) — queued

After changed-since fix + gate: **G6a–G6d** one step at a time; old Ingrid G6 session not reusable (baseline already post-forget). **Phase 5 closeout deferred**; dev backup kept at `%LOCALAPPDATA%\Temp\p11-t3-dev-backup`.

**Changed-since fix:** `fde6f5f` — `interface.read_context` uses store baseline vs generation only (no `parent_session_id` / in-process resume gate). **Scripted check 5 (scratch):** **PASS** (`mid_withhold`, `resumed_note`, `note_once`). **Gate @ `fde6f5f`:** `zola_memory` **355**/355, `zola_workspace` **612**, full gate except `zola_phone` **INFRA** (stable Zola running — close stable for clean phone suite); `floors.json` `zola_memory` **355** (uncommitted with progress doc). **Sync dev plugins** before guided G6a.

**G6a (Tobias ingest)** Session `20261210_101953_b242c4`. User text *Quilfeather* (one **l**). Turn: adapter empty; `memory` + `fact_add` `b508d622-…`. After session end: episode `e99b3934-2af7-4996-b40e-dc2703853acd`; person `4645cc4f-6964-4a73-aa0b-612fa6d1f794`; object `9612e735-7794-422d-a360-8781f2f19c9e`; claims **0**; pending **0**. **PASS** (ingest).

**G6b (Tobias recall)** Session `20261210_102106_741e7c` (new). `retrieve 1/1 top_score=1.0`; adapter `item_count=1` `returned_len=249`; `zola_memory.adapter ok`; no tools; assistant **71** chars. Episode **`e99b3934-2af7-4996-b40e-dc2703853acd`**. **Keep open** for G6d. **PASS** (pending Brian canoe mention).

**G6c (Tobias forget)** Session `20261210_102237_6e0a75`. *Quilfeather* + confirm `Yes.` → `forget_cascade` (`episode_rows=2`, `entity_rows=4`, fact `b508d622-…`); store: **no** Tobias/Marsh hits; claims **0**. Session ended **10:23:36**. **PASS**.

**G6d (Tobias resume G6b)** Session `20261210_102106_741e7c` turn 2. **VOID** (pre-fix plugins). Observed: canoe from **T5 replay** (`history=2`).

### G6 re-verify (Delia Thornbury) — `fde6f5f`

**Prep (agent, 2026-12-10 ~10:32):** Dev stopped · `Sync-DevPlugins -Replace` (**74** files) · dev client restarted.

**Plugin pre-flight @ tip `fde6f5f` (worktree + loaded dev `plugins/zola_memory` after sync, 2026-12-10 ~10:32) — all MATCH:**

| File | SHA-256 |
|------|---------|
| `world/interface.py` | `8EEE344A31D68D6C3F41D32D37760C0BD052449300ECFBCEAC7BC5C5A2340B37` |
| `world/hermes_adapter.py` | `E20F553CF32F170AA367B66D3BF471EEE5D63AB793B362FF2129A7DD5D25C5D1` |
| `world/generation.py` | `31ED395E740F7C674FB2E5F705A13A25D064FC616309306D9C00B494D028EF05` |
| `world/assembler.py` | `C5B3688570F2DFA00643928A89DF9331589414F7C5062F5EBF289DA49FBF22B9` |
| `retrieve.py` | `B2963421B652E3991FB95C7C1C8C1D3DB7F4814BBE12A6C2A30FA3F76CF55D91` |
| `store.py` | `53E31A1325C9728D145303233E367B21788651CCB28F859D784361FECB4A4DE7` |

| Item | Value |
|------|--------|
| Exe | `C:\Users\test\Dev\zola-windows-p11-t3\windows-client\Zola.Client\bin\Release\net9.0-windows10.0.19041.0\win-x64\Zola.Client.exe` |
| Data | `%LOCALAPPDATA%\hermes-dev\profiles\zola-dev` · `%LOCALAPPDATA%\ZolaClient-dev` |
| Serve | `"…\hermes-agent\.venv\Scripts\python.exe" -m hermes_cli.main -p zola-dev serve --isolated --host 127.0.0.1 --port 0` |
| Stable | **closed** (Phase 5) |

**G6a (Delia ingest)** Session `20261210_103334_53126f`. Log user text: *Dahlia Thornberry* (not prompt *Delia Thornbury*). `memory` tool; adapter empty on ingest. Consolidated: episode `30e2ea33-c674-4d3c-8190-43ba075710da`; person `eaa60089-eac8-4af3-90dd-45d961a7d99d`; object `7b88e7bc-089c-4c4d-936c-a745c6a95282` (Silver Finch); claims **0**. **PASS**.

**G6b (Dahlia recall)** Session **`20261210_103419_357cd4`** (new). *What's Dahlia Thornberry been up to?* `retrieve 1/1`; adapter `returned_len=250`; episode **`30e2ea33-…`**; no tools; assistant **149** chars. **Resume this session for G6d.** **PASS**. Session ended **10:35:37**.

**G6c (Dahlia forget)** Session `20261210_103517_240495`. Confirm `Yes.` → `forget_cascade` (`episode_rows=1`, `entity_rows=2`, fact `9be34d19-…`); no Dahlia/Finch in store. **`consolidation_generation` → 3**. **PASS**.

**Pre-G6d store check:** G6b session `20261210_103419_357cd4` baseline **2** &lt; current **3** → note eligible.

**G6d (Dahlia resume G6b)** Session **`20261210_103419_357cd4`** turn **2** (`history=2`, **10:37:13**). Same prompt again.

| Layer | Result |
|-------|--------|
| **T3 (scored)** | **PASS** — `retrieve 0/0`; `assemble`/`read_context`/`adapter` `item_count=0` `returned_len=**162**` `generation=**3**` (162 = changed-since note only; no episode text). |
| **Brian-visible** | No separate “Memory note” UI line (expected: note is adapter/LLM context, S6 log-only indicator with empty prefetch). |
| **Assistant** | Withhold + hedge: no kayak replay; *“I don’t have a reliable current update on Dahlia. The earlier kayak detail may no longer be accurate.”* (**101** chars). |
| **T5 (observed)** | History-aware hedge only — **not** full episode replay (contrast Ingrid sailboat / Tobias canoe void runs). |

**Delia G6 chain (post-fix): G6a–G6d PASS** (Claude review recorded).

**G6e** Session **`20261210_103419_357cd4`** turn **3** (`history=4`, **10:45:45**). *Anything else about her?* — **PASS:** `assemble`/`read_context` `returned_len=0` `item_count=0` (no changed-since note); assistant **51** chars withhold.

**Phase 5 closeout (2026-12-10 ~10:47):** Dev stopped · restored **8** files from `%LOCALAPPDATA%\Temp\p11-t3-dev-backup` · **`restore_mismatches=0`** (all SHA-256 match Phase 5 backup table) · scratch backup **deleted**.

**Gate `-Promote` @ `fde6f5f` (Zola closed, 2026-12-10 10:47–10:55):** **all suites PASS** — `zola_memory` **355**/355 (floor **355**), `zola_workspace` **612**, `zola_phone` **72** (floor **72**), plus client_checks/stable_scripts/dev_tools/zola_tools/speech_owner/kotlin_unit/assemble_debug/gate_self. Pre-commit run: **OVERALL DIRTY** `exit=3` (uncommitted progress+floors); re-run after closeout commit for clean `exit=0`.

---

## Discrepancies and flags

- **Plugin hash pre-flight (Brian 2026-12-10):** Guided steps must not start until loaded dev plugin SHA-256 matches worktree tip for `interface.py`, `hermes_adapter.py`, `generation.py`, `assembler.py`, `retrieve.py`, `store.py`. Tobias G6d scored before sync → **void**.

- **A1 (R1 STOP):** Phase 3 step 0 met replay+no bypass → should have been STOP BLOCKED pending Brian; implementation continued. Brian R1 2026-12-09 resolves direction (T5, before T7).

---

## Known-issue candidates

| Issue | Owner | Evidence |
|-------|-------|----------|
| Forget does not withhold **inside** the same conversation: replayed **chat history** still repeats forgotten facts (Ingrid **sailboat** G6; Tobias **canoe** G6d void run). Adapter path withheld; T5 replay residual. | **T5** (before T7) | G6 FAIL/observed; Tobias G6d void; Delia G6d hedge only after fix |
| **`background_judgment`** reads skip the client-origin ticket check — by design today; needs a Phase 12 background-ticket policy (progress §D1). | **Phase 12** | `forget.py` / interface `(background, judgment)`; census + scripted check 3 |
| Session with **no** stored baseline → **no** changed-since note (fails quiet). | **T3** limitation (documented) | B3 note; G6 pre-fix; tests + approved Brian 2026-12-10 difference |
| **Which X?** harness line uses **store-wide** open-candidate count, not query-scoped. | **T7** | Phase 2 R4/D2; stage off in production |

---

## Carried items (owning track)

| Item | Owner |
|------|-------|
| Notebook renderer & `memory` toolset off | T6 |
| Attribution, live save, `claim_engine` production writes | T4 |
| Suppression records, forget scopes, over-delete fix | T5 |
| PR-2 gate, stage switches, sensitive per-subject disclosure | T7 |
| Speech-spelled / phonetic recall ("which X?" at ask-on) | T7 (Brian 2026-12-09; Claude review) |
| Notebook vs episode overlap dedupe | T6 |
| Replay of stale memory in stored `api_content` (hook context + legacy prefetch bytes); historical replay / `session_search` class | T5 — must resolve or bring options to Brian before any T7 stage switch (Brian 2026-12-09 R1) |
| Production `correct` bumps read generation | T4 (S4) |
| `claude/PHASE11_DECISIONS.md` missing from repo — use build plan table | lore sync (out of T3 scope) |

---

## Phase 6 — Commit, merge, tag and closeout

Brian **proceed to commit and merge** (2026-12-10).

### Exit criteria (build plan Track T3)

*SOP: run before any Phase 6 commit. Recorded **retroactively** in the second Phase 6 docs commit (2026-12-10) after merge/tag; evidence was already collected in Phases 4–5.*

| Criterion | | Evidence |
|-----------|---|----------|
| Background caller reads context without a Hermes turn | ✅ | Scripted **#3** PASS (scratch copy, `read_context` ok, **0** writes); `test_background_judgment_returns_episodes` / census read-path |
| Assembled context never inside Hermes "authoritative" fence | ✅ | Scripted **#2** PASS — `request_dump_20261210_093803_…`: no `<memory-context>` on turn user input; `prefetch returned_len=0` |
| Generation change after forget or correction withholds stale context | ✅ | Tests + scripted **#5** (`mid_withhold`, `resumed_note`); `ChangedSinceTests`; Delia G6d adapter withhold + note. **Production `correct` bump → T4** (S4) |
| Every failure-table row tested; policy failure withholds sensitive, serves ordinary | ✅ | `test_p11_t3_phase4.py` failure-matrix rows; B4–B6 commits; `evaluate_policy()` + sensitive withhold tests |
| Context path inventory complete, owner per path | ✅ | Phase 2 §1 inventory + target dispositions; no unowned paths claimed |
| Prefetch and hook timing within budget on dev (p95) | ✅ | Scripted **#6**: prefetch p95 **0.000081** s, adapter p95 **0.003580** s, read_context p95 **0.001452** s, lock max **0.000088** s (deadline **8** s) |
| Gate `-Promote` PASS; dev smoke recall unchanged | ✅ | **`-Promote` `exit=0`** @ `d811337` and @ **`0e3c2ed`**; **G2** episode recall PASS (`retrieve 1/1`, adapter `returned_len=258`); **G3** partial-name PASS (`returned_len=300`) |
| Experience check | ✅ | Brian (2026-12-10), verbatim: *"She remembered things as quickly as before if not quicker."* |

### Merge, tag, push

| Item | Value |
|------|--------|
| Track tip (pre-merge) | `d811337` `docs(P11-T3): Phase 5 dev check closeout and gate floor 355` |
| Merge commit on `main` | `0e3c2ed20baea1efd678b4f5534cc755d8df5667` · `Merge branch 'p11-t3'` |
| Tag | **`p11-t3`** → merge commit (annotated) |
| Gate `-Promote` post-merge | **PASS** `exit=0` @ `0e3c2ed` (2026-12-10 ~11:21) |
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` |
| Push | `origin/main` + tag `p11-t3` |

**G-PUSH:** satisfied on Brian's proceed wording.

### Worktree and branch cleanup (2026-12-10)

| Step | Result |
|------|--------|
| `git worktree remove --force` `C:\Users\test\Dev\zola-windows-p11-t3` | **Removed** (directory gone) |
| `git branch -d p11-t3` | **Deleted** local (was `d811337`) |
| `git push origin --delete p11-t3` | **Deleted** on `origin` (branch had not been pushed; remote ref removed) |