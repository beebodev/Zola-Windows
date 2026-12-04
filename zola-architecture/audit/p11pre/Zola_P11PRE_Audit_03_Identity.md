# P11PRE Phase 3 — Unified identity (Q2)

*Audit phase 3 of P11PRE. Diagnostic only. G-PRIVACY: examples use invented placeholders (Person A, Person B,
Vehicle 1). Labels: EVIDENCE / INFERENCE / UNRESOLVED / PREDICTED. `zm/` = `hermes-plugins/zola_memory/`,
`zw/` = `hermes-plugins/zola_workspace/`.*

Findings in this document: **P11PRE-AUD-11 to P11PRE-AUD-17.**

---

## 1. Every place a person is identified today

| # | Place | Identifier kind | Evidence |
|---|---|---|---|
| 1 | P10 contact index (`Person`) | `handle` = `"c_"` + 16 hex of a hash of the Contacts resource name; `display_name`; E.164 `numbers` + `number_hashes`; `emails` + `email_hashes` | `zw/contact_index.py:47-58, 190-193, 206-240` |
| 2 | Contact index lookups | by name (exact / compact / bounded fuzzy), by number hash, by email hash | `zw/contact_index.py:103-188, 390-403, 543-592` |
| 3 | Shared-number handling | numbers owned by >1 contact are excluded from a person's canonical numbers; two owners → neither returned | `zw/contact_index.py:88-89, 527-529, 594-603` |
| 4 | Email address hashes | `address_hash` on `items.sender_address_hash`, loop `address_hashes_json` | `zw/proactive_store.py:145-147, 627, 785`; `zw/address_hash.py` |
| 5 | Phone-number hashes | `phone_ids.hash(canonical)` → `items.sender_address_hash` for SMS/MMS; phone index `idx_items_phone_sender` | `zw/proactive_store.py:701, 1236-1242` |
| 6 | Item sender resolution columns | `items.entity_id`, `items.contacts_handle`, `entity_resolution ∈ {memory_entity, contacts_handle, unresolved}` | `zw/proactive_store.py:629-632`; writer `set_sender_resolution` `:1450-1496` |
| 7 | Memory entities and aliases | `entities(id uuid, name, kind)`; `entity_aliases(entity_id, alias)`; created by the consolidator from Brian's turns | `zm/store.py:233-246`; `zm/consolidate.py:1201-1246` |
| 8 | Phase 9 `forget_subject` | matches items/loops by `entity_id`, by address hashes, or by display-name hit (non-phone rows) | `zw/proactive_store.py:3502-3565, 3664-3672` |
| 9 | Phase 10 watches (loops) | `address_hashes_json`, `sender_display_name`, `name_source ∈ {mail, contacts_ticket, brian_message, contacts_index}`; `entity_id` column | `zw/proactive_store.py:773-798`; callers `zw/loops.py:435-445, 806-816` |
| 10 | P10-D18 one person resolver | the contact index is the single resolver; Contacts is its only source (temporary limit) | `zola-architecture/lore/DESIGN_DECISIONS.md:2096-2100` |
| 11 | Forget bridge memory → contacts | at forget time an entity's **name** is looked up in the contact index to collect hashes | `zm/forget.py:1400-1422, 1616-1658` |
| 12 | Phone tombstones | per-number content-free tombstones | `zw/proactive_store.py:706` |
| 13 | Brian himself | not an entity; "Brian's conversation" = `platform == "tui"` + empty parent + permit | `zm/forget.py:296`; `zw/turn_context.py:133-199` |

---

## 2. Links that exist, links that are missing, and where ambiguity arises

### 2.1 Existing links (EVIDENCE)

- Contact `handle` ↔ numbers ↔ emails (one `Person`), `zw/contact_index.py:47-89`.
- Item sender ↔ contact: computed **at read time** by number/email hash (`resolve_person_by_phone_hash` /
  `resolve_person_by_email_hash`, `zw/contact_index.py:577-592`); not stored.
- Memory entity ↔ contact: only by **name**, only at forget time (`zm/forget.py:1400-1422`).

### 2.2 Missing links (EVIDENCE)

- `items.entity_id` / `items.contacts_handle` are never written in production. `set_sender_resolution` is defined at
  `zw/proactive_store.py:1450` and called only by tests (`zm/tests/test_p9_store_forget.py`,
  `zw/tests/test_p9_store.py`, `zw/tests/test_p9_rank.py`). All production rows stay `unresolved` (INFERENCE from the
  insert path `zw/proactive_store.py:916-941, 1262-1287`).
- `loops.entity_id` is never passed by the two production `insert_loop` callers (`zw/loops.py:435-445, 806-816`).
- Memory entity ↔ contact handle: no column or table.
- Memory entity ↔ fact: no link (facts are text only; `zm/store.py:203-214`).
- Conversation-only name forms (a nickname Brian uses) → contact: no alias table outside memory; memory aliases are
  not consulted by the contact index.

### 2.3 Where ambiguity arises today

| Case | Contact index | Memory entities |
|---|---|---|
| Two contacts with one name | returns several; callers must ask (`zw/contact_index.py:543-553`) | **merged silently** — `_upsert_entity` reuses the first row whose case-folded `name` or alias matches, regardless of `kind` (`zm/consolidate.py:1210-1220`) |
| Shared / family number or address | number excluded from both people; neither named (`:594-603`) | n/a |
| Person with no contact | unknown to resolver; items stay `unresolved` | entity may exist by name only |
| Name form used only in conversation | fuzzy match may hit; fuzzy must be confirmed before watch/forget (`:550-552`; P10-D13) | a different surface creates a **new** entity unless the model passed an existing id or an alias |
| Model-chosen identity | n/a | the consolidator model may pass `existing_id`, which is accepted as-is (`zm/consolidate.py:1208-1209`) |

---

## 3. Candidate merge rules (for DQ-2)

Rules are candidates for Brian; risks are PREDICTED.

| # | Rule | Automatic or confirm | Risk |
|---|---|---|---|
| M1 | Exact E.164 match of an unshared number → that contact | Automatic | Low. Shared numbers already excluded. Number reassignment (carrier recycles a number) would misattribute old/new owner. |
| M2 | Exact email-address hash match of an unshared address → that contact | Automatic | Low–medium. Family/shared mailboxes; role addresses (an office address). |
| M3 | Contact ↔ memory entity by exact unique display-name match, same kind = person | Confirm once, then store the link | Medium. Same-name people; display names change. |
| M4 | Conversation name form (nickname, "my son") → entity | Confirm, or accept when Brian states it ("Person A is my son") | Medium. Relationship anchors need a SELF/Brian entity (see `…_04_EntityModel.md`). |
| M5 | Fuzzy name → contact | Always confirm (already P10-D13 for watches/forget) | High if automatic. |
| M6 | Model-proposed "same as entity X" | Never automatic; becomes a candidate link with reason | High: today it is automatic (AUD-13). |
| M7 | Two memory entities with the same name | Never auto-merge; separate until evidence or Brian | Today they always merge (AUD-13). |

**Holding an uncertain match without guessing (scope §2 check 7).** PREDICTED options:
(i) a `candidate_link(entity_a, entity_b_or_contact, reason, evidence_ref, status=pending)` row that retrieval ignores
and speech can raise as a question; (ii) mention-level resolution: each observation keeps its raw surface form and an
`unresolved` subject until linked; (iii) both. Today neither exists: the contact index asks and stores nothing; the
memory index merges.

---

## 4. Android identity design (labelled)

| Concept | Label | Evidence (digest) | Fit for Windows |
|---|---|---|---|
| Exact-match resolver failing closed on duplicates; alias map; deterministic ids | **built** | §2.4 | Fits; Windows contact index already does this for Contacts. Memory side does the opposite today. |
| Relationship anchors ("my wife", "Person A's car" → ownership edge) | **built** | §2.4 | Needed for check 2 ("his son"); requires SELF + edges. |
| SELF entity; user bond as an edge | **built** (Phase 19) | §2.3 | Fits; Windows has no Brian/SELF entity. |
| 17-type taxonomy, roles as edges | **built** | §2.3 | See `…_04_EntityModel.md`. |
| Same-name disambiguation, clarification options with entity ids | **designed-only / not built** | §2.4 (P29-SGR) | Windows needs it; no Android mechanism to copy. |
| `ContactRelationshipIndex` across Gmail, calendar, memory | **designed-only** (deferred) | §2.4 | Windows contact index is the closer working base. |
| Cross-domain correlator | **built**, names only | §2.4 | Cautionary: name-only linking is what Windows memory does now. |

No Android identity mechanism is **built-and-proven** by measurement (digest takeaway 4: "Unified identity is also new
ground"). Lesson: suffixed ids from name collisions could not be reunited (§2.4); reversible links are needed from the
start.

---

## 5. Undoing a wrong merge

Scenario (invented): two different people both named Person A were merged into one entity; observations about each
now hang off it.

| Requirement | Today: memory entities | Today: contact index | What is missing |
|---|---|---|---|
| Original identifiers kept | No. Merge happens by reusing one `entities.id`; the second person never had an id (`zm/consolidate.py:1210-1220`). Surface form survives only inside episode text. | Yes. Each Contacts entry keeps its own stable handle (`zw/contact_index.py:190-193`). | Mention-level records with raw surface + source; merge as a separate record, not an id reuse. |
| Observations/claims reassigned | No mechanism; `episode_entities` has no provenance of why a link was made (`zm/store.py:269-273`). | n/a (nothing stored per person) | Link rows carry `reason`, `source`, `created_by`; reassignment re-points them. |
| Inferred relationships recalculated | No relationships exist. | n/a | Derived relationships at read time; stored ones with `derivedFrom`. |
| Retrieval stops mixing them | Entity FTS hits pull every episode of the merged id (`zm/retrieve.py:207-224`). | n/a | Retrieval keys on post-split ids. |
| Forget works on each after the split | Forget-by-entity deletes the whole merged entity (`zm/forget.py:1616-1658, 1816-1846`); forget-by-name matches both. | Contact forget uses hashes of one contact (`zm/forget.py:1400-1422`). | Per-entity forget after split; tombstones per id. |
| Merge recorded and reversible | No merge record, no history. | No merge concept. | `merge(id_a, id_b, by, reason, at)` + `unmerge` that restores links. |

**Options (PREDICTED).** (A) Never merge entities; link them with an `identity_link` row (`same_as`, status,
evidence) and resolve at read time — reversal = delete the link. (B) Merge physically but keep a `merge_record` and
per-link provenance so `unmerge` can re-point. (C) Mention-level storage (every observation keeps its raw subject
surface and source identifiers), with entity assignment as a revisable layer above. (A) and (C) reverse cheaply; (B)
is cheaper to read but costs a correct unmerge implementation and tests.

---

## 6. Findings

**P11PRE-AUD-11 [MATCH] — The P10 contact index is a conservative single resolver.**
Severity —. Shared numbers name neither person, ambiguous names return several and callers ask, fuzzy needs
confirmation before watch/forget, handles are stable and content-free in logs (`zw/contact_index.py:47-58, 88-89,
527-603`). Matches P10-D18 and the "never guess" principle. EVIDENCE.

**P11PRE-AUD-12 [GAP] NOT-BUILT HIGH — Sender resolution is never stored on items or watches.**
`items.entity_id` / `contacts_handle` exist (`zw/proactive_store.py:629-632`) but `set_sender_resolution`
(`:1450-1496`) has no production caller; `loops.entity_id` is never passed (`zw/loops.py:435-445, 806-816`). Every item
is `unresolved`; links are recomputed by hash or name at read time. Phase 11's "one identity across Contacts, email,
phone and conversation" starts from zero stored links. EVIDENCE.

**P11PRE-AUD-13 [RISK] DESIGN-RISK HIGH — Memory entities merge silently by name and accept model-chosen ids.**
`_upsert_entity` reuses any entity whose case-folded name or alias matches, ignoring `kind`, and accepts an
`existing_id` from the model without check (`zm/consolidate.py:1201-1220`). Two people with one name, or a person and
a vehicle with one name, become one entity with no record. Conflicts with scope §2 check 7 (no guessing). EVIDENCE.

**P11PRE-AUD-14 [GAP] NOT-BUILT HIGH — No link between memory entities and contact handles.**
The only bridge is a name lookup at forget time (`zm/forget.py:1400-1422`). Retrieval cannot connect "Person A" in
conversation to Person A's texts or mail. EVIDENCE.

**P11PRE-AUD-15 [GAP] NOT-BUILT HIGH — Merges are neither recorded nor reversible.**
No merge record, no link provenance (`zm/store.py:241-246, 269-273`); forget after a wrong merge removes both people's
data. EVIDENCE.

**P11PRE-AUD-16 [GAP] NOT-BUILT MEDIUM — No representation of Brian (SELF) for relationship anchors.**
Brian is recognised only as a conversation channel (`zm/forget.py:296`; `zw/turn_context.py:199`), never as an entity;
"my son" cannot resolve to a person. EVIDENCE.

**P11PRE-AUD-17 [RISK] DESIGN-RISK MEDIUM — Forget-by-entity proactive matching relies on a dead key.**
`forget_subject` matches items/loops by `entity_id` first (`zw/proactive_store.py:3555, 3626, 3670`) and the memory
forget path passes a memory entity id (`zm/forget.py:1587-1603, 1644-1653`), but that column is never filled
(AUD-12). Completeness rests on address hashes and display-name hits. Works today (INFERENCE); a Phase 11 identity
layer that starts filling `entity_id` changes forget behaviour and needs forget-completeness tests. EVIDENCE +
INFERENCE.

---

## 7. Three-way view

| Capability | Android intent | Windows reality | Future need | Gap |
|---|---|---|---|---|
| Cross-source person identity | `ContactRelationshipIndex`, designed-only | Contact index (Contacts only), hashes at read time; no stored links (AUD-12, AUD-14) | Check 2; P12 AD-02 relationship context | NOT-BUILT |
| Conservative resolution | exact, fail-closed, built | Contacts: yes (AUD-11). Memory: no (AUD-13) | Check 7 | DESIGN-RISK |
| Reversible merge | not designed | none (AUD-15) | v1.1 requirement | NOT-BUILT |
| SELF / anchors | built | none (AUD-16) | "his son" | NOT-BUILT |

## DQ-2 — Identity-resolution rules (for Brian)

**Question.** Which identity links may Zola make automatically, which need Brian's confirmation, and how is an
uncertain match held without guessing? How is a merge recorded and undone?

**Options.**
- Automatic: M1 (unshared exact number), M2 (unshared exact email) — each separately.
- Confirm once, then store: M3 (contact ↔ entity by exact unique name), M4 (conversation name form / relationship
  anchor, or accepted when Brian states it).
- Always confirm: M5 (fuzzy), M6 (model-proposed same-as).
- Never merge same-name entities without evidence (M7).
- Uncertain matches: candidate-link rows (i), mention-level unresolved subjects (ii), or both.
- Merge model: link-not-merge (A), recorded physical merge (B), mention-level with revisable assignment (C).

**Evidence.** AUD-11 to AUD-17; P10-D18 temporary limit (`DESIGN_DECISIONS.md:2096-2100`); P12 AD-02.

**Cursor's recommendation (labelled).** Automatic M1 and M2 only; M3/M4 confirmed once and stored with provenance;
M5–M7 never automatic. Use link-not-merge (A) with mention-level subjects (C) for observations, so every link is a
row with reason, source and time that can be removed. Cost: one link table and one candidate table; changing
`_upsert_entity` to stop merging by bare name. Trade-off: more "which Person A?" questions early on.
