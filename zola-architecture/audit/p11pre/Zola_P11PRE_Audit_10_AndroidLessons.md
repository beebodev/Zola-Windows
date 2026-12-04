# P11PRE Phase 10 — Lessons from Android (Q9)

*Audit phase of P11PRE (not Zola Phase 11). Diagnostic only. Under **G-ANDROID-REFERENCE**: Android documents are
design reference. Android audit findings are cited only as evidence of what Android achieved or failed, **never
as findings about Windows**. Every Android concept is labelled **designed-only**, **built** or
**built-and-proven**. Personal examples in Android documents are design examples and are not copied (G-PRIVACY).
Windows claims are **EVIDENCE** / **INFERENCE** / **UNRESOLVED**. Findings P11PRE-AUD-71 to 75.*

## Sources

- **Android evidence (labelled):**
  - MEM01 (synthesis, master matrix, 03 / 04 / 05 / 08);
  - `Zola_MEM01_Gap_Closure_Roadmap.md`;
  - Deltas-v2 (00, 02, 10, 11 and the matching `Zola_Audit_Findings_v2_*`);
  - `Zola_Master_State_Audit.md` (Domain 2; Phases 19, 30, 31, 36, 44–50);
  - phase audits P19, P26-TR, P29-SGR, P29-SMA, P30-A1 / A2 / A8 / C3, P40-TEMPORAL-PRE, OLRES, CACHESYNC,
    KMP-PRE.

  Hashes are in `_android_hashes_phase1.txt`. This document uses the consolidated Android evidence summary prepared
  from those files for this phase, cross-checked against the approved `ANDROID_DESIGN_INTENT_DIGEST.md` (§2.2,
  §2.8, §2.9, §2.12, §2.13, §4, §5).
- **Windows evidence:** repo `main` at the Phase 1 pin, cited by file:line.

## Summary

- **Android's failures were mostly about enforcement, not design.** The design called for one write door, purge
  coverage and contradiction handling. The code bypassed the write door, forgot stores, overwrote corrections and
  shipped evaluators with no caller.
- **Windows already avoids several of them:**
  - one author per kind (P6-D02);
  - a forget cascade with content-free tombstones and a generation guard;
  - one person resolver (P10-D18);
  - local only.
  **[MATCH]**
- **Windows has the same structural exposure in four places:**
  - the one-writer rule is held by convention, not a test;
  - entity kinds have no vocabulary;
  - forget tests list tables by hand (AUD-64);
  - there's already one dead identity writer (AUD-49).
- **Neither system ever turned messages into memory.** Phase 11 observation distillation has no proven precedent to
  copy.

---

## 1. What failed, and what Windows must do differently

| # | Android failure | Android evidence (label) | Windows today (EVIDENCE) | What Windows must do differently (Cursor's inference) |
|---|---|---|---|---|
| F1 | **Durable Write Authority bypassed.** 21 RISK rows; MA-P1 ("one write authority") violated | MEM01 synthesis and master matrix; Delta v2 Memory (designed as one door; **built, then bypassed**) | P6-D02 "one author each for facts and episodes" (`DESIGN_DECISIONS.md:909–917`). Facts: Hermes memory tool to files, mirrored by `fact_index.handle_memory_write` (`provider.py:198–217`). Episodes: consolidator only. Write statements (`rg -c`, non-test): `forget.py` 28, `fact_index.py` 8, `consolidate.py` 6, `store.py` 6, `proactive_store.py` 98, `taint.py` 1. **No test enforces who may write.** | **One physical write door** for observations, entities, edges and identity links: a single module through which every insert, update and delete passes. A **write-site census test** fails when a mutating statement on those tables appears outside it. Forget stays the only erase path. |
| F2 | **Competing writers and two schemas:** two relationship enums for one concept | Delta v2 Relational; P30-C3 BriefAndEnums (**built**, inconsistent) | `entities.kind TEXT NOT NULL`, no CHECK and no shared vocabulary (`store.py:233–239`). No edges yet. | **One record type and one vocabulary per concept**, declared once in code and enforced by a CHECK constraint or validator. No parallel "relationship" fields on other tables (for example don't revive `items.entity_id` as a second identity store, AUD-49). |
| F3 | **Dead repositories**: code paths and stores with no callers | MEM01 discovery sweep; P30-A2 RepositoryAudit | `proactive_store.set_sender_resolution` has **zero production callers**. Its comment says "Track 3 fills identity" (`proactive_store.py:1450–1502`, 1458). | **Zero-caller check** for every store mutator at closeout (a static list compared against callers). A deliberately reserved hook is labelled as reserved in lore (as P10-D11's judgment slot is). |
| F4 | **Incomplete forget-all**: four repair rounds; derived stores survived (style profile, brief settings, device state, relationship arcs, session mentions, on-device buffers) | Digest §2.12; Master State Audit Phases 45–46 (forget for those stores **added** in P45–46) | P6-D06 cascade covers every memory table today (`forget.py:753–980`). P10-D14 reaches the proactive store. Tests check **hand-written table lists** (`test_forget_phase4.py:685–692`; `test_p9_store_forget.py:148–166`). | **A store registry plus per-store purge tests.** Every table and index (including FTS and any embedding index) is declared with its forget key. A test enumerates `sqlite_master` and fails on any table that isn't registered (AUD-64). |
| F5 | **Unwired social-graph evaluator**: built, never called | MEM01 08 SocialGraph; P29-SGR (**built**, **unwired**) | No Phase 11 evaluator yet. The pattern risk is real (F3). | **Ship the call site with the rule.** No evaluator, promotion rule or filter counts as built unless a production path calls it and a test exercises that path. |
| F6 | **Corrections overwrote in place; `CONTRADICTED` never assigned** | P29-SMA CorrectionPath; P30-A2 (contradiction records then **built-and-proven** with tests) | SOUL: "update the existing fact instead of keeping both versions" (`SOUL.md:89–90`). Index keeps old text in `fact_history` with no reason or successor (`fact_index.py:159–183`). No contradiction state (AUD-43). | **Write a contradiction or supersession record before any overwrite**, and **filter on every read path** through the governed assembler (DQ-8). The newest statement isn't automatically right (4Runner checks 5–6). |
| F7 | **Cache torn across generations** | CACHESYNC audit (mutation pattern) | Prefetch reads under one store lock (`provider.py:183–184`). Consolidation uses a generation token (`forget.py:573–636`). The contact index is rebuilt and installed whole (`contact_index.py:309–325`). Memory and proactive reads are **not** one snapshot. | The assembler reads **one consistent snapshot per store** and stamps results with a generation (also needed for "no stale context after a forget", AUD-55). |
| F8 | **Clock proliferation**: about 150 timestamp sites, no clock authority | P26-TR ClockAuthority; P29-SMA ClockAuthority (one clock **designed**, not achieved) | Turn instant via `time_context.capture_now` (hermes_time). Separate `_now()` / direct clock calls in 11 non-test modules (AUD-46). | **One clock** for every validity, freshness and age computation Phase 11 adds |
| F9 | **Promotion was lore-only**: perception to world-graph promotion, `promotionEligible`, drift pass | MEM01 04 WorldGraphPromotion (**designed-only**) | No promotion exists. DQ-5 will define rules. | Each promotion rule is recorded as **built** only with its call site, test and lineage (F5). Rules not built stay "proposed" in lore. |
| F10 | **Cross-source identity never built**; the correlator matched names only | Digest §2.13 (**partial** / **designed-only** contact index) | P10-D18 one person resolver, **built** (Contacts-only, serve memory; `contact_index.py`). No memory-entity ↔ identifier link (AUD-48). | **Extend P10-D18; don't fork it** (P10-D18 already anticipates Phase 11 extending its source). Identity first, then cross-source (Android's lesson). |
| F11 | **Android never turned messages into memory** ("analysis does not equal storage") | SMS / Communication Intelligence (**designed-only** for storage) | Windows doesn't either (AUD-41). | No proven precedent. Treat observation distillation as new: acceptance tests (4Runner checks 1–9 plus the negatives) before any lore says "built". |

---

## 2. What Android proved, built, and only designed

Labels from the Android evidence. "Built" means documented as implemented, not measured.

### Built-and-proven (6)

| Concept | Evidence | Relevance to Windows |
|---|---|---|
| Contradiction records, with tests | P30-A2 | F6. The best-evidenced pattern for 4Runner checks 5–6 |
| Chunk tombstoning | P30-A1 | Tombstone shape for derived chunks. Compare with Windows' content-free tombstones (`store.py:248–253`) |
| On-device semantic scoring (Phase 44: embeddings at write time, structural pre-filter, fail closed) | P44-D01..D07; digest §2.9 | **Mechanism** proven; recall quality was **not measured** in a way comparable to Windows' blind test. A candidate for S46, not a result (`…_08_Retrieval.md`). |
| Forget for the stores added in P45–46 | Master State Audit | Proves per-store forget works **once each store is named**: the F4 lesson |
| Write-safety shapes (transactional write patterns) | Master State Audit Domain 2 | Comparable to Windows' `BEGIN IMMEDIATE` / pending-retry patterns (`forget.py:1319–1348`) |
| `[TEMPORAL]` brief section | P40-TEMPORAL-PRE | Shaped time context. Windows' `[Time]` / `[Gap]` already covers the ambient part. |

### Built, not proven (10)

| Concept | Evidence (digest) |
|---|---|
| Layered memory with conflict rules | §5 "Built in large part" |
| General entity taxonomy incl. SELF and ASSET; roles as edges | §5; P19-D-TAX |
| Stored edges plus named inferences with `derivedFrom`; read-time derived relationships | §5; P19-D01..D06 |
| Provisional third-party claims (promotion deferred) | §5; P30-D07 |
| Provenance types with output rules (hedge, attribute) | §5 |
| One read-only, budgeted context-assembly authority | §2.9 |
| Visibility scopes (read-path gap: recall ignored them) | §2.12; MEM01 item 5 |
| Pending candidates re-scored at consolidation (step 3 stub) | §2.10 |
| Temporal reasoning: session boundaries, thread arcs (Phase 30) | §2.8 |
| `FUTURE_DATED` handling on summaries | Evidence summary |

### Designed-only (7)

| Concept | Evidence |
|---|---|
| Perception → world-graph promotion | MEM01 04 |
| Certainty drift and confidence aging | P29-SMA (no drift fields existed) |
| Passive PROVISIONAL → ACTIVE promotion | Social graph / P30-D07 |
| Cross-source contact index | Digest §2.13 |
| General condition validity | Digest §2.8 ("does not cover" the 4Runner case) |
| Open-loop dedup and resolution | OLRES |
| Session identity model (MD-D05, locked, unbuilt) | Digest §2.10 |

**Counts:** built-and-proven 6, built 10, designed-only 7.

---

## 3. What Windows must do differently (consolidated; Cursor's inference, labelled)

1. **One write door, with a census test.** Observations, entities, edges and identity links are written through one
   module. A test fails on any mutating statement against those tables elsewhere. Forget remains the only erase
   path (F1, F2).
2. **Purge completeness by registry.** Every table and index is registered with its forget key. A test enumerates
   the schema and fails on an unregistered table. Per-store forget tests (F4). New Phase 11 stores join before they
   hold data.
3. **No in-place overwrite without history.** A contradiction or supersession record is written before any change
   to an established item. Every read path filters through the governed assembler (F6, DQ-8).
4. **Ship call sites with rules.** No evaluator, filter or promotion rule is "built" without its production caller
   and a test through that caller. Run a zero-caller check at closeout (F3, F5, F9).
5. **One clock, one snapshot.** All Phase 11 time math uses one clock. The assembler reads a consistent snapshot
   with a generation stamp (F7, F8).
6. **Don't adopt unvalidated Android numbers.** These are historical Android values with no Windows measurements
   behind them (digest §2.14):
   - confidence defaults and multipliers;
   - drift floors;
   - salience thresholds (0.40 / 0.65);
   - the recurrence threshold of 3;
   - the 2,000-character brief budget.

   Windows sets its own values from Windows evidence (audit Phase 12 proposals) or Brian's choice.
7. **Identity before cross-source** (F10), and **acceptance tests before "built"** for message-derived memory (F11).

---

## Findings

| ID | Label | Sev | Kind | Summary | Evidence |
|---|---|---|---|---|---|
| P11PRE-AUD-71 | [RISK] | HIGH | DESIGN-RISK | **The one-writer rule (P6-D02) is held by convention, not by a test.** Mutating statements are spread across six modules. Android's Durable Write Authority failed the same way (21 bypasses). Phase 11 adds observations, edges and links, which means more writers unless there's one door with a census test. | `DESIGN_DECISIONS.md:909–917`; `rg -c` counts above; Android MEM01 (labelled evidence) |
| P11PRE-AUD-72 | [RISK] | MEDIUM | DESIGN-RISK | **Entity kinds have no vocabulary** (free `TEXT`, no CHECK). This is the precondition for Android's two-enum failure once edges and observations add their own kind fields. | `store.py:233–239` (EVIDENCE); Android Delta v2 Relational (labelled) |
| P11PRE-AUD-73 | [RISK] | LOW | DESIGN-RISK | **No zero-caller or "call site ships with rule" check.** One dead identity writer already exists (`set_sender_resolution`, AUD-49). Android's unwired evaluator and lore-only promotion show where this leads. | `proactive_store.py:1450–1502` (EVIDENCE); MEM01 08, 04 (labelled) |
| P11PRE-AUD-74 | [MATCH] | — | — | **Windows already avoids several Android failures:** forget cascades across every provider-controlled copy with content-free tombstones and a generation guard (P6-D06); one person resolver (P10-D18); one proactive store (P9-D06); local only (P6-D07). | `forget.py:753–980`, 573–636; `contact_index.py`; `DESIGN_DECISIONS.md:962–969`, 2096–2102, 1713 (EVIDENCE) |
| P11PRE-AUD-75 | [RISK] | MEDIUM | DESIGN-RISK | **No Windows measurements exist for the tunables Phase 11 will need** (freshness per kind, observation size caps, promotion thresholds, retrieval floors beyond `EPISODE_MIN_SCORE`). Android values are available and tempting but unvalidated here. | Digest §2.14 (labelled); `retrieve.py:24` is the only calibrated retrieval value (Phase 4b calibration) (EVIDENCE) |

Related findings recorded in other phases, not repeated here:
- AUD-43: corrections overwrite (F6);
- AUD-46: clocks (F8);
- AUD-48: identity links (F10);
- AUD-49: dead column (F3);
- AUD-64: hand-listed forget tests (F4).

## Decisions this phase feeds

- **DQ-1 / DQ-4:** the write door and its census test belong in the build plan's first track, before any new table
  holds data.
- **DQ-7:** the store registry and per-store purge tests are part of "forget scope".
- **DQ-5:** promotion rules are recorded per rule, each with its call site and test.
- Audit **Phase 12:** measurements that replace Android numbers.
