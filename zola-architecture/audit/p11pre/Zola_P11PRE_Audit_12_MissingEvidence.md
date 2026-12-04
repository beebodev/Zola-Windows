# P11PRE Phase 12 — Evidence still missing (audit phase, not P12 proactive)

*Audit phase of P11PRE. **Proposals only.** Nothing here was captured, added or run (G-NOCHANGE, G-NO-LIVE-DB,
G-NO-RESTART). G-PRIVACY applies to every proposal: counts, lengths, timings and field names only; never content,
names, numbers or addresses. Labels: EVIDENCE / INFERENCE / UNRESOLVED.*

## Summary

| ID | Evidence missing | Settles | Blocks build plan? |
|---|---|---|---|
| M-1 | Real store counts | Migration sizing; scale assumptions (AUD-23, -60) | **No** |
| M-2 | Share of sessions tainted, by trigger | How much check 8 costs today (AUD-29, -30) | **No** |
| M-3 | Saves blocked vs never attempted | Same, from the save side (AUD-30) | **No** |
| M-4 | Retrieval latency at scale | 8 s budget headroom; embeddings choice (AUD-03, -58, -60) | **No** for the first slice; **yes** before choosing embeddings |
| M-5 | Observation-extraction model cost | DQ-6 option P-4 (AUD-34) | **Yes, only if DQ-6 chooses P-4**; no for P-3 |
| M-6 | Live profile character limits and use | Prompt budget for DQ-1 (c) and DQ-8 (Phase 2 §1.1 UNRESOLVED) | **No** |
| M-7 | Gmail re-ingest after forget | Tombstone shape for mail (AUD-66) | **No** |
| M-8 | Forgotten fact in the frozen prompt and replay | Whether forget must force a context rebuild (AUD-10, -55) | **Yes, for the governed-path track design** (not for the rest of the plan) |

Further items from earlier phases are listed at the end, because a unit test in the build settles them rather than
pre-build evidence.

---

## M-1 — Store counts

- **Why.** No phase opened a live database. Sizes of `facts`, `fact_history`, `episodes`, `entities`,
  `entity_aliases`, `tombstones`, `pending_turns` (`zm/store.py:203-327`) and `items` by `source` and
  `content_state` (`zw/proactive_store.py:618-662`) are unknown. They size any migration (DQ-1) and the linear entity
  scan (`zm/retrieve.py:207-223`, AUD-60).
- **Capture.** Brian present, Zola closed. Copy `memory.db` and `proactive.db` to a temporary folder; run only
  `SELECT COUNT(*)` per table and `GROUP BY` on non-content columns (`source`, `kind`, `content_state`, `state`).
  Delete the copies afterwards.
- **Privacy limits.** Counts only. No `SELECT` of text, name, alias, summary, subject, body or address columns.
  `kind` counts are allowed (vocabulary, not content).
- **Blocks the build plan?** **No.** DQ-1 (c) migrates no facts; entity counts matter later for the migration of
  entities to the identity layer.

## M-2 — Session-taint share, by trigger

- **Why.** Logs carry only event-name counts (`memory_taint_block` 44, `skill_manage_taint` 62, `guard_error` 42;
  Phase 5 §8.2). No per-session taint cause exists (AUD-30).
- **Capture.** A content-free `taint_marked` event at each mark site (`zw/read_common.py:204`,
  `zw/surface.py:865`, `zw/gcal.py:740`, `zw/turn_context.py:268`) with `session_root_hash` and `trigger ∈
  {read_gmail, read_drive, read_contacts, read_phone, read_calendar, surfacing, briefing, compression_remark}`, plus
  an end-of-session summary `{tainted, triggers[], memory_blocks}`. This is a code change, so it belongs in a build
  track or pre-work, not this audit. Collect for two weeks of normal use; report shares.
- **Privacy limits.** Hashed session root, enum trigger, counts. No message text, tool arguments or person keys.
- **Blocks?** **No.** Brian's direction to retire the rule doesn't depend on the share; it sizes the benefit.

## M-3 — Saves blocked vs never attempted

- **Why.** "Blocked" is countable from the existing guard events. "Never attempted" (Zola didn't try because she
  expected a block, or SOUL told her to ask) leaves no log trace (AUD-30).
- **Capture.**
  - **Blocked:** a `memory_save_blocked` event with `reason ∈ {no_phrase, not_contained, no_ids, no_turn,
    guard_error}` (the reasons already exist as return paths in `zw/guards.py:515-551`).
  - **Never attempted:** not loggable without judging content. Use a **dev-profile script** instead: 10 invented
    sessions (SC-PROC1-DEV style), each tainted by one trigger, each with one invented lasting statement; count
    attempts vs blocks. Repeat after the replacement ships as its acceptance evidence.
- **Privacy limits.** Real sessions: reason enum and counts only. Dev profile: invented data only.
- **Blocks?** **No.**

## M-4 — Retrieval latency at scale

- **Why.** Phase 6 measured prefetch p95 ≈ 1.7 ms on a small store (`DD:939`). The budget is a fixed 8 s with skip-on-
  timeout (`hermes:agent/memory_manager.py:32`, `:419-433`). Scale and embeddings are unmeasured.
- **Capture.** Dev profile, synthetic store built by a script: 5,000 entities, 20,000 aliases, 50,000 claims,
  10,000 episodes, invented text. Time `retrieve_episodes` today and the proposed `read_context` (entity-anchored
  lookup) over 200 invented queries; report p50/p95/max. Optional second run with a local embedding model, reporting
  per-query inference time on Brian's CPU.
- **Privacy limits.** Invented data only; never run against the live store.
- **Blocks?** **No** for the first slice (entity-anchored lookup is indexed SQL, INFERENCE). **Yes** before
  choosing embeddings for S46.

## M-5 — Observation-extraction model cost

- **Why.** DQ-6 option P-4 sends each new text and mail body once to a model in the background (AUD-34). Volume, size
  and cost are unknown; the privacy page and Brian's decision need them.
- **Capture.**
  - **Volume:** items per day by `source`, from the M-1 copy (`GROUP BY source, date(detected_at)`) or from existing
    watcher/intake event counts.
  - **Size:** body length in buckets (< 200, 200–1,000, 1,000–5,000, > 5,000 characters), from the same copy, before
    purge removes them. Lengths only.
  - **Cost and latency:** run the extraction prompt over 50 invented bodies per bucket on each candidate provider
    (dev profile); record input/output tokens and seconds. Multiply by volume.
- **Privacy limits.** Lengths and counts from real data; model calls on invented bodies only.
- **Blocks?** **Yes, only if DQ-6 chooses P-4.** Not needed for P-3, which uses the conversation model that already
  sees the content.

## M-6 — Live profile character limits and use

- **Why.** Lore says `memory_char_limit` 4400 and `user_char_limit` 4000 were reapplied (`DD:840-841`); the live
  `config.yaml` was not opened (Phase 2 §1.1, UNRESOLVED). Current use is unknown; it sets the fixed prompt cost under
  DQ-1 (c).
- **Capture.** Brian present: read those two keys and `memory.provider` from the live profile config (values only);
  report the character length of `USER.md` and `MEMORY.md` and their entry counts (split on the `§` delimiter),
  never their text.
- **Privacy limits.** Two integers, one provider name, two lengths, two counts.
- **Blocks?** **No.**

## M-7 — Gmail re-ingest after forget

- **Why.** Gmail items are deleted without a tombstone (`zw/proactive_store.py:3580-3583`); the bounded 404 resync
  re-lists mail newer than cursor time minus 120 s (`DD:1708`). Whether a forget inside that window is followed by
  re-ingest is UNRESOLVED (AUD-66).
- **Capture.** Dev profile with the test Google account (SC-PROC1-DEV5): send an invented message, let it ingest,
  forget the invented sender, force a 404 resync path in the dev watcher, count `items` rows for that sender hash
  before and after.
- **Privacy limits.** Test account and invented sender only.
- **Blocks?** **No.** LOW; it informs the DQ-7 tombstone shape.

## M-8 — Forgotten fact in the frozen prompt and replayed context

- **Why.** The notebook snapshot is frozen at load and refreshed only at compression
  (`hermes:tools/memory_tool_store.py:68-70`; `hermes:agent/system_prompt.py:612`, `:678-696`); injected context is
  replayed every later turn (`hermes:agent/turn_context.py:84-94`). Whether a forget mid-session leaves the text in
  what the model receives is INFERENCE (AUD-10, AUD-55); whether forget triggers a rebuild is UNRESOLVED.
- **Capture.** Dev profile: save an invented fact; start a new session (so it is in the snapshot); ask about it so
  prefetch also injects; forget it; on the next turn, capture the outgoing request in the dev build's request log
  (or a dev-only debug dump) and check for the invented marker string; repeat after a forced compression.
- **Privacy limits.** Invented fact with a unique marker token; dev profile only; the dump is deleted after the count.
- **Blocks?** **Yes, for the governed-path track's design (DQ-8).** If the text persists, the adapter needs a
  defined rebuild-or-withhold behaviour, and possibly a Hermes-side decision. The rest of the plan can proceed.

---

## Other unresolved items settled by build-time tests (not pre-build evidence)

| Item | From | Settled by |
|---|---|---|
| `memory` tool behaviour when the built-in store is disabled but the toolset isn't | Phase 2 §1.5 | A unit test in any track that uses DQ-1 (d); not needed under (c) |
| Whether `fact_history` survives a full rebuild from the files | AUD-05, AUD-43 | A rebuild test in the authority track |
| Relative order of the two `pre_llm_call` hooks | Phase 8 §1 | A hook-order test in the governed-path track |
| Per-kind freshness expectations (T-A) | Phase 6 | No Windows data exists; Brian's choice, then tuned from M-2-style content-free counts of "status unknown" answers |

## Privacy limits common to all proposals

- Real data: counts, lengths, timings, enums, hashes only, captured with Brian present and Zola closed.
- Content-bearing tests: dev profile, invented data, test Google account.
- Scratch copies and dumps are deleted immediately after counting.
- No Android numbers are used as defaults (AUD-75).
