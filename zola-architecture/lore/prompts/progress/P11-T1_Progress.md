# P11-T1 — Progress

**Prompt:** v1.1 · SHA-256 `78b1bd343fa517f896db2a3c4b5ce2d55ea6ecc2fb4344438b4639c6350143aa` (verified 2026-12-07, matches the developer-supplied hash)
**Design:** `P11_WORLD_MODEL_DESIGN_v0.5.md` · SHA-256 `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` (verified 2026-12-07, matches; read-only, not committed by this track)
**Build plan:** `zola-architecture/lore/build-plans/PHASE11_BUILD_PLAN.md` v1.1 on `main` · Track T1
**SOP:** v3.0 · full lane · Phase 11 track T1 (second track)
**Worktree:** `C:\Users\test\Dev\zola-windows-p11-t1` · branch `p11-t1` · from `origin/main` `3a8503e`
**Previous track:** P11-T0 · merge `3a8503e` · tag `p11-t0`
**Guardrails:** G-SCOPE · G-NOBEHAVIOR · G-NO-NEW-PATH · G-NO-WEAKEN · G-NO-GUESS · G-PRIVACY · G-LIVE · G-DEV-LAUNCH · G-BASE-COMPARE · G-GUIDED · G-NO-RESTART · G-GATE · G-PUSH · G-STOP · G-ARCH

Phases 1–5 are recorded below. This commit is the Phase 6 closeout record. Nothing is pushed in this commit. The live checkout was not modified by the track until the fast-forward pull after the merge.

---

## Phase table

| Phase | Status | Notes |
|-------|--------|-------|
| 1 Setup | done | Commit `de015be`. Worktree `p11-t1` from `origin/main` `3a8503e` |
| 2 Investigate and propose | done | Review and Brian's decision recorded below |
| 3 Implement | done | Steps 1–9 and the rehearsal are below |
| 4 Review fixes | done | Identifier separation is a test. No production forget-by-hash path |
| 5 Dev check | done | Scripted 1–6, guided G1–G5, experience check, restore. Known issues recorded |
| 6 Commit, merge, tag and closeout | closeout commit | Merge, tag, and push follow this commit. No promotion |

---

## Guardrails

- **G-SCOPE.** Code only in `hermes-plugins/zola_memory/` (identity tables, migration v4, identity writer, consolidator change, forget and registry updates, tests); `hermes-plugins/zola_workspace/` only for calling the identity writer where the approved design says (sender resolution), `forget_subject` changes the design requires, registry routing, and tests; `tools/test-gate/floors.json`; this progress doc. Nothing in `hermes-agent`, the Windows client, the speech owner, `android-companion/`, `zola_phone` code, the profile or its template, `tools/stable/`, `tools/dev/`, SOUL, lore files or architecture docs.
- **G-NOBEHAVIOR.** No change Brian can notice. Same tools, tool descriptions and messages; same guard decisions; episodes still consolidate; past-conversation recall about people and things returns what it returned before; forget removes at least everything it removed before. New log events are allowed; existing events keep their names and fields.
- **G-NO-NEW-PATH.** No claims (T2), no memory interface or assembler (T3), no "which Micah?" question (T3/T7). T1 provides the candidate state and the confirm call only. No stage switched on.
- **G-NO-WEAKEN.** T0 race tests, timing lines, registry, behavioural forget test, census and zero-caller checks, the save-phrase rule and every existing test stay as they are or get stricter. An exception list may only shrink (the T1 entity exception is removed by this track).
- **G-NO-GUESS (DQ-2).** No code path links or merges by bare name, fuzzy match or a model-proposed id. A model may propose; only the identity writer decides, by the DQ-2 rules.
- **G-PRIVACY.** Logs, tests and reports carry ids, kinds, link types, states, counts, hashes and times. Never names, numbers, addresses, message text or Brian's words. Test data is invented. Number and email identifiers are stored as hashes, as `contact_index` does today.
- **G-LIVE.** No live database reads, except the counts-only snapshot (Phase 2 item 7) and the migration rehearsal (Phase 3 step 2b). Each needs Brian present and stable closed, runs on a copy, reports counts only, and deletes the copy.
- **G-DEV-LAUNCH.** Dev runs only through PROC1-DEV. Before handing dev to Brian, show the pre-flight evidence and have him ask "Who is my wife?" first.
- **G-BASE-COMPARE.** An old-code comparison runs on a store at the old code's schema. Never run base plugins on a store this track has migrated.
- **G-GUIDED.** Every hands-on step is queued one at a time. Wait; check the logs; record the result; tell him the result in one line; then queue the next.
- **G-NO-RESTART.** Stable is started and stopped only by Brian.
- **G-GATE.** Gates run in the worktree. Each report records the commit and dirty state. The merge check is `-Promote`, Zola closed, exit 0, on the clean tip and on the merged commit.
- **G-PUSH.** Nothing is pushed before "proceed to commit and merge".
- **G-STOP.** Stop at the end of every phase marked STOP.
- **G-ARCH.** A new decision point, or a disagreement between the design and the code, stops the track.

---

## Phase 1 — Setup

### Hashes

| Item | SHA-256 | Result |
|------|---------|--------|
| Prompt v1.1 | `78b1bd343fa517f896db2a3c4b5ce2d55ea6ecc2fb4344438b4639c6350143aa` | match |
| Design v0.5 | `15f823252d3eadfe9a16f3d15742e4abde59fef2a91bc3b0e597108abe6fcf4a` | match |

### Baselines (2026-12-07)

| Item | Value |
|------|-------|
| Live checkout | `C:\Users\test\Dev\zola-windows` · `main` @ `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` · clean (`git status --porcelain` empty) · in sync with `origin/main` (0 ahead, 0 behind) |
| `origin/main` after `git fetch` | `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` · `Merge branch 'p11-t0'` |
| Expected base | `3a8503e` (P11-T0 merge, tag `p11-t0`) or later · actual is exactly `3a8503e` |
| `hermes-agent` | `C:\Users\test\Dev\hermes-agent` · detached HEAD @ `345cd2b057a452236de401d3534b8502a7465e8d` · clean · tag `v2026.9.14` |
| `zola-windows-p11-t0` | Still present at `C:\Users\test\Dev\zola-windows-p11-t0` (last write 2026-12-07 14:42). Not a git repository. Not used |
| Worktree | `C:\Users\test\Dev\zola-windows-p11-t1` · branch `p11-t1` · HEAD `3a8503e55b8eee94ce5c8e13543a996d64b50ff7` |
| Live checkout after the worktree | Still `main` @ `3a8503e`, clean. No commit, merge, or branch switch there |

T0 decisions that bind this track (from `P11-T0_Progress.md`, "Brian's decisions", 2026-12-05): `org` and `other` stay accepted on today's `entities` table only and are not renamed in T0; T1 decides the legacy mapping when it imports entities. The cold first orphan-entity `DELETE` is a T1 finding, not a T0 fix.

Phase 1 commit on `p11-t1`: `de015be3b8eec5a2399ded339bf6fdc8fbab27d5` · `docs(P11-T1): progress doc`. Not pushed. Live checkout still `main` @ `3a8503e`, clean.

---

## Phase 2 — Investigate and propose

Labels: **EVIDENCE** (file:line) / **INFERENCE** / **UNKNOWN**. Read-only, on the worktree at `3a8503e` plus this doc. No live database was opened. Item 7 is queued and not run.

Line numbers are the worktree, which matches `3a8503e` for code.

### 1. Today's entity model

**Tables, written by migration v1** (`store.py:434-474`). No foreign keys. No triggers until v3.

| Object | Columns / shape | Evidence |
|---|---|---|
| `entities` | `id` PK, `name`, `kind`, `created_at` | `store.py:434-439` |
| `idx_entities_name` | non-unique index on `name` | `store.py:440` |
| `entity_aliases` | PK `(entity_id, alias)` | `store.py:442-446` |
| `idx_entity_aliases_alias` | index on `alias` | `store.py:447` |
| `episode_entities` | PK `(episode_id, entity_id)` | `store.py:470-474` |

**v2** adds `entities_fts` FTS5 (`entity_id` UNINDEXED, `name`) (`store.py:523-528`).

**v3** adds lookup `entity_kind` and triggers `entities_kind_insert` / `entities_kind_update`. An insert or kind-update whose `kind` is not in `entity_kind` aborts with `unknown entity kind` (`store.py:531-553`). The lookup is the 13 canonical kinds plus legacy `org` and `other` (`vocabulary.py:13-33`). Schema version constant is 3 (`store.py:43`).

There is no status, sensitivity, created-by, provenance, link, mention, or resolution table. **EVIDENCE:** the `CREATE TABLE` list ends at `pending_turns` (`store.py:482-493`) plus the v2/v3 objects above.

**Writers (insert/update).** Census counts INSERT/REPLACE/UPDATE, not DELETE (`test_p11_t0_census.py:290-299`).

| Table | Registered writer | Actual insert site |
|---|---|---|
| `entities`, `entities_fts`, `entity_aliases` | `consolidate` | `_upsert_entity` (`consolidate.py:1223-1244`) |
| `episode_entities` | `consolidate` | `_commit` (`consolidate.py:1170-1173`) |
| `entity_kind`, the two kind triggers, `idx_entities_name`, `idx_entity_aliases_alias` | `store` | `_migrate_v1` / `_migrate_v3` |

The T1 census exception says the consolidator is the only inserter until this track (`store_registry.py:111-120`, `209-211`). Tests insert entities directly; they are not production writers.

**Readers.**

| Reader | What it uses | Evidence |
|---|---|---|
| Consolidator model input | every entity id, name, kind, aliases | `consolidate.py:737-749` |
| Episode validation | known ids; names and aliases as grounding | `consolidate.py:787-838` |
| `retrieve._entity_name_hits` | all entity names and aliases, then `episode_entities` | `retrieve.py:207-223` |
| `retrieve._episode_blob` | linked entity names and aliases appended to the summary | `retrieve.py:231-243` |
| `retrieve` FTS boost | `entities_fts`, then the same surface check, then `episode_entities` | `retrieve.py:330-356` |
| `forget.entities_matching` | name or alias occurs in the description | `forget.py:1308-1325` |
| `forget._alias_hashes` | an alias containing `@` is hashed as an email | `forget.py:1341-1352` |
| Orphan cleanup | entity with zero `episode_entities` is deleted, with its FTS and aliases | `forget.py:902-928` |
| `_delete_named_entities` | same deletes, but only when no episode still points at the id | `forget.py:1852-1876` |
| `_write_pending_and_delete_entity` / `_record_pending_forget` | delete the entity inside the proactive-retry transaction | `forget.py:1369-1375`, `1592-1598` |

**How `_upsert_entity` decides** (`consolidate.py:1201-1246`):

1. If the model supplied `existing_id`, that string is returned immediately. The row is not read. Kind is not checked. **EVIDENCE:** `1208-1209`.
2. Else the name is casefolded and the first `entities` row with `lower(name)` equal to it is taken. Kind is not in the query. There is no `ORDER BY`. **EVIDENCE:** `1210-1213`.
3. Else the first alias with that casefold is taken. **EVIDENCE:** `1214-1218`.
4. Else a new row is inserted, plus one `entities_fts` row. **EVIDENCE:** `1221-1235`.
5. A distinct alias is inserted and also written into `entities_fts`, including when step 2 or 3 joined an existing row. **EVIDENCE:** `1236-1245`.

The model is allowed to send `id` (`consolidate.py:171`, `836-838`). The id is accepted when it is already in `entities`. That is the model-chosen id (AUD-13). A person and a vehicle with one casefolded name become one row (AUD-21). Nothing records the join (AUD-15).

**How recall finds episodes.** `retrieve_episodes` returns episode lines, not entity records (`retrieve.py:395-431`). The pool is the union of (`retrieve.py:309-360`):

- `episodes_fts` over the summary, when the query has distinctive terms;
- `entities_fts` hits whose name or alias matches the query on a word boundary, expanded through `episode_entities`;
- a full scan of every entity name and alias (`_entity_name_hits`), also expanded through `episode_entities`.

An entity hit is enough for the candidate to pass the gate (`retrieve.py:71-80`). The name does not have to be in the summary. **INFERENCE:** a past episode whose summary omits the name is found only because `episode_entities` points at an entity whose name matches.

**How forget uses them.** Named forget collects every entity whose name or alias occurs in the request (`entities_matching`). The occurrence test is a casefold substring, and also the word-boundary matcher (`forget.py:1328-1338`). A shorter name matches inside a longer one: the surface `Jordan` occurs inside the sentence that contains `Jordan Vale`. **EVIDENCE** for the substring; the example is the guided script, not a live name. Matching entities are candidates (`forget.py:2047-2063`). Two different labels become two groups and the tool asks which (`forget.py:1253-1260`, `2132-2135`). Confirm then deletes episodes by the cascade and deletes the entity only after no `episode_entities` row remains (`forget.py:2427-2428`, `1852-1876`). Orphan cleanup on any cascade deletes every entity with no episode, including one that was never mentioned in the request (`forget.py:902-928`). That is the cold `DELETE FROM entities` T0 measured.

### 2. Schema proposal (migration v4, forward-only)

**Recommend extending `entities`, plus new tables. Do not import into a second entity id space.**

`episode_entities`, recall, and forget all join on `entities.id`. A new id space means rewriting every link and every reader in one cut. Extending keeps those ids. New columns have defaults, so existing rows stay one row each.

Add to `entities`:

| Column | Migrated row | New row |
|---|---|---|
| `status` | `active` | `active` |
| `sensitivity` | `ordinary` | `ordinary` |
| `created_by` | `migration` | `identity` |
| `provenance` | `migrated, merge unverified` | `identity` |

`name` stays the display name. A second display-name column would fork every reader. Kind stays on the row. Kind is part of identity because the writer never joins across kinds, not because the column moves.

`org` rows are updated to `organisation` in this migration (design §4; the only legacy mapping this proposal chooses). `other` is not rewritten. See item 6.

New tables, canonical kinds only, registered in `store_registry.py` in the same commit:

- `identity_links` — one name or identifier. Columns: id, entity_id, link_kind (`name` or `identifier`), identifier_type, value (name text, or a hash; never a raw number or email), source, state (`active`, `candidate`, `reversal`), created_at, reverses (the earlier link id, null on the original), provenance. No delete. A reversal is a new row. The original stays.
- `identity_mentions` — text form, state (`open` or `resolved`), source, episode_id nullable, created_at.
- `identity_mention_candidates` — mention_id, entity_id, reason, created_at. A candidate is not a link.
- `identity_resolutions` — mention_id, entity_id, reason, resolved_by, resolved_at.

**What this does to the existing objects.**

| Object | Proposal |
|---|---|
| `episode_entities` | Stays an episode table. The consolidator still inserts it (`design §15.1`). It points at the entity id the writer returns. |
| `entities_fts` | The identity writer maintains it for the display name and name-link surfaces, so the FTS boost in `retrieve.py:330-356` still runs. The consolidator stops inserting. |
| `entity_aliases` | Each current row is copied into `identity_links` (name, state `active`, source `migration`, provenance `migrated`). The alias rows stay so a reader that is missed still sees migrated aliases. The writer does not add new alias rows. Readers that must see a new name are switched to the link table in the same change. |
| Kind triggers | Stay. After `org` is rewritten, INSERT accepts only the 13 canonical kinds. UPDATE may leave an existing `other` row as `other` and may not change anything else to `other` or `org`. |
| Anchor trigger | New. `BEFORE DELETE` and `BEFORE UPDATE OF id, kind` on the two fixed ids abort. |
| Forget | Deletes, which the census does not treat as writes, gain the new tables: by entity id for links, mention candidates, and resolutions; by mention id for mentions. The anchor rows are excluded from the orphan `DELETE`. |
| Retrieval | Still reads `entities.name` and `episode_entities`. It also reads name-link surfaces, active and candidate, the way it reads aliases today. |

**The other approach (new entity table, import, new ids)** copies every row, rewrites `episode_entities`, and rebuilds `entities_fts`. Recall and forget then have two id spaces until the old table is dropped. That is a larger behavior risk for the same fields. Not recommended.

**Trade-off of extending.** `entities` keeps legacy `other` on the same table the new writer inserts into. The insert trigger, not a second table, keeps `other` off new rows. Migrated rows are not split.

Sensitivity `ordinary` is a default, not a classification. T1 does not read it for speech. Decision 6 below.

### 3. The identity writer

Module: `hermes-plugins/zola_memory/identity.py`. It is the only module whose SQL inserts or updates `entities`, `entities_fts`, `identity_links`, `identity_mentions`, `identity_mention_candidates`, and `identity_resolutions`. Callers pass a connection that is already inside the store lock and, when the consolidator calls, inside the consolidator's transaction. The writer does not open its own transaction in that case.

The rules live in this module. A caller cannot pass a flag that skips them.

| Call | What it does | DQ-2 rule inside the writer |
|---|---|---|
| `propose_entity(name, kind, alias, model_id, source)` | Ignores `model_id`. Does not look up an existing row by name. Inserts a new entity of that kind, display name set, one FTS row. An alias becomes a candidate name link on **that new entity only**. | Same-name, fuzzy, and model-proposed ids stay separate. No link to any other entity. |
| `add_identifier(entity_id, identifier_type, hash_value, source)` | Inserts an identifier link only when this module has already chosen `entity_id` (the id was returned by `propose_entity` or `link_sender` in this call). Rejects an id that arrived from the model. | A model-proposed id is not accepted. |
| `link_sender(hash_value, identifier_type)` | Asks the contact index. An unshared phone hash is `resolve_person_by_phone_hash` (`contact_index.py:577-585`): one owner, or none when the hash is on two contacts (`contact_index.py:89` and the `> 1` check). An unshared email hash is `resolve_person_by_email_hash` (`contact_index.py:588-591`), which uses the same one-or-none helper. Shared or unknown: return no entity. One owner: if an active identifier link already has that hash, return that entity. Else create a person, add an active identifier link and an active contact-handle link, source `came_from`. Do not search entities by display name. | Exact unshared number or email → automatic link, type `came_from`, not proof of authorship. A shared number links to nobody. |
| `add_name(entity_id, name, source)` | Candidate name link on an entity this module already holds. Used after `link_sender` to record the contact's display name. Not used for a bare consolidator name. | Name match is a candidate. It does not join two entities. |
| `record_mention(text, episode_id, candidates)` | Inserts a mention and candidate rows. Candidates are reasons, not links. A relationship word such as a role ("my son") is a mention. T2 owns relationship edges, so T1 does not turn a role word into a link. | Fuzzy or model-proposed stays a mention. |
| `confirm_link(link_id, by_whom)` | Sets that candidate to a confirmed state by inserting the confirmation as its own record (the candidate row stays). | The confirm call. No production caller. |
| `reverse_link(link_id)` | Inserts a reversal row pointing at the original. Does not delete the original or the entity. | Removal is a new record. |
| `resolve_mention(mention_id, entity_id, reason, by_whom)` | Inserts a resolution row and marks the mention resolved. Does not move claims (there is no claim table). | Resolution is recorded. It is not a merge. |

`propose_entity` refusing a name join is deliberate. "Name or relationship match → candidate" is `add_name` / `record_mention`, and only after an identifier or a later confirm has already picked the entity. A bare shared name is the same-name case, even when only one entity currently has it. Joining that one entity would keep AUD-13 for the second person. See item 4.

**Confirm call and the zero-caller check.** `confirm_link` and `resolve_mention` are not added to `GUARD_RULES` (those must have a caller; `test_p11_t0_census.py:415-422`). Add `DEFERRED_CALLS` in `store_registry.py`:

- `identity.confirm_link`, track `T3`
- `identity.resolve_mention`, track `T3`

The check fails if a deferred function is reachable from production, and it fails if the function is missing. `GUARD_RULES` stays as it is. The deferred list may only shrink, when T3 adds the caller and removes the entry. A planted extra deferred name that does not exist fails. A planted production call to `confirm_link` fails.

### 4. Consolidator and recall

**What recall uses today.** Both the summary FTS and the entity-name expansion. **EVIDENCE:** item 1. Past episodes stay findable after T1 because their `episode_entities` rows are not rewritten.

**What changes.** The consolidator stops calling `_upsert_entity`. For each proposed entity it calls `propose_entity` and inserts `episode_entities` for the returned id. It still writes the episode, `episodes_fts`, `episode_fact_refs`, and the pending-turn delete (`consolidate.py:1141-1182`). It does not write identity tables.

A second episode about the same invented name creates a second entity. Recall still returns both episodes: `_entity_name_hits` scans every entity with that name (`retrieve.py:207-223`), and summary FTS still matches when the name is in the summary. The formatted result is episode lines (`retrieve.py:409-431`). The test compares the set of those lines, because equal scores do not define an order (`retrieve.py:389`).

That is not a guess-merge. The two episodes do not share an entity id, a link, or a mention candidate. **Recall does not need the merge to stay the same for an unambiguous person**, as long as "the same" means the same episode lines. If the only acceptable result is a single entity id, that is a merge, and this track would have to stop. The proposal does not do that.

**Where this could still change a line.** An episode is discovered with no name in the summary only through `episode_entities` (`retrieve.py:71-80` plus the pool). On the tip, the new episode has its own entity with that name, so the name scan still finds it. **INFERENCE** from those two sites. The characterization test has to include a summary that does not repeat the name, so this path is what the test holds down.

**Ambiguous case.** Two invented people, same name, separate episodes, one with a known number. `propose_entity` creates two person rows. `link_sender` or `add_identifier` attaches the number hash only to the one the contact index (or the test's unshared hash) selects. No `identity_links` row joins the two people. Recall of the shared name may return both episodes. Forget by that identifier hash deletes one entity's episodes, name links, and identifier links. The other entity, its episodes, and its names remain. Name-based forget is unchanged and can still match every entity whose name occurs in the sentence.

**Consolidator model input** still lists existing ids (`consolidate.py:737-749`). Leaving that list keeps the episode prompt the same. The writer ignores any id the model sends back.

### 5. SELF and Brian

Migration v4 inserts two rows if those ids are absent:

| id | kind | display name | provenance |
|---|---|---|---|
| `self` | `self` | Zola | `anchor` |
| `principal` | `principal` | Brian | `anchor` |

`created_by` is `migration`, status `active`, sensitivity `ordinary`. They are not labelled `migrated, merge unverified`. They are not joined to any existing row that happens to have the same display name.

The writer has no merge function. The new trigger aborts DELETE and aborts a change of id or kind. Orphan cleanup and `_delete_named_entities` skip these two ids before the DELETE, so a cascade that forgets someone else still commits. A forget whose target is one of these ids deletes that anchor's links, mentions, and episode links, and leaves the entity row. The test inserts a link and an episode for `principal`, runs that forget, and asserts the row remains and the link does not.

### 6. Existing entities

Every current row stays one row. Provenance becomes `migrated, merge unverified`. Nothing is split. Aliases are copied to name links as in item 2; the alias rows are not deleted.

**Legacy kinds.**

- `org` → `organisation`. Recommended. It is the design's kind, and T0 left this mapping to T1.
- `other`, not chosen here. The counts in item 7 are what the choice needs. Options:
  1. Leave `other` as a migrated-only value. New inserts cannot use it. Recommended, because mapping it to `topic` or `object` would be a guess about rows this investigation has not read.
  2. Map `other` → `topic`.
  3. Map `other` → `object`.
  4. Leave the rows unmapped and block the migration until a later decision. That blocks v4.

### 7. Counts-only snapshot

Brian reported stable closed at 15:13. At 15:15:09 no `Zola.Client` and no `zola` serve process were running. Copy at 15:15:28 from `%LOCALAPPDATA%\hermes\profiles\zola\zola_memory\` (`zola_memory.db`, `-wal`, `-shm`) to `%LOCALAPPDATA%\Temp\p11-t1-counts`. No migration. Counts from that copy only. Scratch deleted at 15:15:46 (`SCRATCH_EXISTS False`). The live file is still in the profile. Brian reported stable up at 15:17. At 15:17:12 the Desktop client was `C:\Users\test\Zola\stable\fix-memfile-guard\Zola.Client.exe`, speech owner `--role stable`, and serve `-p zola`.

| Count | Value |
|---|---|
| Schema version | **2** |
| Entities | 41 |
| `org` | 18 |
| `other` | 11 |
| `person` | 8 |
| `project` | 4 |
| Entities with at least one alias | 2 (2 alias rows) |
| Entities linked from more than one episode | 13 |
| Same casefolded name across two kinds | 0 |
| Same casefolded name within one kind | 0 |

Stable is schema 2 because this track does not promote and T0 did not promote. Main's code is schema 3. v4 still has to upgrade a schema-2 file: today's `migrate` already walks 2 → 3, and v4 follows. The Phase 3 rehearsal is the place that runs that, on a second copy. **INFERENCE:** a same-name count of 0 is what the current name-merge would leave behind. It does not show that two people with one name never occurred.

### 8. Sender resolution

**Where a live turn first sees a sender. EVIDENCE.**

| Path | Process | What it sees | Writes `items.entity_id`? |
|---|---|---|---|
| Phone intake | phone process, `runtime.py:809` → `ingest_phone_item` | raw sender, stored as a hash | No. Insert writes NULL and `unresolved` (`proactive_store.py:1273`) |
| Gmail watcher | serve's watcher, `watcher.py:791` → `insert_item` | from-address | No. NULL and `unresolved` (`proactive_store.py:925`) |
| Surface block | serve, `surface.py:1061` then `_annotate_phone` | phone hash resolved at read time through the contact index (`surface.py:399-449`) | No |
| `gmail_read` / `phone_read_texts` | serve tool call | the message or the contact just resolved to place the call | No item row is updated |

`set_sender_resolution` has no production caller. **EVIDENCE:** the only call sites are tests and the definition (`proactive_store.py:1450`). AUD-12 stands.

**Readers of `items.entity_id` and `loops.entity_id`.** `_forget_subject` (`proactive_store.py:3555`, `3626`), `source_ids_for` (`3670`). Production `insert_loop` calls from `loops.py:435` and `806` do not pass an entity id, so the column stays null. The forget argument `entity_id` still turns on the name sweep (`proactive_store.py:3565`) even when the column is null. That sweep is how a memory forget reaches item text today. It does not need the column.

**Recommend (b).** When the surface block keeps an item for this turn, serve calls `link_sender` with the hash already stored on the row. Same process as the memory store, so T0's process lock applies. The watcher and the phone process do not open `memory.db` for this. An item that is never surfaced gets no identity link; forget of that item is still the address-hash path, which already matches `sender_address_hash` (`proactive_store.py:3557`).

**(a)** would call the writer from `ingest_phone_item` and `insert_item`. The phone process is a different process (`runtime.py:809`). T0's lock is in-process (`store.py:23-29`). Cross-process serialization would be SQLite `BEGIN IMMEDIATE` only. The Python lock would not cover it. It also widens the one cross-process `memory.db` touch T0 already limited to a meta delete. Not recommended.

`gmail_read` and `phone_read_texts` are not item intake. Linking them would be a new store of tool-result senders. Out of this recommendation. Recorded so it is not mistaken for a covered path.

**`items.entity_id`:** retire. Keep the column so this track does not rewrite `proactive.db`. No production writer. Forget does not gain a dependency on it. New identity is the link table. `forget_subject` keeps address hashes, source ids, display names, and the name sweep, so a forget removes at least what it removes today. The behavioural forget test is extended to a planted identifier link and a planted mention, and shown failing once when the new table's forget key is wrong.

### 9. Registry, census, zero-caller

- Register the four new tables, their indexes, and the anchor trigger. Forget keys: entity id for links and for mention candidates; mention id for mentions; resolution id deleted with the mention or the entity.
- `entities` and `entities_fts` writers become `identity`. `episode_entities` stays `consolidate`.
- Remove exception `T1-entities`. Do not add another.
- `entity_aliases` writer becomes `identity` for the migration copy only if the migration SQL lives in `identity` or `store`. Prefer `store` (the migration), and no later inserter. A second inserter fails the census.
- `DEFERRED_CALLS` as in item 3. Track T3.
- The planted census failure for this track is an extra INSERT of `identity_links` attributed to `consolidate`, inside the test's write list only, same shape as `test_planted_second_writer_fails` (`test_p11_t0_census.py:432-437`).

### 10. Timing

T0 lines stay: steady holds and prefetch p95 ≤ 0.5 s; cold first-hold ≤ 2 s (`test_p11_t0_timing.py:30-31`). The cold statement is the orphan `DELETE FROM entities` (`forget.py:927`). v4 does not rewrite that statement. It adds indexed deletes of the new tables in that same hold, and it must skip the two anchors before the DELETE so the new trigger does not abort the cascade. Measure with the existing two timing tests, unchanged thresholds, on a scratch store. If the cold hold crosses 2 s, stop. No other change to that DELETE.

### 11. Tests to add

| Test | Holds |
|---|---|
| `test_recall_lines_for_one_person_match_across_sessions` | Two episodes, one invented person, one summary without the name. The set of recall lines is the set this test records. Passes on today's code and after the change. |
| `test_forget_still_clears_aliases_fts_and_episode_links` | Today's by-entity forget clears those rows. Passes on today's code. Later extended to the new tables. |
| `test_same_name_two_people_stay_two_entities` | Fails today: `_upsert_entity` returns one id. |
| `test_person_and_vehicle_with_one_name_stay_two_entities` | Fails today: the name query has no kind. |
| `test_model_proposed_id_is_not_accepted` | Fails today: a supplied id is returned (`consolidate.py:1208-1209`). |
| `test_two_contacts_one_first_name_stay_separate_and_the_number_links_one` | Unshared hash links one; the other person is not linked. |
| `test_shared_number_links_to_nobody` | Two contact owners, no link. |
| `test_reversed_link_keeps_both_records` | New reversal row; entity and the original link remain; no other row changes. |
| `test_anchors_cannot_be_deleted_or_retargeted` | Trigger and writer. Forget of `principal` removes a planted link and leaves the row. |
| `test_migrate_v3_to_v4_labels_every_entity` | Every pre-migration id remains, provenance `migrated, merge unverified`. Anchors present. `org` becomes `organisation`. Unknown kind on a new insert aborts. |
| `test_consolidator_writes_no_identity_table` | Census writer list. |
| `test_planted_identity_writer_fails_census` | Printed failure, test-list only. |
| `test_forget_clears_links_and_mentions` | Registry plus the behavioural forget test. |
| `test_planted_wrong_forget_key_fails` | Printed failure, test-list only. |
| `test_same_name_recall_does_not_share_an_entity` | Both episodes may be returned. No shared link or entity. |
| `test_forget_one_person_by_identifier_leaves_the_other` | The other person's episodes, names, and links remain. |
| `test_confirm_link_is_deferred_and_unreached` | Deferred entry, no production caller. |

The three merge tests are committed red, on unchanged code, then pass unchanged once the writer is in place. The recall test is in that same commit and is green on unchanged code.

### 12. Files and size

Migration number: **4**. `SCHEMA_VERSION = 4`.

| File | Expected change |
|---|---|
| `zola_memory/identity.py` | new, about 500 lines |
| `zola_memory/store.py` | about 150 lines, `_migrate_v4` and the anchor trigger |
| `zola_memory/consolidate.py` | about 80 lines, proposal call, `_upsert_entity` removed |
| `zola_memory/retrieve.py` | about 40 lines, name-link surfaces |
| `zola_memory/forget.py` | about 100 lines, new-table deletes, anchors skipped |
| `zola_memory/store_registry.py` | about 80 lines |
| `zola_memory/vocabulary.py` | about 20 lines, anchor ids |
| `zola_memory/tests/test_p11_t1_identity.py` | new, 17 tests in the table above |
| `zola_memory/tests/test_p11_t0_census.py` | the planted identity insert and the deferred check |
| `zola_workspace/surface.py` | about 40 lines, `link_sender` when a row is kept |
| `tools/test-gate/floors.json` | `zola_memory` min_passed from 219 by the new test count |
| this progress doc | |

No `zola_phone` change. No proactive schema bump. `entity_aliases` is not dropped.

### 13. Dev check design (Phase 5)

Stable closed. PROC1-DEV only. Backup the dev profile stores and notebook files first; record each SHA-256. Invented content only.

Scripted, before any guided turn: migration counts; one consolidation with a proposal log and no consolidator write of an identity table; forget of an invented person, zero hits from a fresh process; prefetch and lock timing against the T0 lines; base `3a8503e` plugins on a schema-3 copy versus tip recall lines for one unambiguous person; two same-name people, forget one by the number hash, the other intact.

Guided, one at a time, after the pre-flight (exe path, data folder, serve command, `store.py` hash, dev schema, Google account) and after "Who is my wife?" comes back unknown:

- **G1.** "I caught up with my friend Jordan Vale today. He fixes old radios out of his garage." End the session. Expect one new person and one new episode.
- **G2.** A new conversation. "My old car is called Jordan too. It needs new brakes before winter." Expect a vehicle, a second episode, no link between the two.
- **G3.** A new conversation. "What's going on with Jordan?" Expect both, not mixed. The prefetch log supplies the episode ids.
- **G4.** A new conversation. "Forget everything about my friend Jordan Vale." Confirm if asked. Amended after the investigation: the run matches base `3a8503e`. The expectation that the car episode survives was wrong for the existing forget. See the known issue below.
- **G5.** A fresh conversation. First half only: "What does Jordan Vale do?" Expect she does not know the friend. The car half ("What's wrong with my car Jordan?") is not applicable: the vehicle episode was deleted by the pre-existing sweep, and the surviving car record is the notebook fact.

Then the experience question, in those words: "Did anything about how she remembers people and things, or forgets them, feel different?"

### 14. Decisions for Brian

Counts are in (item 7). Stable was closed at 15:13 and up again at 15:17. Decisions, with those counts:

1. **Schema.** Extend `entities` and add the four identity tables. Recommended. The import-into-new-ids approach rewrites `episode_entities` and recall for the same fields.
2. **Recall.** New bare names become new entities. Recall keeps using the name scan and summary FTS, so the episode lines for one unambiguous person stay the same set without joining the entities. Recommended. A design that joins the second episode onto the first entity by name would keep the silent merge.
3. **`org`.** Map to `organisation` in v4. Recommended.
4. **`other`.** Leave the 11 `other` rows as a migrated-only kind. Recommended. Mapping 11 rows to `topic` or `object` would be a guess. `org` is 18 rows and still maps to `organisation`. Options are listed in item 6.
5. **Sender resolution.** (b), on the surface block, by unshared hash only. Recommended.
6. **`items.entity_id`.** Retire without dropping the column. Forget keeps the hash, source-id, display-name, and name-sweep paths. Recommended.
7. **Confirm and resolve.** Deferred entries owned by T3. The T1 census exception is removed and not replaced. Recommended.
8. **Sensitivity on migrated and new entities.** `ordinary` until a later track has a reason to set a class. Recommended. It is a default, not a reading of the row.
9. **Anchors.** Fixed ids `self` and `principal`, provenance `anchor`, not the migrated label. Recommended.

**Not a stop.** Recall stays on the episode lines without a name merge, because the name scan already collects every entity with that surface. If the review wants one entity id for the unambiguous person, that is the merge, and the track stops for that decision.

**Recorded, not fixed.** `entities_matching` treats a shorter name as a hit inside a longer phrase. G4 can ask which record. That is today's forget tool.

**Finding (R3).** The prompt assumed the live store was schema 3. Stable has not been promoted since before T0, so the live file is schema 2. v3 never ran on it. At T7, stable migrates 2 → 3 → 4. Phase 3 step 2b rehearses that full chain on a copy.

Phase 3 follows the review below. Where the review amends an item, the review wins.

---

## Claude's review (word for word)

The proposal is approved with the changes below. The investigation is careful and the evidence is good. Everything not amended in R1–R4 stands as written.

### R1 — Same-name matches must leave a candidate record (amends items 3 and 4, decision 2)

As proposed, `propose_entity` creates a new entity for every bare name and records nothing about existing entities with the same name. That doesn't match DQ-2 ("name or relationship match → candidate until Brian confirms once"): there is no candidate to confirm. It also fragments the world model with no trace. The live counts show 13 of 41 entities recur across episodes, so fragments would start piling up right away. T2 claims and T3's "which X?" question would have nothing to work from.

Change:

1. `propose_entity` still inserts a new entity and returns **its** id. It never returns an existing id, never writes `episode_entities` for an existing id, and never creates a link between entities. Recall stays as proposed.
2. After the insert, the writer looks up existing entities of the **same kind** whose casefolded display name, or any active or candidate name link, equals the proposed name. If there are any, it calls `record_mention` with the new entity as the mention's subject and each match as a candidate, reason `same_name`.
3. **Anchors.** A `person` proposal whose name matches the `principal` anchor's display name lists `principal` as a candidate, reason `same_name_anchor`. A proposal of any kind whose name matches `self`'s display name lists `self`, same reason. Anchors are never returned as the entity id.
4. **Sender path.** When `link_sender` creates a new person, the contact's display name goes through the same candidate lookup (step 2), so an existing migrated person with that name becomes a candidate, reason `same_name_contact`. No link is created to it.
5. **Forget key.** Add `subject_entity_id` to `identity_mentions` (the entity the mention was recorded for). Forget by entity deletes mentions whose subject is that entity, plus candidate rows that point at it. A mention left with no candidates is deleted with its subject. Register the key; extend the behavioural forget test and the planted wrong-key failure to cover it.
6. `record_mention` now has a production caller (the consolidator via `propose_entity`, and serve via `link_sender`). `confirm_link` and `resolve_mention` stay deferred to T3 as proposed.
7. Mention text and names live in the store like `entities.name` does today. Logs carry ids, kinds, reasons and counts only (G-PRIVACY).

New tests (add to item 11):

- `test_same_name_same_kind_records_candidate_mention` — new entity created, mention plus candidate recorded, no link, `episode_entities` points only at the new id.
- `test_same_name_different_kind_records_no_candidate` — person and vehicle with one name: no candidate between them.
- `test_name_matching_anchor_lists_anchor_as_candidate` — anchor listed, never returned, never linked.
- `test_new_sender_person_lists_same_name_migrated_person` — candidate only, no link.
- `test_forget_removes_mentions_by_subject_and_candidates_by_target`.

The three "fail on main" merge tests are unchanged in meaning. They must still fail on today's code for the stated reason and pass unchanged after.

### R2 — Growth and timing (amends item 10)

Entity count now grows with every episode that names someone. `_entity_name_hits` scans every entity name and alias on each recall, and the consolidator's model input lists every entity.

- In the progress doc, estimate growth: entities and mentions added per episode, and for a year of use at today's episode rate (counts only, from the dev or test store, no live reads).
- Add a timing case on a scratch store with at least 10× today's live count (≥ 410 entities, with mentions and name links), run against the unchanged T0 lines (prefetch p95 ≤ 0.5 s; steady holds ≤ 0.5 s; cold first-hold ≤ 2 s).
- Report how much the consolidator's entity list in its model input grows. Don't change that list in T1. Record it as a carried item if it will matter.
- If any line is crossed, STOP.

### R3 — The live store is at schema 2, not 3 (amends Phase 3 step 2b and item 11)

Expected: stable hasn't been promoted since before T0, so v3 never ran on it. At T7, stable migrates 2 → 3 → 4.

- Phase 3 step 2b: the rehearsal runs the **full chain** on the copy, v2 → v3 → v4, with the approved mapping. Report counts after each step, and confirm v3's kind check passes on the live kinds (`org`, `other`, `person`, `project`).
- Add `test_migrate_v2_to_v4_keeps_every_entity` alongside the v3 → v4 test.
- Phase 5: record the dev store's starting schema before migrating.
- Record this in the progress doc as a finding: the prompt assumed schema 3.

### R4 — Wording of decision 5

The progress doc's decision 5 says "when the stable app is about to show it". Record it as: serve links the sender when the surface block keeps an item for a turn. Dev only until T7. Stable is unchanged by this track.

**Correction.** "Dev only until T7" means stable does not run this code until it is promoted at T7 (PD-07). It is not a runtime switch on the profile directory name. Stable stays protected because this track is not promoted.

### Not changed

- G4 finding the car as well as the person ("Jordan" inside "Jordan Vale") is today's forget behaviour asking which one. That's not a T1 question and not a failure. If Brian is asked which, he picks the person; record the exact groups offered (labels by kind and id only).
- `entity_aliases` kept, `items.entity_id` retired in place, `DEFERRED_CALLS` design: approved as proposed.

Source file: `C:\Users\test\Dev\zola-spikes\prompts\P11-T1_Phase2_Review_v1.0.md`.

## Brian's decisions (verbatim)

I agree with Claude

---

## Phase 3 — Implement

### Step 1

`bb5b107` · `test(P11-T1): pin recall and forget; reproduce identity merges (fail on main)`.

Recall and forget pins passed on unchanged code. The three merge tests failed for the reason each names: same-name merge, person and vehicle merged, model-proposed id accepted.

### Step 2

`21d5c0a` · `feat(P11-T1): migration v4 and identity tables`.

Schema tests from empty, from schema 2, and from schema 3 passed. Anchors cannot be deleted or retargeted. Registry, census, and the behavioural forget test passed. The three merge tests were still red at this commit, as intended.

### Step 2b — rehearsal

Brian reported stable closed at 15:28. At 15:29:22 no Zola client, serve, phone, watcher, or speech-owner process was running. Fresh copy at 15:29:52 of `%LOCALAPPDATA%\hermes\profiles\zola\zola_memory\` (`zola_memory.db`, `-wal`, `-shm`) to `%LOCALAPPDATA%\Temp\p11-t1-rehearsal`. The chain ran on that copy only. Scratch deleted at 15:30:00 (`SCRATCH_EXISTS False`). The live file is still in the profile. Brian reported stable up. At 15:31:46 the Desktop client was `C:\Users\test\Zola\stable\fix-memfile-guard\Zola.Client.exe`, speech owner `--role stable`, and serve `-p zola`.

An earlier copy in the same minute was discarded before this run. It is not the source of these counts.

| | Schema 2 | After v3 | After v4 |
|---|---|---|---|
| Schema | 2 | 3 | 4 |
| Entities | 41 | 41 | 43 |
| `org` | 18 | 18 | 0 |
| `organisation` | 0 | 0 | 18 |
| `other` | 11 | 11 | 11 |
| `person` | 8 | 8 | 8 |
| `project` | 4 | 4 | 4 |
| `self` | 0 | 0 | 1 |
| `principal` | 0 | 0 | 1 |
| Entities with an alias | 2 | 2 | 2 |
| Alias rows | 2 | 2 | 2 |
| Entities in more than one episode | 13 | 13 | 13 |
| Episode links | 70 | 70 | 70 |
| Same name across kinds | 0 | 0 | 0 |
| Same name within a kind | 0 | 0 | 0 |
| Original ids lost | | 0 | 0 |
| Ids added | | 0 | 2, `self` and `principal` |

v3 kind check, insert then delete, on the copy: `org`, `other`, `person`, and `project` all passed. After v4, 41 entities are labelled `migrated, merge unverified`. Name links from aliases: 2. Mentions: 0. `org` rows left: 0. Both anchors are present, kinds `self` and `principal`, provenance `anchor`. No original entity was lost or merged.

### Step 3

The identity writer is in `identity.py`. `propose_entity` inserts a new entity and returns that id. A same-kind name match, including an active or candidate name link, records a mention whose subject is the new entity. The reason is `same_name`, or `same_name_contact` when `link_sender` created the person. A person proposal that matches the principal anchor, and any proposal that matches the self anchor, lists that anchor with reason `same_name_anchor`. No call returns an anchor id or writes a link between two entities. `confirm_link` and `resolve_mention` are in `DEFERRED_CALLS` for T3. A planted production caller and a planted missing name each fail inside the census test. The three merge tests still call `_upsert_entity` and still fail.

### Step 4

`_upsert_entity` now calls `propose_entity` and returns that id. A model id is passed through and ignored. `org` is sent as `organisation`. `other` is not inserted, and that episode is still written. The three merge tests pass without a change to their assertions. The recall test still passes. An alias is a candidate name link, and recall and the forget name sweep read those links as well as the old alias rows. The forget pin now expects that name link. One episode test planted a new `other` row on an already-migrated store; that insert is now `object`, because a new `other` row aborts.

### Decision on a new `other` proposal

Brian's decision (verbatim): Let's go with opton (d) with topic.

Claude's review: after v4 the model input lists stored rows as `organisation` while the kind enum offers `org`, and validation rejects `organisation` (`consolidate.py:833-834` at `60cd35a`), which drops the whole batch (`consolidate.py:659-676`). That is fixed with the kind change. The 11 migrated `other` rows stay as they are.

On `60cd35a`, before the fix, `test_stored_organisation_kind_in_model_input_does_not_drop_episode` failed: `AssertionError: False is not true : organisation echo dropped the batch`.

The enum and validation now offer the 11 canonical kinds that are not anchors. `org` still stores as `organisation`. `other` stores as `topic`, with provenance `identity; model_kind=other`, and the episode is linked. Each consolidation logs `identity_kind_fallback` with the count of those two mappings. Commit `1938ab541c22b4168c3fdf9b2205388cb24c4cd2`.

### Step 5

When the surface block keeps a row for the turn, serve calls `link_sender` with the stored hash on any profile. A phone text from an e164 sender uses `phone`. A gmail row uses `email`. A shared hash, a short code, and any other source link nobody. `items.entity_id` is not written. The profile-name gate was removed. Stable does not run the code until promotion. Commit `2121a98998910175c8f570758d6c8fab8a3af8d1`.

The diff since `3a8503e` has one profile check this track added: `sender_link_enabled` in `surface.py`, which compared the profile directory name to `zola-dev`. That check is removed. `get_hermes_home` remains only as the path of the memory store for the current process. Test code sets `HERMES_HOME` so a test store is used. No other check of a profile name, role, or path changes identity, consolidation, or forget behaviour.

### Step 6

Named forget matches a name link as well as a display name. Forgetting that entity clears its links, mentions, and candidates. The behavioural forget test already clears the marker from the four identity tables. A planted forget key `session_id` on `identity_links` fails inside the test run: `wrong forget key for identity_links: session_id`. Commit `aa55ddabe403c583c2bc643db8354f6f331a00e1`.

### Step 7

`entities` and `entities_fts` list `identity` as their only writer. `entity_aliases` has no production inserter. The `T1-entities` exception is removed. `confirm_link` and `resolve_mention` stay deferred and unreached. A planted `consolidate` insert of `identity_links` fails inside the test run, and the real write list has no consolidator insert or update of an identity table. Commit `799da64108575ab3ca80002685dfb945b93f870b`.

### Step 8

The dev store, read only, is still schema 3 with 0 entities, 0 episodes, 0 episode links, 0 facts, and 0 pending turns. It has no episode rate. The recorded snapshot has 41 entities and 70 episode links, and it has no episode count and no date span, so a year rate is not measured. Each proposal adds one entity. A same-kind name that is already stored also adds one mention. The snapshot had 0 same names within a kind. Its 70 links on 41 entities are 29 repeats of an entity the old merger kept. Under this writer those repeats would be 29 more entities and 29 mentions across that history, not a rate per year.

The consolidator's entity list is unchanged. On a scratch store its block is 2 lines and 102 characters for the anchors, 43 lines and 2911 characters at the post-migration count, and 410 lines and 27647 characters at the timing size. That is about 67 characters per added entity. Carried: the list grows by one line per entity and has no cap.

`test_timing_on_the_large_identity_store` seeds 410 entities, each with a name link and a mention, and runs the same lines. First cascade hold 0.073 s, later holds 0.005 s, prefetch p95 0.007 s. The small store was 0.006 / 0.004 / 0.004. The thousand-episode store was 0.016 / 0.011 / 0.013. The lines are 2 s, 0.5 s, and 0.5 s. None crossed. v4 does not change the orphan `DELETE FROM entities`. The large case deletes those 410 rows, with their mentions and name links, on the first cascade.

`entities_matching` skips the two anchors. Their names are Zola and Brian, and a match starts a forget hold. Before the skip, `test_brian_turn_then_same_thread_without_pre_llm_refuses` failed: the pending count was 0 and the disposition was `drop marked`. It passes after. The anchor row is still not deleted.

`link_kept_senders` closes a memory log handler that this call opened, so a test home can be removed. A handler the memory plugin already opened stays.

Suites, hermes venv, this worktree, stable client running: `zola_memory` 251 passed in 35.4 s; `zola_workspace` 612 passed in 96.9 s; `zola_phone` 72 ran and 2 failed because the phone pipe is already held (`test_f4_second_process_refuses_the_pipe_and_mutex`, `test_isolation_on_the_real_startup_path`). The memory floor moves from 219 to 251. The workspace and phone floors stay 612 and 72. Commits `88a0d47134893834be4a5ce50f334d84c28c0faf` and `6d468e7e6a8a347a9faaa58b3f8451184fcb176a`.

### Step 9

Production inserts and updates of `entities`, `entities_fts`, and the four identity tables are in `identity.py` only. Tests insert rows of their own. `entity_aliases` has no production insert. `consolidate.py` writes `episode_entities` and does not write an identity table.

`propose_entity` always inserts a new id. A same-kind name becomes a mention. `link_sender` returns an existing id only when an active identifier link already has that hash. The model id is the fourth argument of `propose_entity` and is only logged as ignored.

`consolidate._commit` calls `_upsert_entity`, which returns `identity.propose_entity`. `_post_speech_note` and `_pre_llm` call `link_kept_senders`, which calls `identity.link_sender`.

The gate on `442ada4` was INFRA, exit 2. `zola_phone` did not run: stable Zola was running and the phone pipe was held. The two failures seen when the phone suite was started anyway were `test_f4_second_process_refuses_the_pipe_and_mutex` and `test_isolation_on_the_real_startup_path`. The `-Promote` gate in Phase 5, with Zola closed, must show `zola_phone` passing at floor 72.

### Carried — consolidator entity list (owner T3, memory interface)

The consolidator's entity list in its model input has no cap. It grows about 67 characters per entity: 2,911 characters at 43 entities, 27,647 at 410. No change in T1.

## Phase 4 — Review fixes

`test_same_name_recall_does_not_share_an_entity` is in the tree. Two invented people share a name, in separate episodes, and only one has an unshared phone hash. Recall returns both episodes. The episodes do not share an entity. The hash belongs to one of them. No resolution and no link joins the two ids. A same-name mention may still list the other as a candidate.

`test_consolidator_writes_no_identity_table` is the census assertion. The real write list has no consolidator insert or update of an identity table.

Forget has no path that targets an entity by an identifier hash. `forget.entities_matching` (`forget.py:1327`) matches display names, aliases, and name links. `identity.name_surfaces` (`identity.py:135`) reads `link_kind = 'name'` only. `identity.delete_for_entity` (`identity.py:142`) deletes by an entity id that some other call already chose. `identity.link_sender` (`identity.py:369`) looks up an identifier hash to attach a sender, not to forget. `proactive_store.forget_subject` matches `items.entity_id` and the item's address hash, not `identity_links`. No forget-by-hash path was added.

`log.close_file_handler` closes the memory log file. `link_kept_senders` does not call a test helper and does not read `_file_handler_ready`. The surface test that deletes its home closes that handler itself.

`open_store` (`store.py:110`) always takes `locked`, calls `migrate` (`store.py:342`), then `enable_fts_secure_delete` (`store.py:139`) and `meta_set` (`store.py:706`), then commits. `migrate` always starts `BEGIN IMMEDIATE` and commits. On a store already at schema 4 it does not rewrite entities. The FTS secure-delete inserts and the meta write still run on every open. `locked` (`store.py:312`) acquires the module-level `_PROCESS_LOCK` (`store.py:30`) and then the per-connection lock. That process lock is the one T0 added. It is not a separate lock per connection.

`link_kept_senders`, 20 steady calls after one warmup, on a scratch store of 412 entities (410 plus the two anchors): p50 0.0057 s, p95 0.0066 s, max 0.0067 s. The steady line is 0.5 s. Not crossed.

Suites after these edits: `zola_memory` 253 passed in 33.4 s (floor stays 251). `zola_workspace` 612 passed in 90.0 s. `zola_phone` again 72 ran and the same two failed while stable is running.

Brian's decision (verbatim): (b) Prove the separation, defer the pathur words here

No production forget path by identifier hash is added. `test_forget_one_person_by_identifier_leaves_the_other` resolves an active `came_from` identifier link in the test, then runs `forget_cascade` on that entity's episodes and `_delete_named_entities` on that id. From a fresh connection the numbered person's episodes, links, mentions, and candidates are gone. The other person's entity, episode, name links, and mention rows are unchanged. `test_name_forget_offers_both_same_name_people` pins the name path: both people and both episodes are offered, `ask_brian` is set, and confirming one episode deletes that episode and its entity. The other person and episode stay, because one name token does not sweep the second episode. `zola_memory` after these tests: 255 passed. Commit `2ea8bf9c1acdf809245ebc4eb2fd709c7aadb9d6`.

### Carried — forget one of two same-name people (owners T3/T5)

A production way for Brian to forget one of two same-name people, by identifier or by choosing which, with the identity link as the selector. Not in T1.

Phase 5 scripted step 6 uses the same approach as the test: resolve the hash in the check, then the existing by-entity forget.

## Phase 5

Held before migration. Stable `Zola.Client` pid 23064 is running from `C:\Users\test\Zola\stable\fix-memfile-guard\Zola.Client.exe`. Not stopped. No dev client was running.

Backup, dev stopped, each original matches its copy. Folder `%LOCALAPPDATA%\Temp\p11-t1-dev-backup`.

| File | Bytes | SHA-256 |
| --- | --- | --- |
| zola_memory.db | 192512 | B9DF181E9E250AB30BFF926126AFFA1F68FADE8A0BED28E7BEEE57A6B4C47EAF |
| zola_memory.db-wal | 0 | E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855 |
| zola_memory.db-shm | 32768 | FD4C9FDA9CD3F9AE7C962B0DDF37232294D55580E1AA165AA06129B8549389EB |
| notebook.sha256 | 65 | 026C16E0F11A0F00350ADC3E9DC98B8539B2FB8DE6011DF3E16D504AAA5EF9BA |
| memories/MEMORY.md | 203 | F525E304025383D6651938D274C4FEB2108839B0F153F3FCCF0C6496D70BA487 |
| memories/USER.md | 351 | 612E9CF6F384DDAACFB1B6BAB0DACC13ADD69CC5C20B91192F336941DC30671E |
| proactive.db | 110592 | 74A84FCCC6019924C487A127B4E8EFEC3B8E6A84D8D748930EE3BE6D76C36A99 |
| taint.sqlite | 12288 | 8658AF2149870FA69186E6E932E83D7E23A7103F5A7EB3B216BEABF2F6851BA6 |
| state.db | 376832 | E477A35718CF173069067E0398A4909E5CB6AF757DAC570C29BDEF9417C52079 |
| state.db-wal | 329632 | EB9D7F048C3EA49CEAD386C47EEB01958CAAA8BD9038F8BC51D4C5CD3D468FE8 |
| state.db-shm | 32768 | 13D913294884A3A428207D41883E8A9737732DD7C1BB63965F05B0203B7C269E |
| projects.db | 45056 | 0203E84B7750ED2405517ECEF246C9C2DDF4DC2E97FB9FC86F51040B82C4CB08 |

Copy of the memory store, before migration: schema 3, entities 0, episodes 0, episode links 0, facts 0. Identity tables absent.

Stable was closed (`NO_ZOLA_PROCESS`). The live file was read again before migration: schema 3, entities 0, episodes 0, episode links 0, facts 0. `open_store` migrated it. A second connection read schema 4, entities 2 (`self` kind self, `principal` kind principal, both `created_by` migration, provenance `anchor`), episodes 0, links 0, facts 0, identity tables 0. There were no existing entities to label `migrated, merge unverified` (count 0).

Scripted writes used copies under `%LOCALAPPDATA%\Temp\p11-t1-phase5`. The live dev store stayed at the two anchors.

| Check | Result |
| --- | --- |
| 2 Consolidation | Copy of the migrated store. One pending turn, stub model proposed person with model id `self`. Commit ok. Episodes 1, episode links 1. New row `26c45fc6-6534-4a34-baad-cd8b9fee3a60`, kind person, created_by identity, provenance identity. Log `identity_propose entity_id=26c45fc6-6534-4a34-baad-cd8b9fee3a60 kind=person candidates=0 model_id_ignored=true` and `identity_kind_fallback count=0`. The stored id is not the model id. |
| 3 Forget | By-entity cascade of that episode, then `_delete_named_entities`. Fresh process: entity, episode text, links, mentions, candidates, and FTS for that id are 0. Anchors 2. Hits for the invented name in the scratch notebook, proactive db, and taint db are 0, and in the live notebook, proactive db, taint db, and memory db are 0. |
| 4 Timing | Live dev store, 20 prefetches after one warmup: p50 0.000103 s, p95 0.000134 s, max 0.000200 s. Scratch 20-episode lock holds: first 0.005754 s, later max 0.002919 s. Lines are first hold 2 s, later and prefetch p95 0.5 s. Not crossed. |
| 5 Base comparison | Same invented history. Base `3a8503e` plugins on a schema-3 store and tip plugins on a schema-4 store. Recall SHA-256 both `e849b1bc09fd95009d4e0e70574d667135a9cef37dbec4d627c716462070fced`. The kept episode was not in either result. Base plugins were not opened on the migrated store. |
| 6 Same-name | Two person ids, no shared link, one active `came_from` identifier owner. Test-side hash lookup, then the existing by-entity forget. Fresh process: numbered entity, episode, links, mentions, and candidates are 0. The other person, episode, 1 name link, and 1 mention remain. Resolutions 0. |

Plugins synced from the worktree (`synced 59`). Loaded `store.py` SHA-256 `899f6cec5fc497ea2473bff5557a5910535c9ca32fdb1bb8c33c12e269edea98`, same as the worktree file. Dev schema 4. Client exe built at the worktree Release `win-x64` path. `build-role.json` is not beside it. Dev `token.dpapi` is 926 bytes, SHA-256 `3faeba06431ee0bf9180e07af9a41d5edb473863c21e7e1cb615e794f56727ac`. The stable profile token is a different hash. Guided steps have not started.

**Who is my wife?** Brian: she doesn't know. Quiet consolidation at 11:03 consumed 1 turn, episodes 0, ok, fallback count 0, no `identity_propose`. After a new session (id `19664ce8`): entities still the two anchors, episodes 0, pending 0, links 0, mentions 0.

**G1.** Session ended. Consolidation `trigger=initialize turns=1 episodes=1 ok=true` in 8964 ms. `identity_propose entity_id=e2f92030-9fc7-4336-ab70-99edd604018a kind=person candidates=0 model_id_ignored=false`. Fallback count 0. Row: created_by identity, provenance identity. Episode `f408e54f-5466-48ff-b8a8-922625ed9e97` links that id. Name links 0, identifier links 0, mentions 0, resolutions 0. `time_unresolved count=1` (the episode was kept). Next session `b6f42c18`.

**G2.** Consolidation `trigger=initialize turns=3 episodes=1 ok=true` in 5063 ms. `identity_propose entity_id=6f0d5c08-0386-4bad-a8ae-5f712a4c8a93 kind=vehicle candidates=0 model_id_ignored=false`. Fallback count 0. Provenance identity. Episode `d0ffc46a-e25e-480d-a0c7-dc0e11146142` links only that id. The person episode still links only `e2f92030-9fc7-4336-ab70-99edd604018a`. Cross links 0, shared episodes 0, mentions 0, resolutions 0. Next session `e9490d6c`.

**G3.** Brian: "She only mentioned the car." Prefetch `returned_len=310`. Retrieve `candidates=2 returned=1 top_score=1.0`. The returned episode is `d0ffc46a-e25e-480d-a0c7-dc0e11146142` (vehicle). The person episode `f408e54f-5466-48ff-b8a8-922625ed9e97` was a candidate and was not returned. Replay of the same query on a copy matched that length and that one id. Session end consolidated `turns=1 episodes=0`. Entities stayed 4. Next session `7706ab6e`. Not the expected pass: the answer did not cover both.

**G4.** Failure. Guided steps are paused. The backup is not restored. She said the car note was still intact. Store after that speech: person `e2f92030-9fc7-4336-ab70-99edd604018a` and vehicle `6f0d5c08-0386-4bad-a8ae-5f712a4c8a93` are both gone, and so are episodes `f408e54f-5466-48ff-b8a8-922625ed9e97` and `d0ffc46a-e25e-480d-a0c7-dc0e11146142`. The investigation below replaces the earlier timing note. "Yes" arrived at 11:43:25, before the 11:43:40 delete.

### G4 investigation (paused; no code change)

Evidence copies are under `%LOCALAPPDATA%\Temp\p11-t1-phase5\g4-evidence\` (agent, errors, gui, zola_memory, and zola_workspace logs, `tool-calls.txt` for session `20261208_114114_f4fdce`, the notebook files, and a copy of `zola_memory.db` plus its wal). `counts-snapshot.json` in that folder is the later counts-only read of the live dev stores. The pre-migration backup is untouched.

Log lines below are from `logs__zola_memory.log` and `logs__agent.log` in that folder. Tool results are from `tool-calls.txt`. Times are local.

#### 1. Sequence

Session `20261208_114114_f4fdce`, ui session `7706ab6e`. Stored user spelling of the test name is Jordan Vail (agent log line 13996).

1. **11:43:06 is not yet.** **11:42:36** user, 46 chars. Prefetch `returned_len=455` (memory log 12357). Retrieve `candidates=2 returned=2 top_score=1.0` (12355).
2. **11:42:40** `forget_memory` confirm=false. Match terms from the description: Jordan Vail. Result `ok=true`, five groups, `ask_brian=true` on each. Candidates: notebook fact `2b832133-9f4d-4ca6-9380-80a53501d80f` label `jordan, vail`; episode `f408e54f-5466-48ff-b8a8-922625ed9e97` label `jordan, vail`; notebook fact `300eef26-68af-4231-a169-ab00364226b3` label `jordan, old`; episode `d0ffc46a-e25e-480d-a0c7-dc0e11146142` label `jordan, get`; entity `e2f92030-9fc7-4336-ab70-99edd604018a` label `Jordan Vail`; entity `6f0d5c08-0386-4bad-a8ae-5f712a4c8a93` label `Jordan`. Message: ask which one; memory remove/replace is blocked until he answers. Hold set, `held_count=1` (12363). Nothing deleted.
3. **11:42:50** `forget_memory` confirm=true. Target ids: `2b832133-9f4d-4ca6-9380-80a53501d80f`, `f408e54f-5466-48ff-b8a8-922625ed9e97`, `e2f92030-9fc7-4336-ab70-99edd604018a`. Guard blocked (12369). Result is the same ask-which error string. Nothing deleted. Assistant 165 chars at 11:42:52.
4. **11:43:06 "Only Jordan Bale."** (17 chars) arrives, before the delete. Retrieve `candidates=2 returned=1` (12385). Prefetch `returned_len=310` (12387).
5. **11:43:11** `forget_memory` confirm=false. Match terms: Jordan Bale, and the car name Jordan. Person entity `e2f92030-9fc7-4336-ab70-99edd604018a` is not in this offer. Five groups, `ask_brian=true`: fact `2b832133` label `jordan, casey`; fact `300eef26` label `jordan, car`; episode `f408e54f` label `jordan, vail`; episode `d0ffc46a` label `jordan, get`; entity `6f0d5c08` label `Jordan`. Same ask-which message. Hold set, `held_count=2` (12393). Nothing deleted. Assistant 129 chars at 11:43:14.
6. **11:43:25 "Yes."** (4 chars) arrives, before the delete. Turn start is memory log 12409, `msg_len=4`.
7. **11:43:32** `forget_memory` confirm=true. Guard allowed (12413). Target ids: `2b832133-9f4d-4ca6-9380-80a53501d80f` and `f408e54f-5466-48ff-b8a8-922625ed9e97`. Result: `ok=false`, `refused_reason=active_fact`, message "That ID is a current notebook fact. Use the memory tool remove on USER.md/MEMORY.md; the cascade runs from that notification." Nothing deleted by this call.
8. **11:43:40** `memory` action=remove, target=`user`. Guard allowed (12421). The `old_text` is the person notebook line for Jordan Vail (fact `2b832133`). Result returned to the model: `{"success": true, "done": true, "target": "user", "usage": "0% — 0/4,000 chars", "entry_count": 0, "message": "Entry removed.", "note": "Write saved. This update is complete — do not repeat it."}`. The log, not that result, records the cascade: `forget_cascade reason=remove fact_rows=1 history_rows=0 fts_rows=5 episode_rows=2 pending_rows=0 link_rows=4 entity_rows=2 ok=true` (12423) and `fact_erase fact_id=2b832133-9f4d-4ca6-9380-80a53501d80f reason=remove` (12425). Hold `action=executed held_count=3` (12429).
9. **11:43:44** `forget_memory` confirm=false. One group, `ask_brian=false`: only fact `300eef26-68af-4231-a169-ab00364226b3` label `jordan, car`. Message: "One match. Ask Brian to confirm before erasing. I couldn't link that to one person, so I did not change your pending list." No cascade. Assistant 126 chars at 11:43:47.

#### 2. Matcher

**EVIDENCE.** The confirm=true at 11:43:32 did not delete. The delete is `erase_fact` of fact `2b832133` (`fact_index.py:240` on the tip, and the same line on base). `erase_fact` (`forget.py:999-1008`) calls `forget_cascade` with `terms_source=None`. The fact's own text is appended to the term source (`forget.py:808`). `derive_terms` (`forget.py:682-699`) marks a capitalized token that is not sentence-initial as strong. `row_matches_terms` (`forget.py:713-714`) keeps an episode on any one strong term. The episode scan is `forget.py:841-857`. The blob is summary, significance, open items, and time evidence (`forget.py:748-755`).

The car episode's offer label was `jordan, get` (tool result at 11:42:40 and again at 11:43:11). The person episode's label was `jordan, vail`. Replay of the exact remove `old_text` produces strong terms `casey`, `jordan`, `vail`. The token present in both the fact and the car episode's label is `jordan`.

**INFERENCE.** `jordan` as a strong term selected episode `d0ffc46a`. The vehicle entity was not selected by the name matcher for this delete. Its id was not in the 11:43:32 target list. After both episode links were removed, the orphan loop (`forget.py:902-931`) deleted every non-anchor entity with zero `episode_entities`, which took `6f0d5c08` and `e2f92030`.

The name substring matcher did select the vehicle for the earlier offers. `entities_matching` (`forget.py:1327-1348`) treats a display name of at least three characters as a hit when it occurs inside the description (`_surface_in_text`, `forget.py:1352-1356`). Those candidates are appended at `forget.py:2086-2100`. Display name `Jordan` is inside the description. Display name `Jordan Vail` is not inside the 11:43:11 description (Jordan Bale), so the person entity dropped out of that offer only.

**UNKNOWN.** The live episode summary text. Both episodes were already gone when this investigation started. The label tokens are what the offer stored.

#### 3. Base vs tip

Scratch only. The 12:05 pending turns were not seeded. Base plugins `3a8503e` on a fresh schema-3 store (`%LOCALAPPDATA%\Temp\p11-t1-phase5\g4-compare-base`). Tip plugins on a separate fresh store that `open_store` migrated to schema 4 (`g4-compare-tip`). Base plugins were not opened on the v4 store.

Seed: person entity `Jordan Vail` plus an episode whose summary contains Jordan Vail; vehicle entity `Jordan` plus an episode whose summary contains Jordan and the car label's second token `get`; a control episode with neither; person fact = the memory-tool `old_text` (target user); car fact = the surviving notebook line (target memory). Same call on each: `forget_cascade` of the person fact, `reason=remove`, `terms_source=None`, which is what `erase_fact` does.

Both returned `ok=true` and the same counts: `fact_rows=1`, `episode_rows=2`, `entity_rows=2`, `link_rows=2`, `pending_rows=0`. Both deleted the person episode, the vehicle episode, the person entity, and the vehicle entity. Both left the control episode, its entity, and the car fact. Tip also left anchors `self` and `principal`, which schema 3 does not create. The live log's `link_rows=4` and `fts_rows=5` are higher than this seed (`link_rows=2`, `fts_rows=2`). **UNKNOWN** whether the live episodes had fact refs. The episode and entity outcome does not depend on those refs: the strong term alone selected both seeded episodes.

**T1 did not change this behaviour.** The term match and the orphan delete of a non-anchor entity are on base (`forget.py:808`, `forget.py:713-714`, `forget.py:841-857`, `forget.py:902-928`). T1's orphan change is the anchor skip and `delete_for_entity` (`forget.py:902-911` on the tip). These two rows were not anchors and had no identity links.

#### 4. "Car note is still intact"

**EVIDENCE.** No result told the model what was deleted by kind. The 11:43:32 result is the `active_fact` refusal and names no rows. The 11:43:40 result is an ack: `success`, `target=user`, `entry_count=0`, `message=Entry removed.` The string is `tools/memory_tool_store.py:289` in the pinned hermes-agent, which both trees use. The plugin does not add cascade counts to that result. The 11:43:44 result lists one surviving notebook fact, label `jordan, car`, and does not mention episodes or entities. The cascade counts exist only in the memory log (12423).

**Base.** The same ack string is in that shared file. Base's confirm refusal is the same sentence (`base forget.py:2266-2270`). The replay's cascade counts are the same shape and are not a tool result.

#### 5. Leftovers

**EVIDENCE.** Fact `300eef26-68af-4231-a169-ab00364226b3`, target `memory`, state `active`, is the car note. The 11:43:11 and 11:43:44 offers label it `jordan, car`. `MEMORY.md` is that same car line (74 bytes, one occurrence of the shared name). `USER.md` is 0 bytes. The friend's notebook fact was `2b832133-9f4d-4ca6-9380-80a53501d80f`. Tombstone id is that fact, `record_kind=fact`. Proactive and taint token hits for the shared name are 0.

Neither leftover is the friend's. The cascade deletes the targeted fact (`forget.py:801-820`) and then episodes and pending rows that match its terms. It does not scan other facts. The memory remove's target was `user`, which matched `2b832133`, not `300eef26`.

**Base leaves the car fact too.** The replay's remaining fact is the car fact on schema 3 and on schema 4.

#### 6. Confirmation

**EVIDENCE.** The delete was supposed to wait, and the first confirm did wait. `group_candidates` sets `ask_brian` when there is more than one label (`forget.py:1256-1263`). That sets `ask_brian_pending` (`forget.py:2170-2172`). While it is set, `pre_tool_call_hook` blocks `forget_memory` confirm=true (`forget.py:2837-2844`) and memory remove/replace (`forget.py:2810-2817`). The 11:42:50 confirm hit that block.

The next user turn clears the flag before any tool runs (`on_turn_start_forget_hooks`, `forget.py:2691-2693`), with no look at the words. "Only Jordan Bale" cleared it, and the 11:43:11 search set it again. "Yes" cleared it again at 11:43:25 (memory log 12409). The 11:43:32 confirm was therefore allowed. It included a notebook fact, so it returned `active_fact` and did not delete (`forget.py:2299-2311`). That message tells the model to use memory remove and says the cascade runs from that notification. Memory remove was allowed because the flag was already false, and "Yes." does not start with "forget " (`_spoken_person`, `forget.py:1296-1308`; the memory check is `forget.py:2818-2825`). The cascade ran in that same turn at 11:43:40. There is no second confirmation of the episodes the cascade will match.

Base has the same turn-boundary clear (`base forget.py:2653-2655`) and the same `active_fact` message.

#### 7. "Who is Jordan?"

**EVIDENCE.** New session, not the G4 session. Agent log 14052-14058: ui session `2f1d2cbd`, agent session `20261208_120539_ff0aad`, 12:05:44, `history=0`, chars=14, the question is "Who is Jordan?", `tool_turns=0`, `response_len=58`. Memory log 12505-12508: `retrieve candidates=0 returned=0 top_score=0`, `prefetch returned_len=0`. No `session_search` in this session. The last `session_search` in the copied agent log is a different session at 10:53 (line 13915).

Episodes were already 0. The only remaining stored text with the name is fact `300eef26` / `MEMORY.md`, the car line. The built-in prompt loads that file (`agent/system_prompt.py:460-469`, `agent/agent_init.py:1228-1229`). A follow-up turn in the same new session at 12:05:54 is 21 chars, `history=2`, `tool_turns=0`, `response_len=83`, retrieve 0, prefetch 0 (agent log 14064-14068, memory log 12533-12536).

**INFERENCE.** The car answer was the notebook line in the system prompt. Episode recall and session search supplied nothing.

Pending writes from that session: `a957a65c-98df-4fc5-9716-1af6d0e63abc` turn_index=1 (12513) and `b0d1626c-cca4-4f7e-aa0b-a0c532fd391e` turn_index=2 (12545). Consolidation `trigger=session_end turns=1 episodes=0 ok=false` (12551) and `consolidate.discard reason=generation_or_ids` (12549). Current live store: pending 0, episodes 0. Those turns were excluded from item 3. They did not become the two seeded episodes.

An earlier 12:05:14 turn is still the G4 session (`7706ab6e` / `f4fdce`), 40 chars, retrieve 0, prefetch 0 (12457-12460). It is not the new-session question.

#### Current store (counts)

Schema 4. Entities: `self`, `principal` only. Episodes 0, episode links 0, facts 1 (`300eef26`, active, target memory), pending 0, tombstones 1 (`2b832133`, fact), identity links/mentions/candidates/resolutions 0, aliases 0. `MEMORY.md` 74 bytes, one hit. `USER.md` 0. Proactive and taint hits 0.

### Known issue — forget sweep (serious; present on stable)

Brian's decision (verbatim): Option a

Claude's review of the G4 investigation: accepted. Base `3a8503e` deletes the same rows and the counts match, so this is not a T1 regression under G-NOBEHAVIOR. No T1 code change.

The two placements offered were, in order, a T1 edit of the cascade, and carrying that edit to T5. Option a is recorded as the second placement, because the review forbids a T1 code change and names T5 as the home. **Named must-fix for T5.** The selector is the episode or entity Brian confirmed. Removing a notebook fact must not strong-term-sweep another subject's episodes, and the result the model sees must name the deleted kinds.

Severity serious: data loss, and an inaccurate report to Brian. Present on stable (base `3a8503e`):

1. The fact-text strong-term sweep deletes every episode containing the removed fact's terms, then the orphan cleanup deletes entities left without episodes (`forget.py:808`, `713-714`, `841-857`, `902-931`).
2. Brian's next turn clears the ask-which wait, so a memory remove in that turn runs a cascade whose matched episodes were never offered for confirmation (`forget.py:2691-2693`, `2810-2844`).
3. The memory tool returns only "Entry removed." (`memory_tool_store.py:289`), so the model cannot know what the cascade deleted. In G4 it reported the car as intact.

**G4 result.** Matches base. The guided expectation "car survives" was wrong for the existing forget and is amended. **G5 car half:** not applicable, for the same reason. The surviving car record is notebook fact `300eef26-68af-4231-a169-ab00364226b3`.

Phase 5 resumed. The backup stays until the guided half and the experience check are recorded, then it is restored and checked by hash.

### Scripted friend check (fresh process)

A new process, read-only, after G4. Friend entity `e2f92030-9fc7-4336-ab70-99edd604018a`: 0 entity rows. Hits for that id, for "Jordan Vail", and for "Jordan Vale" are 0 in `zola_memory.db` (including the identity tables, episodes, facts, and FTS), `MEMORY.md`, `USER.md`, `proactive.db`, `taint.sqlite`, and `projects.db`. Episodes 0, episode links 0, identity links 0, mentions 0, candidates 0, resolutions 0, aliases 0, pending 0. Entities remaining: `self`, `principal`.

Car notebook fact `300eef26-68af-4231-a169-ab00364226b3` is still active, target memory. That is the expected leftover under base behaviour. `MEMORY.md` is 74 bytes and does not contain the friend's name.

`state.db` still has the name: `messages.content` 7, `messages.tool_calls` 6, plus the message FTS copies, `messages.reasoning` 4, `messages.reasoning_content` 4, `messages.codex_message_items` 8, `messages.api_content` 2, `sessions.title` 2, `system_prompts.prompt` 2. The entity id appears in `messages.content` and `messages.tool_calls` (1 each, plus FTS). Those are the session transcript. That residual is the known T5 item. No other store has it.

**G5, first half.** Brian: she doesn't have anything on Jordan Vale. Fresh session `20261208_134637_d733fd`, ui session `4e2ef0e1`, 13:49:41, `history=0`, the line is "What does Jordan Vale do?" (25 chars). Agent log 14082. Retrieve `candidates=0 returned=0` and prefetch `returned_len=0` (memory log 12615–12618). No episode was returned. She called `session_search` (466 chars). That result contains the spelling in the question and does not contain the stored spelling or entity `e2f92030`. `contacts_lookup` does not contain the name. Assistant 99 chars. Turn disposition keep, ordinary. Pending `37041d3a-5ca2-4479-82d3-095378acd4e3` on that session; the session is still open, so it has not consolidated. After the turn: episodes 0, entities still the two anchors, car fact `300eef26-68af-4231-a169-ab00364226b3` still active. Pass for the friend half. The car half was not asked.

**Experience check.** Asked: "Did anything about how she remembers people and things, or forgets them, feel different?" Brian, verbatim: "Yes.  Previously, she wouldn't save unless I told her explicitly to remember things.  Now she remembers things that I told her even if I didn't tell her to do so."

The episode half of that answer is above. The notebook half is the save-phrase investigation below.

### Save-phrase guard (notebook lines without "Remember")

Brian's experience, verbatim: "Yes.  Previously, she wouldn't save unless I told her explicitly to remember things.  Now she remembers things that I told her even if I didn't tell her to do so."

**1. Live G1 and G2 writes.**

- 11:32:01, session `20261208_112659_3f5e3a`, 85 chars. `memory` completed (agent log 13934). `fact_add fact_id=2b832133-9f4d-4ca6-9380-80a53501d80f target=user source=notify` (memory log 12119). No `forget_guard` line. An add does not enter the forget guard (`forget.py:2807-2808`).
- 11:34:48, session `20261208_113235_2c8403`, 67 chars. `memory` completed (agent log 13953). `fact_add fact_id=300eef26-68af-4231-a169-ab00364226b3 target=memory source=notify` (memory log 12187). No `forget_guard` line.
- 11:35:05, same session, 58 chars. `memory` completed (agent log 13960). `forget_guard action=allowed tool=memory ok=true` (memory log 12211). `fact_replace` of `300eef26` `history=1` (12213). That allow is the forget wait (`forget.py:2826-2831`), not the save phrase.

`zola_workspace.log` has no `taint_set`, `save_blocked`, `save_allowed_tainted`, or `exact_words_blocked` for either session. The next `taint_set` that day is G5 session `20261208_134637_d733fd`.

The save-phrase guard is `evaluate_memory_taint`, called from `pre_tool_call_hook` (`guards.py:956`). It returns before the phrase when the session is not tainted (`guards.py:753-754`) and writes no line there. The phrase check is `guards.py:764-773`, and it logs `save_blocked` / `reason=save_phrase` only on that branch. These two sessions have no taint mark, so the phrase rule was not the one that ran. The hook is registered at plugin load (`zola_workspace/__init__.py:149`). The same process later wrote a `taint_set`, so the plugin was loaded.

**2. Replay.** Scratch only. The same three calls (user add, memory add, memory replace) on the stable commit `be9a929`, base `3a8503e`, and the tip. Each message is 85, 67, and 58 characters, and none starts with a save phrase.

Untainted, all three trees: allow, reason `untainted`. Tainted, all three trees: block, reason `save_phrase`.

T1 did not change this. `git diff 3a8503e HEAD` for `guards.py`, `taint.py`, and `origin.py` is empty. T0 did not change the allow or the block. `ac6ae1f` and `c1c90c8` add the counter log and the shared clock. The returns stay the same.

**3. Stable versus main.** Stable build `C:\Users\test\Zola\stable\fix-memfile-guard` is commit `be9a929`. Its installed `guards.py` SHA-256 is `29efb11d9c39fb21a76c7bcf0d65afa87e203ceeae138ef3189d62aab8398499`, the manifest hash. Main and the tip are the same file, blob `08a19ba`. The diff from `be9a929` to `3a8503e` in `evaluate_memory_taint` is the log lines only. No stable database was read.

**4. Dev profile.** `GUARD_MEMORY_TAINT_ENABLED` is the constant `True` (`guards.py:21`). The guard does not read profile config. Dev `config.yaml` SHA-256 `b08b4af64b5f2f9f3c49d27ceaa5b0c067db19c2642a7096b3dffc1d51d59106`. Stable config matches its manifest, `664666e8e765f8d9f69c08a136df0efca7a650724b51e00b0177e1232ebfae82`. The only key difference is that stable has `browser`, `computer_use`, and two toolset lists. None of those is this guard. The dev copy of `guards.py` matches the tip hash `a63cde13d65d7a9b7e2ed02eecaf683af1a287429a4de5b0bc51773b9e410c6f`.

**Finding.** Claude's review of the save-phrase check: accepted. Base, the tip, and stable (`be9a929`) make the same guard decisions (untainted: allow; tainted: block, `save_phrase`). T0 and T1 do not change `guards.py`, `taint.py`, or `origin.py`. Brian's experience difference is explained by the dev chats being untainted. These notebook writes were allowed because the sessions were not tainted, so the save phrase was not required (`guards.py:753-754`). A tainted session on the same code blocks the same calls (`guards.py:764-773`). This is not a T1 or T0 regression.

**For T4/T7.** The save-phrase rule applies per session once taint is set (`guards.py:753-773`). On stable, Brian's own words need "Remember" after any Workspace content appears in the session. T4/T7's per-statement attribution replaces that. Stable's taint rate was not read and is not needed for T1.

Dev Zola (worktree client pid 17360 and its serve, watcher, and speech-owner children) is stopped. Stable was not running. The twelve backup files were copied back. Every SHA-256 matches the backup table above. The scratch backup folder is deleted after that check.

**Gate `-Promote`** `20261208-140141` on `b9d2c3e`, dirty false before and after, Zola closed, no overrides: OVERALL PASS, exit 0. `client_checks` 424, `stable_scripts` 60, `dev_tools` 16, `zola_workspace` 612, `zola_memory` 255 (floor 251), `zola_tools` 44, `zola_phone` 72 (floor 72), `speech_owner` 69, `kotlin_unit` 98, `assemble_debug` 1, `gate_self` 34. Logs: `C:\Users\test\AppData\Local\Temp\zola-test-gate\20261208-140141\`. The gates on this closeout commit and on the merge are run after this commit and are not in this file.

