# P11PRE Phase 7 — Cross-source links (Q6)

*Audit phase of P11PRE (not Zola Phase 11). Diagnostic only. G-PRIVACY: placeholders only (Person A,
Vehicle 1). Labels: **EVIDENCE** / **INFERENCE** / **UNRESOLVED**; proposed mechanisms are **PREDICTED**.
Findings P11PRE-AUD-47 to 52.*

## Summary

- **Every source row already carries stable, content-free keys** (sender address hash, message / thread / event
  ids, idempotency key) that survive the 7-day content purge. Read-time linking without a second store is
  feasible. **[MATCH]** (PREDICTED for the linking itself)
- **There is no persistent link from a memory entity to an identifier.** Memory entities are names and aliases.
  The only bridges today run at forget time (a Contacts lookup by name, and hashing email-shaped aliases).
  **[GAP] NOT-BUILT**
- **`items.entity_id` is never written in production.** Its only writer, `set_sender_resolution`, has zero
  production callers. That fits P9-D04 / P12-D05 (resolve at read time, nothing saved on items), but it leaves a
  dead column that forget still reads, plus a stale code comment. **[RISK] DESIGN-RISK**
- **Episodes don't reference any source item**, and calendar rows hold no people (by design). Conversation, mail,
  calendar and text can only meet through name text today. **[GAP] NOT-BUILT**

---

## 1. Keys that exist today

### Proactive store (`proactive.db`, owner `zola_workspace`, P9-D06)

| Key | Where | Lifetime | Notes |
|---|---|---|---|
| `items.sender_address_hash` | schema `proactive_store.py:407` (v1), 627 (v6); `address_hash()` 145–147; phone index `idx_items_phone_sender` 700–703 | Row lifetime. The purge nulls subject, snippet, gist, display name and hint (3737–3750) but **not** the hash | Email: hashed address. Phone: hashed canonical number. **EVIDENCE** |
| `items.message_id`, `thread_id`, `event_id`, `idempotency_key` | 401–405; unique index 437 | Row lifetime | Gmail ids; calendar key `calendar:<event id>:<updated>` (847–852) |
| `items.entity_id`, `contacts_handle`, `entity_resolution` | 409–412 | — | Written only by `set_sender_resolution` (1450–1502). **Zero production callers**: `rg` finds calls in tests only (`test_p9_store_forget.py`, `test_p9_store.py`, `test_p9_rank.py`). **EVIDENCE** |
| `calendar_events (calendar_id, event_id, status, times, recurring_event_id)` | 495–505 | Known state | No titles and no people, by design (P9-D05, `DESIGN_DECISIONS.md:1708`). **EVIDENCE** |
| `loops.entity_id`, `source_ids_json`, `address_hashes_json` | 448–463; v8 rebuild 773–786 | Loop lifetime | Watches freeze numbers and addresses at creation (P10-D13). Forget matches on them (3616–3647). **EVIDENCE** |
| `phone_tombstones.identity_key_hash` | 706–710; `PHONE_TOMBSTONE_KEEP_DAYS = 30` (122) | 30 days | Suppresses a resend. Content-free. |

### Person resolver (P10-D18, serve memory only)

- `contact_index.py`: display name, canonical numbers and their hashes, emails and their hashes. Lookups:
  - `resolve_person_by_name` 571;
  - `resolve_person_by_phone_hash` 577;
  - `resolve_person_by_email_hash` 588.
- Nothing is written to `proactive.db` (`DESIGN_DECISIONS.md:2102`). TTL 30 minutes. A number shared by two
  contacts names neither. **EVIDENCE**

### Memory store (`memory.db`, owner `zola_memory`)

| Key | Where | Notes |
|---|---|---|
| `entities (id, name, kind)` | `store.py:233–239` | Name only. No identifier hashes. |
| `entity_aliases (entity_id, alias)` | 241–246 | Free-text surface forms. Email-shaped aliases are hashed **at forget time only** by `forget._alias_hashes` (`forget.py:1305–1316`). |
| `episode_entities`, `episode_fact_refs` | 269–279 | Episodes link to entities and facts. **No link to any message, item or calendar event.** |
| Notebook facts | `facts` 203–214 | Free text. Entity mentions aren't linked. |

### Bridges that exist (all at forget time) — EVIDENCE

- `forget._contact_address_hashes(name)` (`forget.py:1400–1422`): a spoken name goes to a Contacts plan, which
  gives number and email hashes, which feed `forget_subject` (`proactive_store.py:3529–3658`).
- `forget._alias_hashes(entity_id)` (`forget.py:1305–1316`): an email-shaped alias goes to a hash.
- `_forget_subject` linkage order (`proactive_store.py:3553–3566`): `entity_id`, then hash, then source id, then
  whole notification display name, then a name hit in the row (`_name_hit` 3202).

Outside forget, no code joins memory entities to items.

---

## 2. Linking at read time without a second store or world model

Requirement (scope Q6; direction §4 "without creating a second, competing world model"): items, episodes and
memory refer to the same entities **at read time**.

### Options

| Option | Shape | Second world model? | Notes |
|---|---|---|---|
| **X-A: stamp `entity_id` on items at intake** | The watcher or phone intake resolves the sender and writes `items.entity_id` | No, but it is a second **writer** of identity | Contradicts P9-D04 ("Sender resolution is (a): address hash only. The watcher never calls Contacts.") and P12-D05 ("Matched at read time; nothing saved on items"). A stamped id goes stale after a merge or split (DQ-2 reversibility). |
| **X-B: resolve per read through the Contacts index** | Readers resolve the item hash through `contact_index`, then a name, then a memory entity by name | No | Works today for Contacts people. Fails for people not in Contacts and for name forms not in Contacts (S96, `OPEN_QUESTIONS.md:505`). Uses names as the join key. |
| **X-C: identity links owned by the identity layer** | One table, owned by the single identity writer (DQ-2): `entity_id ↔ identifier hash` (email, phone, contact handle), with provenance and confirmation state. Items stay untouched. Joins are `items.sender_address_hash = link.hash` at read time. | No. It is part of the one world model, not a copy | Merge and split change only link rows, which keeps undo possible (Phase 3). Forget gets a direct hash list instead of a name lookup. The new table must join the forget cascade (Android lesson). |
| **X-D: X-C plus source references on observations** | Observation records (DQ-4) carry `source_kind + source_key` (message id / idempotency key / hash) instead of copying content | No | Gives episodes and observations a path back to the item while it exists, and to metadata after content expires. Needed for evidence lineage (Phase 5, independence). |

**Cursor's recommendation (labelled):** **X-C with X-D.**
- Identifier links live with identity and are written only by the identity writer.
- Observations hold references, not copies.
- Items are never stamped.

**Trade-offs:**
- This needs a read-time join in the governed assembly path (DQ-8) and a hash index on links.
- `items.entity_id` becomes redundant and should be retired or explicitly reserved (see AUD-49).
- X-B alone is cheaper but carries S96's name-form failures into every cross-source feature.

**PREDICTED:** X-C keeps one identity authority and one world model. Static reading can't verify that no second
writer appears; only a write-site census test can (see `…_10_AndroidLessons.md`).

---

## 3. What P12 (proactive) will need, and which links are missing

Facts only. Sources: direction §4 (`VISION_DIRECTION_2026-10-19.md:182–255`) and `PHASE12_DECISIONS.md` AD-01 to
AD-04, P12-D03, P12-D05.

| P12 need | Source text | Link required | Exists today? |
|---|---|---|---|
| Situations across sources ("a calendar change and an incoming email might collectively reveal a scheduling conflict") | Direction §4 "Situational intelligence"; P12 scoping "a bounded first situation" | Calendar event ↔ entity / commitment; email item ↔ entity; both joinable at read time | **No.** `calendar_events` holds no people (P9-D05). Email items have a hash only. No entity link (AUD-48, AUD-51). |
| Known sender kept separate from relationship | AD-01, AD-02, P12-D05 ("A Contacts match makes a sender known … Relationship comes from the world model") | Hash ↔ Contacts (known sender) **and**, separately, hash ↔ memory entity ↔ relationship edge | Known sender: **yes** (P10-D18 resolver). Relationship: **no**. No edges (AUD-44) and no entity ↔ hash link (AUD-48). |
| Naming from memory ("The sender's name comes from Contacts or memory, never from the message") | P12-D02 | Hash ↔ memory entity ↔ preferred name | **Contacts only.** Memory-derived naming needs AUD-48. |
| Judgment gets context from the world model and can judge related items together | P12-D03 | Item ↔ entity ↔ observations, open commitments and recent events | **No** observation records, and no item ↔ entity join |
| "Stop telling me about these" as a preference on a person's entity or a sender | OQ-P12-02 | Preference keyed by entity id or identifier hash | No entity ↔ identifier link |
| Continuity of what was delivered | P12 scoping requirements | Delivery ↔ item (exists: `deliveries`, `item_attempts`) | **Yes** for items. Not linked to memory. |

---

## Findings

| ID | Label | Sev | Kind | Summary | Evidence |
|---|---|---|---|---|---|
| P11PRE-AUD-47 | [MATCH] | — | — | Every source row carries stable, content-free keys (hash, message / thread / event ids, idempotency key) that survive the 7-day content purge. Read-time linking needs no second store. | `proactive_store.py:401–407`, 437, 3737–3750 (EVIDENCE); feasibility PREDICTED |
| P11PRE-AUD-48 | [GAP] | HIGH | NOT-BUILT | **No persistent link from memory entities to identifiers** (numbers, addresses, contact handles). Memory ↔ items join only at forget time, by name lookup or by hashing an email-shaped alias. Blocks memory-derived naming, relationship-aware judgment, and forget that doesn't depend on Contacts. | `store.py:233–246`; `forget.py:1305–1316`, 1400–1422 (EVIDENCE) |
| P11PRE-AUD-49 | [RISK] | LOW | DESIGN-RISK | `items.entity_id` / `contacts_handle` / `entity_resolution` are **never written in production**: `set_sender_resolution` has zero production callers, and its comment says "Track 3 fills identity". The empty column fits P9-D04 / P12-D05, but `_forget_subject` still tests it first (3555) and `loops.entity_id` likewise. A dead identity column invites a second identity writer later. | `proactive_store.py:409–412`, 1450–1502, 1458 (comment), 3555; test-only callers (EVIDENCE) |
| P11PRE-AUD-50 | [GAP] | MEDIUM | NOT-BUILT | **Episodes have no source references** to items, messages or calendar events (only `episode_entities` and `episode_fact_refs`). A conversation about a text can't be joined to that text, and evidence lineage (Phase 5 independence) has no anchor. | `store.py:255–279` (EVIDENCE) |
| P11PRE-AUD-51 | [GAP] | MEDIUM | NOT-BUILT | **Calendar ↔ entity links are absent by design** (`calendar_events` keeps ids, status and times; no titles or people, P9-D05). P12's first bounded situation (calendar plus email) has no join key except the event id within the proactive store. | `proactive_store.py:495–505`; `DESIGN_DECISIONS.md:1708` (EVIDENCE) |
| P11PRE-AUD-52 | [RISK] | MEDIUM | DESIGN-RISK | **Names are the fallback join key** in forget (`_name_hit`, whole display name), in watches (Contacts name) and in retrieval (`surface_matches_text`). Any cross-source feature built on names inherits S96 (older and one-token name forms) and same-name ambiguity (4Runner check 7). | `proactive_store.py:3202`, 3561–3566; `retrieve.py:62–68`; `OPEN_QUESTIONS.md:505` (EVIDENCE) |

## Questions this phase passes on

- **DQ-2:** who writes identity links (X-C) and when a link is automatic or needs confirmation.
- **DQ-4:** whether observations carry `source_kind + source_key` references (X-D).
- **DQ-8:** the read-time join lives in the governed assembly path.
- **Not a decision (open question):** whether to drop `items.entity_id` or keep it reserved; whether P12's first
  situation may extend `calendar_events` (a privacy decision, not Phase 11).
