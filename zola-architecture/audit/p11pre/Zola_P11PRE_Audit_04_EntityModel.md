# P11PRE Phase 4 — Entity model and first slice (Q3)

*Audit phase 4 of P11PRE. Diagnostic only. G-PRIVACY: examples use invented placeholders (Person A = Brian's son,
Vehicle 1, Vehicle 2). Labels: EVIDENCE / INFERENCE / UNRESOLVED / PREDICTED. `zm/` = `hermes-plugins/zola_memory/`,
`zw/` = `hermes-plugins/zola_workspace/`.*

Findings in this document: **P11PRE-AUD-18 to P11PRE-AUD-24.**

---

## 1. What the current entity index can represent

**Schema (EVIDENCE, `zm/store.py`):**

| Table | Columns | Lines |
|---|---|---|
| `entities` | `id` (uuid), `name`, `kind`, `created_at` | `:233-239` |
| `entity_aliases` | `entity_id`, `alias` (PK both) | `:241-246` |
| `entities_fts` | `entity_id`, `name` (name + alias surfaces) | `:322-327`; alias rows `zm/consolidate.py:1242-1245` |
| `episode_entities` | `episode_id`, `entity_id` | `:269-273` |

**Kinds.** A fixed enum `ENTITY_KINDS = {person, project, vehicle, place, org, other}` enforced in the consolidator's
JSON schema and validator (`zm/consolidate.py:37-39, 177-180, 828-832`). Kinds are **not** free-form; a `vehicle` kind
exists. Kind is not part of identity: `_upsert_entity` matches by name only (`:1210-1220`).

**Writer.** Only the consolidator, from Brian's turns, during episode commit (`zm/consolidate.py:1166-1174`).
Entities "organize only" (P6-D02, `DESIGN_DECISIONS.md:909-912`).

**Can represent:** a named thing of one of six kinds, with extra surface names, that co-occurred with an episode.

**Cannot represent (EVIDENCE by absence in `zm/store.py:203-327`):**
- any relationship between entities (no edge table): parent, owner, works-at, lives-at;
- Brian or Zola as entities (no SELF);
- attributes (a vehicle's make/model/year; a person's role);
- provenance, confidence or validity on an entity or alias;
- the subject of a fact (facts have no entity link);
- observations or claims (only episode summaries).

---

## 2. Android taxonomy and relationship model (labelled)

| Concept | Label | Evidence (digest) |
|---|---|---|
| 17 typed entities incl. SELF, PERSON, ASSET (vehicles), PLACE, PROJECT, EVENT, ORGANIZATION | **built** (Phase 19); legacy models left alive beside it | §2.3 |
| Roles as typed edges, never a `role` attribute (P19-D-TAX-05) | **built** | §2.3 |
| Typed directed edges with `confidence`, `source` (USER_STATEMENT 1.0 / SYSTEM_INFERRED 0.85 / SYSTEM 0.9), `sourceText`, timestamps | **built** | §2.5 |
| Stored direct edges; extended relationships derived at read time with confidence and path (P19-D02, D04) | **built** | §2.5 |
| Named stored inferences (siblings, reciprocals) with `derivedFrom` (P19-D03, D05) | **built** | §2.5 |
| Truth maintenance: user statement supersedes inference | **built** | §2.5 |
| Edge lifecycle / `lastReinforcedAt` | **not built** (gap found later) | §2.5 |
| Single predicate vocabulary | **failed** (two competing `RelationshipType` enums) | §2.5 |
| Perception → world-graph promotion; promotion flag | **designed-only** ("lore-only", MEM01) | §2.6 |

**Built-and-proven:** none found; the digest records no measurement of how the world model served recall
(takeaway 5).

---

## 3. A general model, and the smallest slice for the 4Runner test

### 3.1 General model options (PREDICTED)

| Option | Shape | Strengths | Weaknesses |
|---|---|---|---|
| G1 Typed entity + typed edge tables | `entity(id, type, …)`, `edge(subject, predicate, object, source_ref, confidence, valid_from, valid_to, derived_from)` | Matches Android's built design; easy read-time traversal | Needs a predicate vocabulary decision |
| G2 Claim-centric (every edge/attribute is a claim row with provenance) | `claim(subject, predicate, object/value, source, state, validity)`; entities are ids + names | One mechanism for relationships, attributes and observations; contradictions and expiry handled uniformly (Q4/Q5) | Reads need projection ("current believed state"); more rows |
| G3 Extend today's index (add kinds + an `entity_links` table) | Minimal change | Cheapest | No provenance/validity; repeats Android's "edges with no lifecycle" gap |

Entity types for the general model: start from the Android list as vocabulary (person, asset/vehicle, place,
organization, project, event, device) but only **create** types the slice uses; adding a type later is a vocabulary
change, not a schema change, under G1/G2 (INFERENCE).

### 3.2 Smallest implementation that proves the 4Runner test (Cursor's inference)

| Element | Why the test needs it | Today |
|---|---|---|
| PERSON entity (Person A) linked to a contact handle | Check 1–2: text arrives from a number → "who is this" | Contact handle exists; no stored link (`…_03_Identity.md` AUD-12/14) |
| SELF / Brian entity | Check 2: "his son" | None (AUD-16) |
| `parent_of` edge Brian → Person A, stored with source "Brian said" | Check 2 | None (AUD-19) |
| VEHICLE/ASSET entity (Vehicle 1) | Check 2: "which vehicle" | `vehicle` kind exists; no attributes |
| `owns` / `uses` edge Person A → Vehicle 1 with validity | Checks 2, 5 ("his other car") | None |
| Observation/claim rows attached to Vehicle 1, source = Person A's text | Checks 2–4, 6 | None (see `…_05_Observations.md`) |
| Mention-level unresolved subject | Check 7 (unknown vehicle) | None |

**Too narrow (would force redesign):** edges without source/validity; a `vehicle_status` column on the vehicle;
relationships stored as text in facts; merging by name (AUD-13). **Oversized:** all 17 types with attribute schemas,
stored sibling/extended-family inference, a full temporal engine, semantic embeddings (unless S46 evidence needs them).

---

## 4. Stored vs derived relationships

Project principle (P12 AD-02): durable, evidenced base relationships may be stored; derived ones are inferred at read
time.

| Relationship | Stored or derived (candidate) | Evidence required |
|---|---|---|
| Brian `parent_of` Person A | Stored | Brian's statement, or confirmed Contacts relationship field (UNRESOLVED whether the contact index reads it; `zw/contact_index.py:242-256` builds name/numbers/emails only) |
| Person A `owns` Vehicle 1 | Stored, with validity | Brian's statement or a confirmed claim |
| Brian `grandparent_of` X | Derived at read time | Two stored parent edges |
| "Vehicle 1 belongs to Brian's family" | Derived | Ownership + parent edges |
| "Person A's car is broken" | Not a relationship: an observation/condition | See Phase 5 |

Today: nothing is stored and nothing is derived (EVIDENCE: no edge table). Android's sibling exception shows any
stored inference needs `derivedFrom` lineage (digest §2.5).

---

## 5. Zola's own actions (representability only)

| State | Example | What exists today | Evidence |
|---|---|---|---|
| Brian's **request** | "send this email" | User text in transcript (`state.db`); `pending_turns.user_text` for Brian turns | `zm/store.py:284`; `zm/provider.py:288-297` |
| Zola's **intention** | draft prepared | `PendingDraft` (in memory, per session, TTL) | `zw/send_gate.py:61-73` |
| Authorization | Brian's passphrase on a reviewed draft | `Authorization`, `SendGrant` (in memory) | `zw/send_gate.py:76-98, 404-411` |
| **Attempt** | send tool call | `gmail_send_draft_handler` | `zw/gmail.py:1017, 1139` |
| **Confirmed** result | tool returned success | Tool result in transcript; `send_gate` metadata log event (decision, handle hash, count, no content) | `zw/send_gate.py:438-460` |
| **Downstream claim** | recipient received it | Not represented | — |

**What memory records.** The consolidator sees only `user_text` and `assistant_text` of each pending turn
(`zm/store.py:281-292`; `zm/consolidate.py:729-750`) — no tool calls or tool results. An episode summary may therefore
say Zola "sent" something on the strength of her reply text alone (INFERENCE from the inputs; no validation step
checks a summary claim against a tool outcome in `zm/consolidate.py:759-945`).

| Option | Keeps the five states apart? (PREDICTED) |
|---|---|
| G1 + an `action` entity type | Partly: needs a state field and an evidence ref |
| G2 claim-centric | Yes: request = claim by Brian; intention = Zola inference; attempt = event; confirmed = event with tool-result ref; delivery = separate claim needing its own evidence |
| G3 | No |

Nothing here is required by the 4Runner slice; it is a representability check for P12 (proactive) and later autonomy.

---

## 6. Scale (five years)

| Concern | Today | Implication (INFERENCE) |
|---|---|---|
| Entities/relationships in the thousands | Flat files capped at 4400 + 4000 characters (`MEMORY_CONVENTIONS.md:22-32`) | Files cannot hold a world model; any option keeping entity knowledge in files fails at scale |
| Accumulated observations, expired conditions, history | No observations; `fact_history` grows unbounded | Need state-based retrieval filters (expired/superseded excluded) and compaction |
| Index growth | SQLite FTS5; episode search `LIMIT 50` by bm25 (`zm/retrieve.py:283-287`) | FTS scales to this size; relevance, not speed, is the limit |
| Retrieval relevance | Lexical + entity-name hits (`zm/retrieve.py:207-300`); S46 associative recall 0/4 | Entity/edge-scoped retrieval needed before volume grows |
| Maintenance | Consolidation on quiet timer; WAL sanitize after erase (`zm/consolidate.py:401-461`; `zm/store.py:330`) | Purge of expired observations and tombstone retention need owners (Phase 9 of this audit) |
| Storage cost | Local SQLite | Small at this scale |

Option G3 and any file-authority option for entities could not reasonably reach this scale (INFERENCE). G1/G2 on
local SQLite can (PREDICTED), subject to retrieval-quality evidence.

---

## 7. Findings

**P11PRE-AUD-18 [MATCH] — The entity index already has a fixed kind vocabulary that includes vehicles.**
Severity —. `ENTITY_KINDS` (`zm/consolidate.py:37-39`) is enforced in schema and validation (`:177-180, 828-832`). A
first slice can extend it rather than introduce types from nothing. EVIDENCE.

**P11PRE-AUD-19 [GAP] NOT-BUILT HIGH — No relationship edges of any kind.**
No table links entity to entity (`zm/store.py:203-327`); parent and ownership — the minimum for check 2 — cannot be
stored or derived. EVIDENCE.

**P11PRE-AUD-20 [GAP] NOT-BUILT MEDIUM — Entities carry no attributes, provenance, confidence or validity.**
`entities(id, name, kind, created_at)` only (`zm/store.py:233-239`); aliases have no source. Vehicle 1 vs Vehicle 2
("his other car", check 5) cannot be told apart except by name. EVIDENCE.

**P11PRE-AUD-21 [RISK] DESIGN-RISK MEDIUM — Kind is ignored in identity, so a person and a vehicle with one name collapse.**
`_upsert_entity` looks up by name/alias only (`zm/consolidate.py:1210-1220`). See also AUD-13. EVIDENCE.

**P11PRE-AUD-22 [GAP] NOT-BUILT MEDIUM — Zola's own actions are not representable in memory; episode text can assert outcomes without tool evidence.**
Draft/authorization state is in-memory only (`zw/send_gate.py:61-98`); the outcome is a metadata log line
(`:438-460`); the consolidator sees no tool results (`zm/consolidate.py:729-750`). Representability gap for P12
(proactive). EVIDENCE + INFERENCE.

**P11PRE-AUD-23 [RISK] DESIGN-RISK MEDIUM — File-held knowledge cannot scale to a five-year world model.**
Notebook caps (`MEMORY_CONVENTIONS.md:22-32`) and lexical retrieval (`zm/retrieve.py:283-287`; S46 0/4). Any option
that keeps entities or relationships in the files is bounded by these. INFERENCE.

**P11PRE-AUD-24 [RISK] DESIGN-RISK LOW — Entities are owned by the episode writer.**
The consolidator is the only entity writer (`zm/consolidate.py:1166-1174`). A Phase 11 observation writer or identity
linker that also creates entities would make two writers for one table unless ownership is reassigned (P6-D02;
Android DWA lesson, digest §2.2). INFERENCE.

---

## 8. Three-way view

| Capability | Android intent | Windows reality | Future need | Gap |
|---|---|---|---|---|
| Typed entities | 17 types, built | 6 kinds, enum (AUD-18) | Person, vehicle, place, device, project, event | Extend |
| Typed edges with source/confidence | built | none (AUD-19) | Parent, ownership for check 2; AD-02 | NOT-BUILT |
| Read-time derived relationships | built | none | AD-02 | NOT-BUILT |
| Action states | — | in-memory gate only (AUD-22) | P12 actions (P12-D04) | NOT-BUILT |
| Five-year scale | Firestore (not comparable) | files + FTS (AUD-23) | Thousands of entities | DESIGN-RISK |

## DQ-3 — Entity types and relationships in the first slice (for Brian)

**Question.** Within a general model, which entity types and relationships ship in Phase 11?

**Options.**
- General model: G1 typed entities + typed edges; G2 claim-centric (relationships and observations as claims with
  provenance and validity); G3 extend today's index.
- First slice: PERSON, SELF/Brian, VEHICLE (asset), `parent_of` (stored, Brian-stated), `owns`/`uses` (stored, with
  validity), observations attached to entities, mention-level unresolved subjects.
- Optional now or deferred: PLACE, DEVICE, PROJECT, EVENT as types (vocabulary only); action records (P12).

**Evidence.** AUD-18 to AUD-24; scope §2 checks 1–7; P12 AD-02; Android digest §2.3–2.5.

**Cursor's recommendation (labelled).** G2 (claim-centric), which carries Q4 provenance and Q5 validity in the same
row as the relationship, with the first slice above. Keep the existing kind enum as the type vocabulary and add `self`
(and `device` if cheap). Store base relationships only; derive the rest at read time. Cost: one entity table
extension, one claim/edge table, one link table (DQ-2), and moving entity ownership out of the episode writer.
Trade-off: reads need a "current believed state" projection, which is more code than G1 for simple lookups.
