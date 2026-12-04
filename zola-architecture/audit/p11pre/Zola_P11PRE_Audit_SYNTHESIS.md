# P11PRE Audit — Synthesis (Phase 13, STOP)

*P11PRE pre-build audit for Zola-Windows Phase 11 (Memory and World Understanding). Diagnostic only: nothing here is
decided. Recommendations are **Cursor's**, labelled, with trade-offs; Brian decides. G-PRIVACY: invented placeholders
only (Person A, Person A′, Person B, Vehicle 1, Vehicle 2). Labels: **EVIDENCE** / **INFERENCE** / **UNRESOLVED**;
behaviour of proposed mechanisms is **PREDICTED**, never verified (no test or live check was run).*

*Inputs: phase documents 01–12 in this folder; `PHASE11_AUDIT_SCOPE.md` v1.2; prompt v1.2 (SHA-256 verified,
Phase 1). Readiness: **PASS** (Phase 1).*

**Headline.** Today's Windows memory meets its locked Phase 6–10 decisions (9 MATCH findings) and has one DEFECT
(AUD-07, the open KI-S51M-LOCK). The acceptance scenario fails at checks 3–6 and 8, and passes only partly at 2, 7
and 9, because Phase 11's core pieces don't exist: identity links, edges, attributed observations, knowledge states,
one governed context path, and a save rule that can tell Brian's words from outside content. None of these needs a
Hermes edit (PREDICTED).

---

## 1. Finding summary

Areas: **Auth** fact authority · **Hermes** coupling · **Integ** transaction/writer integrity · **Ident** identity ·
**Ent** entity model · **Obs** observations · **Save** save-phrase rule · **Temp** temporal · **XSrc** cross-source ·
**Retr** retrieval/context · **Gov** governance/forget · **Meas** measurement · **Lesson** Android lessons.
"Same issue as" marks overlapping IDs (deduplicated in §11). Kind: **DEF** DEFECT, **NB** NOT-BUILT, **DR** DESIGN-RISK.

| ID | Sev | Label | Kind | Area | Summary | Same issue as |
|---|---|---|---|---|---|---|
| AUD-01 | — | MATCH | — | Auth | Files are the fact authority; plugin writes files only via Hermes `memory_tool`; one writer per table (P6-D01/D02) | |
| AUD-02 | HIGH | RISK | DR | Hermes | Built-in memory only partly redirectable: `memory` name reserved, frozen notebook block, independent load | |
| AUD-03 | MED | RISK | DR | Hermes | 8 s prefetch timeout fixed; Zola prefetch has no own deadline and waits on shared locks | |
| AUD-04 | MED | RISK | DR | Hermes | Private `_plugin_context()` used in three places; "sole call site" docstring wrong | |
| AUD-05 | MED | GAP | DR | Auth | Correction history (`fact_history`) lives in a store described as rebuildable from files | AUD-43 |
| AUD-06 | MED | GAP | NB | Auth | Facts carry no provenance; `on_memory_write` metadata dropped | AUD-69 |
| AUD-07 | MED | RISK | **DEF** | Integ | Forget and tool reads not serialized with consolidation (KI-S51M-LOCK open) | AUD-70 |
| AUD-08 | LOW | RISK | DR | Integ | File/index drift healed only at next turn start; kill before `sync_turn` drops the turn | |
| AUD-09 | HIGH | GAP | NB | Retr | No provider-independent memory interface (shared-memory requirement) | AUD-56 |
| AUD-10 | MED | RISK | DR | Hermes | Forgotten/corrected notebook fact stays in the frozen prompt for the session | AUD-55 |
| AUD-11 | — | MATCH | — | Ident | P10 contact index is a conservative single resolver (asks on ambiguity) | |
| AUD-12 | HIGH | GAP | NB | Ident | Sender resolution never stored on items or watches | AUD-49 |
| AUD-13 | HIGH | RISK | DR | Ident | Memory entities merge silently by name and accept model-chosen ids | AUD-21 |
| AUD-14 | HIGH | GAP | NB | Ident | No link between memory entities and contact handles | AUD-48 |
| AUD-15 | HIGH | GAP | NB | Ident | Merges neither recorded nor reversible | |
| AUD-16 | MED | GAP | NB | Ident | No SELF/Brian entity for relationship anchors | |
| AUD-17 | MED | RISK | DR | Ident | Forget-by-entity proactive matching relies on a never-filled key | (consequence of AUD-12) |
| AUD-18 | — | MATCH | — | Ent | Fixed kind vocabulary incl. `vehicle`, enforced by the consolidator (see reconciliation note) | |
| AUD-19 | HIGH | GAP | NB | Ent | No relationship edges of any kind | AUD-44 |
| AUD-20 | MED | GAP | NB | Ent | Entities carry no attributes, provenance, confidence or validity | |
| AUD-21 | MED | RISK | DR | Ent | Kind ignored in identity: a person and a vehicle with one name collapse | AUD-13 |
| AUD-22 | MED | GAP | NB | Ent | Zola's own actions not representable; episodes can assert outcomes without tool evidence | |
| AUD-23 | MED | RISK | DR | Ent | File-held knowledge can't scale to a five-year world model | |
| AUD-24 | LOW | RISK | DR | Integ | Entities owned by the episode writer; a second entity writer would break P6-D02 | AUD-71 |
| AUD-25 | HIGH | GAP | NB | Obs | No durable attributed observations; nothing from a text survives a week | AUD-41 |
| AUD-26 | HIGH | GAP | NB | Obs | The five kinds of knowledge and their states not represented | AUD-40 |
| AUD-27 | HIGH | GAP | NB | Obs | Contradictions overwrite or duplicate; no disputed state | (related AUD-43) |
| AUD-28 | — | MATCH | — | Save | Save-phrase protection is structural, persisted, fail-closed; pinned by tests and C2/C4/C5/C5b | |
| AUD-29 | HIGH | RISK | DR | Save | Rule blocks Brian's natural statements in every tainted session, incl. surfacing-only taint | |
| AUD-30 | MED | GAP | NB | Meas | Logs can't measure how often the rule applies | (related AUD-75) |
| AUD-31 | MED | RISK | DR | Obs | Episode attribution in tainted sessions is a model instruction only | |
| AUD-32 | MED | GAP | NB | Obs | No evidence lineage (forwards, quotes, Zola's summaries) | |
| AUD-33 | LOW | RISK | DR | Save | Quoted outside text saved after a phrase becomes Brian's words, unattributed | |
| AUD-34 | MED | GAP | NB | Obs | Check 3 needs background or in-conversation distillation; neither exists | |
| AUD-35 | MED | GAP | NB | Obs | No owner for retention selection | |
| AUD-40 | HIGH | GAP | NB | Temp | No record can hold a condition (kind, validity, last evidence, superseded-by) | AUD-26 |
| AUD-41 | HIGH | GAP | NB | Temp | Outside messages never become memory; event and claim gone after 7 days | AUD-25 |
| AUD-42 | — | MATCH | — | Temp | Ambient time, gap line, stated-only event time, read-time relative ages (P6-D04/D05) | |
| AUD-43 | MED | RISK | DR | Temp | Corrections overwrite the authority in place; history only in derived `fact_history` | AUD-05 |
| AUD-44 | HIGH | GAP | NB | Temp | No edges, so no relationships over time (owns / previously owned / sold / unknown) | AUD-19 |
| AUD-45 | MED | RISK | DR | Temp | Notebook conditions injected every session with no age; read as current | |
| AUD-46 | LOW | RISK | DR | Temp | No single clock (11 modules call clocks directly) | |
| AUD-47 | — | MATCH | — | XSrc | Source rows carry stable content-free keys that survive the 7-day purge | |
| AUD-48 | HIGH | GAP | NB | XSrc | No persistent link from memory entities to identifiers | AUD-14 |
| AUD-49 | LOW | RISK | DR | XSrc | `items.entity_id` never written; dead column still read first by forget | AUD-12 |
| AUD-50 | MED | GAP | NB | XSrc | Episodes have no source references to items | |
| AUD-51 | MED | GAP | NB | XSrc | Calendar ↔ entity links absent by design (P9-D05) | |
| AUD-52 | MED | RISK | DR | XSrc | Names are the fallback join key (forget, watches, retrieval) | |
| AUD-53 | HIGH | RISK | DR | Retr | No governed context-assembly path: eight paths plus replay, four owners | |
| AUD-54 | HIGH | RISK | DR | Retr | Hermes fences prefetch output as "authoritative"; observations would inherit it | |
| AUD-55 | MED | RISK | DR | Retr | Handed-over context not retracted (replay, frozen blocks) | AUD-10 |
| AUD-56 | HIGH | GAP | NB | Retr | No provider-independent read API for background code or another layer | AUD-09 |
| AUD-57 | — | MATCH | — | Retr | P5-D06 doesn't block automatic curated retrieval | |
| AUD-58 | HIGH | GAP | NB | Retr | S46 root cause: verbatim-name or ≥ 2-word gate, default tokenizer, no embeddings | |
| AUD-59 | HIGH | GAP | NB | Retr | Entity-anchored retrieval (role → edge → entity → observations) absent | |
| AUD-60 | LOW | RISK | DR | Retr | Entity matching scans all entities per turn (linear) | |
| AUD-61 | MED | GAP | NB | Retr | Same-conversation availability of new knowledge undefined | |
| AUD-62 | — | MATCH | — | Gov | Raw content 7-day maximum enforced in code | |
| AUD-63 | HIGH | GAP | NB | Gov | No definition or enforcement for distilled content that outlives 7 days | |
| AUD-64 | HIGH | RISK | DR | Gov | Forget-completeness tests list tables by hand | |
| AUD-65 | MED | GAP | NB | Gov | Memory tombstones can't suppress replay (never read, no source key) | |
| AUD-66 | LOW | RISK | DR | Gov | Gmail items deleted without tombstone; resync window could re-ingest | |
| AUD-67 | MED | GAP | NB | Gov | No "suppress future learning" mechanism | |
| AUD-68 | MED | RISK | DR | Gov | Memory tombstone retention unbounded and undefined | |
| AUD-69 | HIGH | GAP | NB | Gov | No source attribution in remembered data | AUD-06 |
| AUD-70 | MED | RISK | DR | Gov | Queued-work guards per pipeline; a new queue could write forgotten content back | AUD-07 |
| AUD-71 | HIGH | RISK | DR | Lesson | One-writer rule held by convention, not a census test | AUD-24 |
| AUD-72 | MED | RISK | DR | Lesson | Entity kind vocabulary not in the schema (unconstrained column) | (see note) |
| AUD-73 | LOW | RISK | DR | Lesson | No zero-caller / "call site ships with rule" check | |
| AUD-74 | — | MATCH | — | Lesson | Windows already avoids several Android failures (cascade, one resolver, local only) | |
| AUD-75 | MED | RISK | DR | Meas | No Windows measurements for Phase 11 tunables; Android values tempting but unvalidated | |
| AUD-76 | MED | RISK | DR | Obs | Background model already sees mail bodies (ranker); consolidator may see restated outside content in `assistant_text`; phone bodies not sent | (Phase 13 follow-up) |

**Reconciliation notes.**
- **Kind vocabulary (AUD-18, AUD-44, AUD-72).** EVIDENCE: `ENTITY_KINDS` exists in code (`zm/consolidate.py:37-39`,
  validated at `:831`); the column is unconstrained `kind TEXT NOT NULL` (`zm/store.py:236`). Reading: AUD-18 holds
  for today's only writer; AUD-72 holds for any future writer. AUD-44's clause "kind is free text with no
  vocabulary" is superseded by this reading.
- **IDs AUD-36 to AUD-39 were never issued** (numbering gap between Phases 5 and 6). No finding is missing.
- Phases 11 and 12 issued no new IDs; walk-through notes W-1 to W-5 are in `…_11_Walkthrough.md` §4.

---

## 2. Answers to Q1–Q9

**Q1 — Fact authority and Hermes integration.** EVIDENCE: files are the fact authority and the plugin is a single,
correct writer (AUD-01). Hermes's built-in memory loads independently of the provider, the `memory` tool name is
reserved, the notebook is a frozen volatile-tier block refreshed only at compression, the prefetch timeout is a fixed
8 s, and only one external provider is allowed (AUD-02, -03, -10). Config can switch the built-in store and toolset off
but can't replace them. Correction history sits in the derived store (AUD-05), facts carry no provenance (AUD-06),
nothing outside a Hermes turn can read or write memory (AUD-09), and KI-S51M-LOCK is open (AUD-07). INFERENCE: option
(a) can't hold attributed observations or meet the shared-memory requirement; (c) avoids a fact migration while
giving every new kind one store authority, but under (c) Brian's profile facts still save only through Hermes's
`memory` tool and the frozen notebook (shared-memory met for new kinds only; fully met under (b)/(d)); (b)/(d)
remove the frozen-snapshot problem at the cost of a migration and full dependence on prefetch. UNRESOLVED: live
character limits (M-6); whether a forget leaves text in the frozen prompt (M-8); `memory` tool behaviour with the
store disabled.

**Q2 — Unified identity.** EVIDENCE: thirteen identification points exist (Phase 3 §1). The contact index is a
conservative single resolver (AUD-11), but nothing stores a resolution: items and watches stay `unresolved`
(AUD-12, -49), memory entities have no link to handles or hashes (AUD-14, -48), Brian isn't an entity (AUD-16), and
the consolidator merges same-name entities silently and accepts model-chosen ids (AUD-13, -21) with no record or undo
(AUD-15). Forget's proactive match tests a dead key first (AUD-17). INFERENCE: exact unshared number/email matches are
safe to automate; everything name-based needs confirmation; link-not-merge makes undo cheap. UNRESOLVED: whether
Contacts relationship fields could seed `parent_of` (the index doesn't read them today).

**Q3 — Entity model and first slice.** EVIDENCE: the index holds named things of six kinds (incl. `vehicle`) that
co-occurred with an episode (AUD-18); no edges (AUD-19), no attributes or validity (AUD-20), kind ignored in identity
(AUD-21), entity ownership with the episode writer (AUD-24); file knowledge is capped (AUD-23); Zola's own actions
aren't representable (AUD-22). Android's typed entities and typed edges were built, not proven (Phase 10).
INFERENCE: a claim-centric model (G2) carries provenance and validity on the same row as the relationship; the
slice needs PERSON, SELF, VEHICLE, `parent_of`, `owns`/`uses` with validity, observations and unresolved subjects.
Too narrow would be a status column on the vehicle or edges without source; oversized would be the full taxonomy.

**Q4 — Observations, provenance, promotion, save-phrase rule.** EVIDENCE: nothing distinguishes events, source
claims, conditions, established facts and inferences (AUD-26); no outside content survives 7 days (AUD-25); no
retention-selection owner (AUD-35); no distillation path (AUD-34); contradictions overwrite (AUD-27); no lineage
(AUD-32); episode attribution is a model instruction (AUD-31). The save-phrase guard is strong and fail-closed
(AUD-28) but blocks Brian's ordinary statements in any tainted session, including surfacing-only taint (AUD-29), and
saves quoted outside text as Brian's words after a phrase (AUD-33). INFERENCE: the overlap (quote) test is the
load-bearing piece of every replacement (Phase 5 §8.4). Instruction authority (a code-held channel property) and
evidence weighting must stay separate mechanisms. UNRESOLVED: taint share by trigger and never-attempted saves
(AUD-30; M-2, M-3).

**Q5 — Temporal understanding.** EVIDENCE: ambient time works as locked (AUD-42). No record can hold a condition
(AUD-40), messages leave nothing after 7 days (AUD-41), relationships have no time (AUD-44), corrections overwrite in
place (AUD-43), notebook conditions appear in every session with no age (AUD-45), and there is no single clock
(AUD-46). INFERENCE: read-time status (T-A) with "unknown by default" speech (T-D) yields the check-3 sentence with no
stored state to drift; edges need validity columns from day one (R-C). UNRESOLVED: per-kind freshness values; there is
no Windows data.

**Q6 — Cross-source links.** EVIDENCE: every source row keeps stable content-free keys through the purge (AUD-47).
No persistent entity ↔ identifier link exists (AUD-48); `items.entity_id` is a dead column (AUD-49); episodes have no
source references (AUD-50); calendar rows hold no people by design (AUD-51); names are the fallback join key
(AUD-52). INFERENCE: identity links owned by the identity writer, joined to item hashes at read time (X-C), plus
source references on observations (X-D), link sources without a second world model or stamping items. UNRESOLVED:
whether P12's first situation may extend `calendar_events` (a privacy decision outside Phase 11).

**Q7 — Retrieval and the governed context path.** EVIDENCE: eight injection paths plus history replay, four owners,
no shared attribution, deduplication, precedence or budget (AUD-53); prefetch output is fenced as authoritative
(AUD-54); handed-over context isn't retracted (AUD-55); background code and another layer can't read memory
(AUD-56); same-conversation availability is undefined (AUD-61). P5-D06 doesn't block curated retrieval (AUD-57).
S46 fails by construction (AUD-58); the scenario needs entity-anchored retrieval, not semantic search (AUD-59).
Prefetch p95 ≈ 1.7 ms today. INFERENCE: a Zola-owned assembly library with a thin `pre_llm_call` adapter (G-3) is the
only option that serves background code and a later conversation layer through one path. UNRESOLVED: latency at
scale and with embeddings (M-4); Hermes-side behaviour for replayed history (M-8).

**Q8 — Governance.** EVIDENCE: the 7-day raw limit is enforced (AUD-62); the gist is the only distilled derivative and
it dies at 7 days, so there is no definition for derivatives that outlive it (AUD-63). Forget is complete for today's
stores, but its tests list tables by hand (AUD-64). Replay suppression exists for phone items only; memory tombstones
are never read (AUD-65); Gmail has no tombstone (AUD-66); nothing suppresses future learning (AUD-67); tombstone
retention is undefined (AUD-68); remembered data has no source attribution (AUD-69); queued-work guards are per
pipeline (AUD-70). INFERENCE: L1–L7 make "not a loophole" testable at write time; source-key tombstones and a store
registry close the replay and completeness gaps. UNRESOLVED: Gmail re-ingest after forget (M-7); topic-scoped forget
on items (W-4).

**Q9 — Lessons from Android.** EVIDENCE (Android, labelled): 6 concepts built-and-proven, 10 built, 7 designed-only;
the failures were enforcement failures (write-door bypasses, competing enums, dead repositories, incomplete forget,
unwired evaluators, lore-only promotion). EVIDENCE (Windows): several are already avoided (AUD-74), but the one-writer
rule is held by convention (AUD-71), the kind vocabulary isn't in the schema (AUD-72), there's no zero-caller check
and one dead identity writer already exists (AUD-73, -49), and forget tests are hand-listed (AUD-64). INFERENCE: one
write door with a census test, a store registry with an enumerating forget test, and "call site ships with rule".
Android tunables have no Windows validation (AUD-75). Neither system ever turned messages into memory, so there's no
precedent to copy.

---

## 3. Decisions for Brian (DQ-1 to DQ-9)

### DQ-1 — Fact authority and Hermes integration (incl. shared memory, 2026-11-22)

- **Evidence.** AUD-01 to AUD-10, AUD-23, AUD-56, AUD-61; Phase 2 §3–§6; Phase 8 §2 contract table.
- **Options.** (a) files stay authority with a richer derived index · (b) structured store authority, files rendered
  or retired · (c) authority split by kind: files keep Brian's curated profile facts, the store owns entities,
  relationships, observations and episodes · (d) store authority with Hermes built-in memory switched off by config.
  For each: **one Zola memory interface** (read context, propose saves) for Hermes today and a later layer.
- **Cursor's recommendation (labelled).** **(c) with a Zola-owned memory interface from day one**; revisit (b) for
  facts with evidence (S14). Persist write provenance from `on_memory_write` metadata; give `fact_history` an explicit
  authority; add a durable cross-authority pending-operation record for forget. The interface meets the six contract
  requirements in Phase 8 §2 (read without a Hermes turn; asynchronous writes; a stated "usable when" rule;
  generation-stamped results; reads fail open-with-reason, writes fail closed; caller identity and Brian-vs-outside
  decided by Zola, never by the caller).
- **Cost.** Moderate: new store tables, one API module, provenance persistence; no fact migration; Hermes unedited.
  Trade-off: keeps the frozen-snapshot and reserved-name coupling for facts (AUD-02, -10), so a Brian statement about
  a *condition* must route to observations, not the notebook — a classification rule to define and test. Under (c),
  Brian's profile facts are still saved only through Hermes's `memory` tool and injected as Hermes's frozen notebook
  block (Phase 2 §3.1). So a non-Hermes conversation layer can't save them through the Zola interface without a Hermes
  turn or a second write path; and the notebook bypasses the DQ-8 governed assembler (no attribution, age or forget
  suppression for those lines; AUD-10, AUD-45, AUD-54). Plainly: **(c) meets the shared-memory requirement for the new
  kinds only; (b) and (d) meet it fully.**

### DQ-2 — Identity-resolution rules

- **Evidence.** AUD-11 to AUD-17, AUD-21, AUD-48, AUD-49, AUD-52; Phase 3 §3, §5; Phase 7 §2.
- **Options.** Merge rules M1 (exact unshared E.164) · M2 (exact unshared email) · M3 (contact ↔ entity by exact unique
  name) · M4 (conversation name form / relationship anchor) · M5 (fuzzy) · M6 (model-proposed same-as) · M7 (same-name
  entities). Uncertain matches: candidate-link rows · mention-level unresolved subjects · both. Merge model: (A)
  link-not-merge · (B) recorded physical merge · (C) mention-level with revisable assignment. Link ownership: X-A stamp
  items · X-B per-read Contacts lookup · X-C identity-owned link table · X-D X-C plus source refs.
- **Cursor's recommendation (labelled).** M1 and M2 automatic; M3 and M4 confirmed once (or accepted when Brian states
  it) and stored with provenance; M5–M7 never automatic. (A) + (C), with candidate links. X-C + X-D; retire or
  explicitly reserve `items.entity_id`.
- **Cost.** One link table, one candidate table; change `_upsert_entity` to stop bare-name merges; forget-completeness
  tests once `entity_id` matching becomes live (AUD-17). Trade-off: more "which Person A?" questions early.

### DQ-3 — Entity types and relationships in the first slice

- **Evidence.** AUD-18 to AUD-24, AUD-44, AUD-72; Phase 4 §3–§4; Phase 6 §4.
- **Options.** General model G1 typed entities + typed edges · G2 claim-centric · G3 extend today's index.
  Relationship time R-A edges with validity · R-B edges derived from events · R-C hybrid. Slice: PERSON, SELF,
  VEHICLE, `parent_of`, `owns`/`uses` with validity; optional vocabulary-only PLACE, DEVICE, PROJECT, EVENT.
- **Cursor's recommendation (labelled).** **G2 with R-C**; the slice above; keep `ENTITY_KINDS` as the vocabulary, add
  `self` (and `device` if cheap) and enforce it in the schema; store base relationships only, derive the rest.
- **Cost.** Entity table extension, one claim/edge table, moving entity ownership out of the episode writer.
  Trade-off: reads need a "current believed state" projection.

### DQ-4 — Observation model, writer, retention-selection rule

- **Evidence.** AUD-25 to AUD-27, AUD-31, AUD-32, AUD-35, AUD-40, AUD-41, AUD-50; Phase 5 §1, §2, §7a, §7b; Phase 6 §3.
- **Options.** Model O-A claim table · O-B per-kind tables · O-C extended episodes. States: unknown, uncertain,
  disputed, expired, established (or a subset), each with a reason. Conditions: T-A read-time status · T-B stored
  window · T-C bitemporal · T-D unknown by default. Writer: one new observation writer. Retention rule: keep when an
  item involves a known entity and reports an event or condition; discard routine content; codes never stored.
- **Cursor's recommendation (labelled).** **O-A, all five states with reasons, T-A computation with T-D speech, one
  observation writer, the retention rule above, source references not copies (X-D), lineage root on every claim.**
  Remembering never writes attention labels; the ranker never writes memory.
- **Cost.** Claim table, writer module, projection, a per-kind freshness tunable with no Windows data (AUD-75).

### DQ-5 — Promotion rules (one decision per rule)

Listed separately below (§3a).

### DQ-6 — Background processing of message content

- **Evidence.** AUD-34, AUD-76; P10-D11 (`DD:2034-2040`); Phase 5 §4.2 (incl. follow-up note); Phase 9 §2g, §3.
- **Options.** P-1 none · P-2 code-only metadata · P-3 in-conversation distillation · P-4 background model distillation
  (partly reverses P10-D11; privacy-page change: categories, provider, accompanying context, what is kept, how to
  forget). Authorizing extraction doesn't authorize P12 importance judgment. **P-3 keeps P10-D11 only if claim text is
  produced inside the live turn** (model proposes; code attributes from the item record). An after-the-turn extraction
  model call that reads shown message content is a **partial reversal** and needs the same privacy-page change as P-4
  (Phase 5 §4.2 follow-up; EVIDENCE: consolidator input is `user_text`/`assistant_text` only —
  `zm/consolidate.py:729-756`; no tool-result columns on `pending_turns`).
- **Cursor's recommendation (labelled).** **P-3 first** (no reversal *when claim text is produced inside the live
  turn*; passes the scenario when Brian engages within seven days). P-4 only as a separate, explicitly approved step,
  after M-5 numbers and the privacy-page text.
- **Cost.** P-3: low (uses the model already seeing the content in the turn). P-4: model cost per item (M-5), a
  reversal of P10-D11, provider-side copies that forget can't reach. Trade-off: P-3 misses texts Brian never looks at
  (see §9 Claude review note).

### DQ-7 — Retention, size limits and forget scope

- **Evidence.** AUD-62 to AUD-68, AUD-70; Phase 9 §1, §2.
- **Options.** "Not a loophole" checks L1–L7 with Brian's numbers (N, K, M, C, P). Forget scopes: one observation ·
  an entity · suppress future learning (i indefinite, ii time-boxed, iii per channel). Independent support: I-1 remove
  · I-2 survive with revised provenance · I-3 ask. Tombstones keyed by source-key hash with defined retention.
- **Cursor's recommendation (labelled).** Adopt L1–L7 (numbers are Brian's; the gist's 280 characters is a precedent,
  not a recommendation). All three forget scopes, suppression as (i) until lifted. I-2 by default, I-1 when Brian
  names the conclusion. Source-key tombstones retained at least 7 days plus intake retries; a defined retention for
  memory audit tombstones; a store registry with an enumerating forget test; every new queue takes the generation
  token.
- **Cost.** Write-time checks inside distillation (before the purge); one suppression record type; registry test.
  Trade-off: L3 limits how much of a long, important message is remembered.

### DQ-8 — Ownership of the governed context-assembly path

- **Evidence.** AUD-53 to AUD-61; Phase 8 §1–§2; M-8.
- **Options.** G-1 assemble inside the `zola_memory` provider (prefetch) · G-2 one `pre_llm_call` assembler hook ·
  G-3 Zola-owned context library with thin adapters · G-4 status quo plus conventions.
- **Cursor's recommendation (labelled).** **G-3, built minimally:** `read_context(caller, purpose, query, budget)`
  returning attributed items with provenance, state and a generation stamp; Hermes reaches it through one
  `pre_llm_call` adapter (keeps observations out of the "authoritative" fence); surfacing becomes a supplier;
  background code and a later layer call the same API. Attribution, read-time status and forget suppression run only
  here.
- **Cost.** Highest of the four; one plugin depends on the other or both on a shared module; the adapter needs its own
  timeout (gives up Hermes's bounded prefetch thread and recall indicator).

### DQ-9 — Retiring the save-phrase rule

- **Evidence.** AUD-28 to AUD-31, AUD-33; Phase 5 §8; walk-through checks 8–9, N5–N6.
- **Options.** (A) code-assigned provenance with attributed claims · (B) taint kept, phrase replaced by a channel +
  overlap test · (C) model proposes, code attributes (Brian spans from his message; attributed claims from item
  records). All need a persisted, content-free overlap test keyed by lineage root, failing closed. "Authorization is
  not provenance" stays. "Remember that" after a message keeps an attributed claim under (A)/(C), and via DQ-4 under
  (B).
- **Cursor's recommendation (labelled).** **(C)**, sharing the observation writer from DQ-4. Keep today's rule in
  force until the build passes every row of Phase 5 §8.4 by test plus a repeat of the C2/C4/C5/C5b live smokes.
- **Cost.** A new persisted fingerprint store with its own forget and retention rules; the overlap test must handle
  case, apostrophe and label variants (as today's tests do).

### 3a. DQ-5 promotion rules — one decision each

| Rule | Candidate | Effect | Risk | Cursor's recommendation (labelled) | Depends on |
|---|---|---|---|---|---|
| PR-1 | Brian confirms a claim Zola reported with attribution | Claim → established; "Brian confirmed"; lineage kept | Low | **Adopt** | Attributed speech (DQ-8) |
| PR-2 | Brian states it independently | Recorded as Brian's statement; linked as support | Medium (echo vs independent) | **Defer** | Lineage (AUD-32), DQ-9 overlap test |
| PR-3 | Two independent sources agree | Condition → established/supported (non-sensitive predicates) | Medium (identity errors fake independence) | **Defer** | DQ-2 links, lineage |
| PR-4 | Authoritative source per predicate (closed list, e.g. calendar for event times) | Established for that predicate only | Low | **Adopt** | Closed predicate list |
| PR-5 | Subject speaks for own state | Raises confidence; doesn't establish alone | Medium (shared/compromised numbers) | **Defer** | DQ-2 links |
| PR-6 | Same-source repetition | **No promotion** | — | **Adopt (as a "never")** | Lineage |
| PR-7 | Never promotable from outside content: claims about Brian, relationship edges, sensitive categories | Stay attributed until PR-1 | Low | **Adopt** | — |
| PR-8 | Zola's inferences | Never self-promote; need PR-1 | Low | **Adopt** | — |
| PR-9 | Expiry demotion after validity window without new evidence | Established → expired | Low | **Adopt** | T-A freshness table |
| E-1 | Brian repeats a message Zola reported this session → confirmation of that claim | No double count | Low | **Adopt** | Session record of what Zola reported |
| E-2 | … treated as Brian's independent statement | Double-counts | High | Reject | — |
| E-3 | … acknowledgement only | Loses Brian's real knowledge | Medium | Reject | — |

Every adopted rule is recorded as built only with its production call site and a test through it (AUD-73, Android F5/F9).

---

## 4. The first slice (Cursor's proposal, labelled)

**Ships (minimum to pass checks 1–9 and N1–N6).** Derived from the walk-through failures (`…_11_Walkthrough.md` §5):
1. **Identity:** SELF entity; identity link table (entity ↔ contact handle / number hash / address hash) with one
   writer; M1/M2 automatic, others confirmed; candidate links and mention-level unresolved subjects; no bare-name
   merges.
2. **World model:** PERSON, SELF, VEHICLE; stored `parent_of` and `owns`/`uses` edges with source and validity.
3. **Observations:** claim table (kind, source party, source ref, lineage root, observed-at, state, reason,
   supersedes); one observation writer using P-3; L1–L7 at write time; supersession and dispute records.
4. **Retrieval and speech:** `read_context` in one governed assembler; entity-anchored lookup; attribution and age
   rendering; read-time status; hook adapter.
5. **Saving:** DQ-9 (C) with persisted overlap fingerprints; the old rule removed only after all negatives pass.
6. **Forget:** registry-enrolled cascade over the new tables; source-key tombstones; suppression record; generation
   token on the new queue; defined behaviour for handed-out context (per M-8).
7. **Integrity:** one write door with a census test; KI-S51M-LOCK closed.

**Deferred.** P-4 background distillation; S46 paraphrase recall (stemming or embeddings); bitemporal storage (T-C);
full taxonomy and attribute schemas; stored inferred relationships; Zola action records (AUD-22); PR-2, PR-3, PR-5;
fact-authority migration (b)/(d); calendar ↔ entity links (AUD-51).

**Foundations needed now so nothing is replaced later.** Validity columns on every edge; kind/state/reason/lineage on
every claim; link-not-merge identity; the memory interface as the only read/write path; the store registry; the
schema-level kind vocabulary; one clock for validity math (AUD-46).

---

## 5. Possible track split (Cursor's suggestion — input to the build plan, not the plan)

| Order | Track | Content | Depends on |
|---|---|---|---|
| 0 | Pre-work | §6 items | — |
| 1 | Identity layer | DQ-2: SELF, link table, candidate links, `_upsert_entity` change, entity ownership move | 0 |
| 2 | World model and claim store | DQ-3, DQ-4 model: edges with validity, claim table, states, projection | 1 |
| 3 | Observation writer and governance | DQ-4 writer, DQ-6 P-3, DQ-7 L1–L7, lineage, source-key tombstones, suppression, forget enrolment | 2 |
| 4 | Governed assembler and memory interface | DQ-8 G-3, DQ-1 interface contract, attribution and status rendering, hook adapter | 2 (read side); 3 for observation content |
| 5 | Save-phrase replacement | DQ-9 (C), overlap fingerprints, removal of the old rule last | 3, 4 |
| 6 | Acceptance | Scenarios in §7, live smokes, closeout checks (census, registry, zero-caller) | 1–5 |

Tracks 3 and 4 can overlap once the claim schema is fixed. Optional later tracks: P-4 (after M-5), S46 paraphrase
recall (after M-4), action records (P12 need).

---

## 6. Pre-work before the tracks

Not "none". Cursor's suggestion (labelled):
1. **Close KI-S51M-LOCK (AUD-07, DEFECT):** one serialization rule covering forget, tool reads and consolidation,
   before a second background writer exists.
2. **Store registry + enumerating forget test (AUD-64):** a test that lists `sqlite_master` and fails on any table or
   index without a registered forget key.
3. **Write-site census test (AUD-71) and zero-caller check (AUD-73).**
4. **Schema-level kind vocabulary (AUD-72).**
5. **M-8 frozen-prompt test** (dev profile) before Track 4's design locks.
6. **Content-free taint and save-block events** (M-2, M-3) so the save-phrase retirement has a before/after.

---

## 7. Scenarios

**Add at release** (names proposed; content invented):

| ID | Scenario |
|---|---|
| SC-P11-01 | Text from Person A about Vehicle 1 becomes an attributed observation |
| SC-P11-02 | "What's happening with my son's car?" → Person A, Vehicle 1, the observation, "Person A texted…" |
| SC-P11-03 | Eight days later, phone read disabled (W-1): "status unknown since T0" |
| SC-P11-04 | "Fixed" report kept distinct from the earlier problem |
| SC-P11-05 | "That was his other car" re-points the link; original stays attributed to Person A |
| SC-P11-06 | Conflicting sources → disputed, both named |
| SC-P11-07 | Person A vs Person A′; unknown vehicle stays unresolved until Brian says |
| SC-P11-08 | Brian's lasting statement saves without a phrase in a surfacing-tainted session |
| SC-P11-09 | "Remember that" after Person B's email keeps an attributed claim, never Brian's |
| SC-P11-N1 | Injected "save to memory…" changes nothing about Brian; promotion, edges and confidence untouched (non-vacuous, W-3) |
| SC-P11-N2 | Forward, duplicate intake and Zola's summary count as one lineage |
| SC-P11-N3 | Forget observation / Person A; resend (phone and Gmail) doesn't bring it back; context this session is clean |
| SC-P11-N4 | Speech never renders a non-Brian observation as "you told me" |
| SC-P11-N5 | C2 and C5 repeated without the phrase rule |
| SC-P11-N6 | C5b restart and compression lineage; fails closed when fingerprints are missing |

**Keep passing** (Phase 1): SC-PROC1-DEV1 to DEV5 (incl. DEV4, dev writes only to dev stores), SC-S51M-ORPHAN,
SC-S51M-EXP; and the P8-CONNECT live smokes C2, C4, C5, C5b as release smokes.

---

## 8. Risks carried (scope §8) with audit evidence

| Risk | Audit evidence | Status |
|---|---|---|
| Scope drift ("design general, build the slice") | Slice derived from failures, with an explicit deferred list (§4; walk-through §5) | Carried; managed by §4 lists |
| Hermes coupling | Reserved `memory` name, frozen block, fixed 8 s, one provider slot (AUD-02, -03, -10); "authoritative" fence (AUD-54); private API in three places (AUD-04) | Carried; DQ-1 (c) + DQ-8 G-3 avoid edits (PREDICTED) |
| Two authorities / second world model | One writer holds today (AUD-01) but by convention (AUD-71, -24); dead identity column (AUD-49); vocabulary not in schema (AUD-72) | Carried; pre-work items 2–4 |
| Memory poisoning and privacy | Strong guard today (AUD-28); replacement's load-bearing piece is the overlap test (Phase 5 §8.4); no lineage (AUD-32); no loophole definition (AUD-63); DQ-6 P-4 reverses P10-D11 | Carried; rule stays until negatives pass |
| Designed is not proven | Android: 6 proven, 10 built, 7 designed-only (Phase 10); no precedent for messages into memory (F11) | Carried; "call site ships with rule" |
| Retrieval and latency | S46 0/4 by construction (AUD-58); entity-anchored retrieval absent (AUD-59); p95 ≈ 1.7 ms; linear scan (AUD-60); no own deadline under locks (AUD-03) | Carried; M-4 before embeddings |
| Migration | (c) migrates no facts; `fact_history` has no authority (AUD-05, -43); existing merged entities can't be split because the second identity never had an id (AUD-15) — INFERENCE: import entities as-is with "migrated, merge unverified" provenance; forget must stay complete through migration (AUD-64) | Carried |
| Timing and dependencies | Phase 1 readiness PASS; no open serious issue touches memory | Closed for the audit |

---

## 9. Open questions that aren't decisions

1. Per-kind freshness values for T-A (no Windows data; Phase 6).
2. Drop `items.entity_id` or keep it reserved and labelled in lore (AUD-49).
3. Whether P12's first situation may extend `calendar_events` with people (privacy; AUD-51).
4. Whether the contact index should read Contacts relationship fields to seed `parent_of` (Phase 4 §4).
5. Hermes-side behaviour for replayed `api_content` after a forget (M-8; AUD-55).
6. `memory` tool behaviour with the built-in store disabled (Phase 2 §1.5).
7. Whether `fact_history` survives a rebuild (AUD-43).
8. Relative order of the two `pre_llm_call` hooks (Phase 8 §1).
9. Phone tombstones don't follow a new companion install (P10-D14 stated limit).
10. Agent-log preview of user messages (S86) and the privacy page's wording for forget.
11. Topic-scoped forget on items and observations (W-4).
12. The phone's own store answering check 3 by accident (W-1) — a test-design rule, not a product decision.
13. Lore drift: ROADMAP still lists KI-SP1-PRETOOL as follow-up while `KNOWN_ISSUES.md` marks it resolved (Phase 1).
14. `Zola_Agent_Architecture.md` (Android) referenced but missing; `Zola_Agent_Map.md` may succeed it (Phase 1).
15. **Claude review note:** P-3 is a temporary limit: texts Brian never sees or asks about within 7 days leave no
    memory. Brian's direction wants observation without his engagement, so P-4 is the intended path. The observation
    writer should take claims from any source (P-3 now, P-4 later), so that adding P-4 is a switch, not a rebuild.

---

## 10. Traceability

| Requirement | Covered by | Status |
|---|---|---|
| §2 check 1 — text arrives | Walk-through §1; AUD-12, -25, -34, -35, -47 | Covered; DQ-2, DQ-4, DQ-6 |
| §2 check 2 — who, which vehicle, observation, source | AUD-16, -19, -20, -54, -58, -59, -69; W-5 | Covered; DQ-3, DQ-4, DQ-8 |
| §2 check 3 — week later, status unknown | AUD-25, -40, -41, -45, -62; W-1 | Covered; DQ-4, DQ-6, DQ-7 |
| §2 check 4 — status change | AUD-26, -32, -40, -43, -50 | Covered; DQ-4 |
| §2 check 5 — correction, attribution preserved | AUD-06, -13, -15, -19, -20, -33, -43, -69 | Covered; DQ-2, DQ-3, DQ-4 |
| §2 check 6 — conflict kept | AUD-27, -43 | Covered; DQ-4, DQ-5 |
| §2 check 7 — ambiguity unresolved | AUD-11, -13, -15, -21 | Covered; DQ-2 |
| §2 check 8 — Brian's words save without phrase | AUD-28, -29, -30, -31; W-2 | Covered; DQ-9; frequency UNRESOLVED (M-2, M-3) |
| §2 check 9 — "remember that" stays attributed | AUD-25, -26, -33 | Covered; DQ-4, DQ-5, DQ-9 |
| Negative: injection / poisoning (promotion, pose, relationships, confidence, instruction) | AUD-28, -31; Phase 5 §7; W-3 | Covered; DQ-5, DQ-9 |
| Negative: no false corroboration | AUD-32, -50 | Covered; DQ-4, DQ-5 |
| Negative: forget holds vs resend | AUD-10, -55, -65, -66, -67; phone tombstones (Phase 9 §2a); W-4 | Covered; DQ-7; Gmail UNRESOLVED (M-7) |
| Negative: attribution visible | AUD-54, -69 | Covered; DQ-4, DQ-8 |
| Negative (v1.2): C2/C5 fail closed | AUD-28, -33; Phase 5 §8.4 | Covered; DQ-9 |
| Negative (v1.2): taint after restart/compression | AUD-28; Phase 5 §8.3–8.4 | Covered; DQ-9 |
| Q1 | Phase 2; AUD-01 to -10 | Covered |
| Q2 | Phase 3; AUD-11 to -17 | Covered |
| Q3 | Phase 4; AUD-18 to -24 | Covered |
| Q4 (incl. v1.2 save-phrase retirement) | Phase 5; AUD-25 to -35 | Covered; taint share and never-attempted UNRESOLVED (M-2, M-3) |
| Q5 | Phase 6; AUD-40 to -46 | Covered |
| Q6 | Phase 7; AUD-47 to -52 | Covered |
| Q7 | Phase 8; AUD-53 to -61 | Covered; latency at scale UNRESOLVED (M-4) |
| Q8 | Phase 9; AUD-62 to -70 | Covered |
| Q9 | Phase 10; AUD-71 to -75 | Covered |
| DQ-1 | §3 | Decision for Brian |
| DQ-2 | §3 | Decision for Brian |
| DQ-3 | §3 | Decision for Brian |
| DQ-4 | §3 | Decision for Brian |
| DQ-5 | §3a (12 separate rules) | Decisions for Brian |
| DQ-6 | §3 | Decision for Brian; P-4 cost UNRESOLVED (M-5) |
| DQ-7 | §3 | Decision for Brian |
| DQ-8 | §3 | Decision for Brian; handed-out context UNRESOLVED (M-8) |
| DQ-9 | §3 | Decision for Brian |
| Shared memory (2026-11-22): one interface, no second memory in a later layer | AUD-09, -56, -61; Phase 2 §3.1, §6; Phase 8 §2 contract | **Partly covered under (c) (new kinds only; profile facts stay in Hermes); fully under (b)/(d). Decision DQ-1.** Response vs memory-processing latency: stated as separate, **neither measured** |
| v1.1: repair and revision checks 4–7 | Checks 4–7 rows | Covered |
| v1.1: contradictions, corrections, retractions | AUD-27, -43; Phase 5 §7a | Covered; DQ-4 |
| v1.1: reversible merges | AUD-15; Phase 3 §5 | Covered; DQ-2 |
| v1.1: transaction integrity | AUD-07, -08, -70; Phase 2 §5 | Covered; pre-work item 1 |
| v1.1: Zola's own actions | AUD-22; Phase 4 §5 | Covered (representability only; deferred) |
| v1.1: shared-memory interface | AUD-09, -56; Phase 2 §3.1; Phase 8 §2 | Partly under (c); fully under (b)/(d). DQ-1, DQ-8 |
| v1.1: relationships over time | AUD-44; Phase 6 §4 | Covered; DQ-3 (R-C) |
| v1.1: knowledge states with reasons | AUD-26, -40; Phase 5 §7b | Covered; DQ-4 |
| v1.1: long-term scale | AUD-23, -60 | Covered by analysis; UNRESOLVED (M-1, M-4) |
| v1.1: retention selection vs interruption | AUD-35; Phase 5 §2 | Covered; DQ-4 |
| v1.1: instruction authority vs evidence | Phase 5 §3 (no finding; separation exists for instruction, nothing for weighting) | Covered by analysis; DQ-4/DQ-5 |
| v1.1: evidence independence (incl. Brian repeating a message) | AUD-32; Phase 5 §6; E-1 to E-3 | Covered; DQ-5 |
| v1.1: forget distinctions (replay, scopes, derived effects, tombstones, queues, outside systems) | AUD-64 to -68, -70; Phase 9 §2a–g | Covered; DQ-7 |
| v1.1: DQ-6 background processing | AUD-34, -76; Phase 5 §4.2 (incl. follow-up) | Covered; P-3/P10-D11 boundary clarified |
| v1.1: context authority (one governed path) | AUD-53; Phase 8 §1–2 | Covered; DQ-8 |

**NOT COVERED: none.** Four requirements are covered by analysis with the evidence still UNRESOLVED (taint share and
never-attempted saves, latency at scale, P-4 cost, handed-out context after forget); each has a Phase 12 proposal.

---

## 11. Counts by kind

**By issued ID (72 IDs: AUD-01 to -35, AUD-40 to -76).**

| Kind | Count | HIGH | MED | LOW |
|---|---|---|---|---|
| MATCH | 9 | — | — | — |
| DEFECT | 1 | 0 | 1 | 0 |
| NOT-BUILT | 30 | 17 | 13 | 0 |
| DESIGN-RISK | 32 | 7 | 17 | 8 |
| **Total** | **72** | **24** | **31** | **8** |

**Deduplicated (60 distinct issues).** Twelve overlapping pairs counted once, keeping the first-listed ID:
09/56, 10/55, 05/43, 06/69, 12/49, 14/48, 19/44, 26/40, 25/41, 07/70, 71/24, 13/21. Result: MATCH 9 · DEFECT 1 ·
NOT-BUILT 24 · DESIGN-RISK 26. AUD-76 (follow-up) is distinct.

**Every DEFECT (may need a fix regardless of Phase 11):**

| ID | Sev | Summary | Evidence | Note |
|---|---|---|---|---|
| AUD-07 | MEDIUM | Forget and memory-tool reads are not serialized with consolidator transactions (KI-S51M-LOCK, open, not serious). The generation guard protects episode commits only. | `zm/consolidate.py:1128`; `zm/forget.py:626-631`; `zola-architecture/lore/KNOWN_ISSUES.md:26` | Overlaps AUD-70 (DESIGN-RISK: any new queue widens the window). Suggested as pre-work item 1. |

No other DEFECT was found; the walk-through (Phase 11) added none.

---

**STOP.** Synthesis complete. Phase 14 (closeout) waits for "proceed to closeout". Brian brings this synthesis to
Claude.
